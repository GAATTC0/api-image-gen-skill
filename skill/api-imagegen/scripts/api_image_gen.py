#!/usr/bin/env python3
"""使用技能目录中的成组配置调用独立图片 API。

默认脚本只依赖 Python 标准库，负责：
1. 读取技能目录下 `config/config.json` 中的名称、base_url 和 api_key
2. 按指定名称或默认名称选择完整配置
3. 直接调用 OpenAI 兼容图片生成或编辑接口
4. 将返回的图片写入本地

如果用户需要缩放、裁剪等后处理，请改用同目录下的
`api_image_gen_post.py`。
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
from dataclasses import dataclass
from pathlib import Path
import re
import sys
from typing import Any, Optional, Tuple
import urllib.error
import urllib.request
import uuid

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "config.json"
DEFAULT_MODEL = "gpt-image-2.6-sunburst"
DEFAULT_OUTPUT_FORMAT = "png"
DEFAULT_SIZE = "1024x1024"
DEFAULT_DOWNSCALE_SUFFIX = "-web"
DEFAULT_REQUEST_TIMEOUT_SECONDS = 300
MAX_INPUT_IMAGES = 16
MAX_IMAGE_BYTES = 50 * 1024 * 1024


@dataclass
class RuntimeConfig:
    """运行时配置。"""

    api_key: str
    base_url: str
    name: str


@dataclass
class ImageEditInputs:
    """按命令行顺序保存输入图片和可选蒙版，供预览及 multipart 上传共用。"""

    images: list[Path]
    mask: Optional[Path] = None


class ImageAPIError(RuntimeError):
    """携带接口状态和重试提示，供单次命令报告错误及批量命令决定是否重试。"""

    def __init__(self, message: str, *, status: Optional[int] = None,
                 retry_after: Optional[str] = None, retryable: bool = False):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after
        self.retryable = retryable


class ImageCommandError(SystemExit):
    """保留退出码及可读错误，便于批量报告记录落盘或后处理失败的原因。"""

    def __init__(self, message: str, code: int = 1):
        super().__init__(code)
        self.message = message

    def __str__(self) -> str:
        return self.message


def _die(message: str, code: int = 1) -> None:
    print(f"Error: {message}", file=sys.stderr)
    raise ImageCommandError(message, code)


def _warn(message: str) -> None:
    print(f"Warning: {message}", file=sys.stderr)


def load_config() -> dict[str, Any]:
    """读取技能目录中的成组配置，配置不存在时由调用方决定后续处理。"""

    if not CONFIG_PATH.exists():
        return {}
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        _die(f"Invalid JSON in {CONFIG_PATH}")


def resolve_runtime_config(profile_name: Optional[str] = None) -> RuntimeConfig:
    """按名称选择完整配置；未指定名称时使用 config.json 的 default。

    参数 profile_name 为配置组名称。返回该组的名称、接口地址和专用密钥，
    不从 Codex 认证文件、模型配置或环境变量补齐字段，避免跨组混用。
    """

    config = load_config()
    name = profile_name or config.get("default")
    profile = next((item for item in config.get("profiles", []) if item["name"] == name), None)
    if profile is None:
        _die(f"Image API profile {name!r} not found in {CONFIG_PATH}. Save it with save_imagegen_key.py.")
    api_key = profile.get("api_key")
    base_url = profile.get("base_url")
    if not api_key or not base_url:
        _die(f"Image API profile {name!r} requires both api_key and base_url.")

    return RuntimeConfig(api_key=api_key, base_url=base_url, name=name)


def normalize_output_format(value: Optional[str]) -> str:
    """规范化输出格式。"""

    if not value:
        return DEFAULT_OUTPUT_FORMAT
    value = value.lower()
    if value == "jpg":
        value = "jpeg"
    if value not in {"png", "jpeg", "webp"}:
        _die("output-format must be png, jpeg, jpg, or webp.")
    return value


def _parse_size(size: str) -> Tuple[int, int]:
    match = re.fullmatch(r"([1-9][0-9]*)x([1-9][0-9]*)", size)
    if not match:
        _die("size must be WIDTHxHEIGHT, for example 1024x1024.")
    return int(match.group(1)), int(match.group(2))


def validate_gpt_image_2_size(size: str) -> None:
    """允许自动尺寸，并校验显式指定的 gpt-image-2 宽高限制。"""

    if size == "auto":
        return

    width, height = _parse_size(size)
    total_pixels = width * height
    max_edge = max(width, height)
    min_edge = min(width, height)

    if max_edge > 3840:
        _die("gpt-image-2 size maximum edge length must be less than or equal to 3840px.")
    if width % 16 != 0 or height % 16 != 0:
        _die("gpt-image-2 size width and height must be multiples of 16px.")
    if max_edge / min_edge > 3.0:
        _die("gpt-image-2 size long edge to short edge ratio must not exceed 3:1.")
    if total_pixels < 655_360 or total_pixels > 8_294_400:
        _die("gpt-image-2 size total pixels must be between 655,360 and 8,294,400.")


def build_output_path(out: str, output_format: str) -> Path:
    """根据目标路径和格式生成最终输出路径。"""

    path = Path(out)
    if path.suffix == "":
        return path.with_suffix("." + output_format)
    return path


def build_output_paths(out: str, output_format: str, count: int) -> list[Path]:
    """生成图片路径；单张保留原文件名，多张在扩展名前追加从 1 开始的编号。"""

    path = build_output_path(out, output_format)
    if count == 1:
        return [path]
    return [path.with_name(f"{path.stem}-{index}{path.suffix}") for index in range(1, count + 1)]


def derive_downscale_path(path: Path, suffix: str) -> Path:
    """生成后处理输出路径。"""

    actual_suffix = suffix if suffix.startswith("-") or suffix.startswith("_") else "-" + suffix
    return path.with_name(f"{path.stem}{actual_suffix}{path.suffix}")


def download_image_bytes(image_url: str) -> bytes:
    """下载返回的图片 URL。"""

    with urllib.request.urlopen(image_url, timeout=DEFAULT_REQUEST_TIMEOUT_SECONDS) as response:
        return response.read()


def extract_image_bytes(item: dict[str, Any]) -> tuple[bytes, str]:
    """解码一个响应条目的 Base64 或下载其 URL，返回图片字节及来源类型。"""

    if not isinstance(item, dict):
        _die("Image API response data item is not an object.")

    b64_json = item.get("b64_json")
    if isinstance(b64_json, str) and b64_json:
        return base64.b64decode(b64_json), "b64_json"

    image_url = item.get("url")
    if isinstance(image_url, str) and image_url:
        return download_image_bytes(image_url), "url"

    _die("Image API response did not include b64_json or url.")
    return b"", ""  # 此处不会执行


def write_output(raw: bytes, output_path: Path, *, force: bool) -> None:
    """将图片字节写入本地。"""

    if output_path.exists() and not force:
        _die(f"Output already exists: {output_path} (use --force to overwrite)")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(raw)
    print(f"Wrote {output_path}", file=sys.stderr)


def read_prompt(prompt: Optional[str], prompt_file: Optional[Path]) -> str:
    """读取命令行或 UTF-8 文件中的提示词，拒绝空内容并说明文件读取错误。"""

    if prompt_file is not None:
        try:
            prompt = prompt_file.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            _die(f"Cannot read prompt file {prompt_file}: {exc}")
    text = (prompt or "").strip()
    if not text:
        _die("Prompt must not be empty.")
    return text


def build_image_payload(args: argparse.Namespace, output_format: str) -> dict[str, Any]:
    """读取提示词并组装生成或编辑参数，统一尺寸、图片数量与编辑保真度约束。"""

    if args.model == "gpt-image-2":
        validate_gpt_image_2_size(args.size)

    payload = {
        "model": args.model,
        "prompt": read_prompt(args.prompt, args.prompt_file),
        "n": args.n,
        "size": args.size,
        "quality": args.quality,
        "output_format": output_format,
    }
    input_fidelity = getattr(args, "input_fidelity", None)
    if input_fidelity is not None:
        if args.model == "gpt-image-2":
            _die("gpt-image-2 always uses high input fidelity; omit --input-fidelity.")
        payload["input_fidelity"] = input_fidelity
    return {key: value for key, value in payload.items() if value is not None}


def resolve_edit_inputs(args: argparse.Namespace) -> Optional[ImageEditInputs]:
    """校验编辑输入的文件、数量与大小；文生图返回空值，预览也不读取图片内容。"""

    if args.command != "edit":
        return None
    if len(args.image) > MAX_INPUT_IMAGES:
        _die(f"Edit accepts at most {MAX_INPUT_IMAGES} input images.")
    inputs = ImageEditInputs(
        images=[path.expanduser() for path in args.image],
        mask=args.mask.expanduser() if args.mask else None,
    )
    paths = inputs.images + ([inputs.mask] if inputs.mask else [])
    for path in paths:
        if not path.is_file():
            _die(f"Image file not found: {path}")
        if path.stat().st_size > MAX_IMAGE_BYTES:
            _die(f"Image exceeds the 50 MB limit: {path}")
    if inputs.mask and inputs.mask.suffix.lower() != ".png":
        _die("Mask must be a PNG with an alpha channel.")
    return inputs


def build_request_preview(
    args: argparse.Namespace,
    payload: dict[str, Any],
    output_format: str,
    derived_outputs: Optional[list[Path]] = None,
    edit_inputs: Optional[ImageEditInputs] = None,
) -> dict[str, Any]:
    """构造请求、配置位置和预计产物；不读取配置、访问网络或创建输出目录。"""

    request_preview = dict(payload)
    if edit_inputs:
        request_preview["image"] = [str(path) for path in edit_inputs.images]
        if edit_inputs.mask:
            request_preview["mask"] = str(edit_inputs.mask)
    return {
        "config": str(CONFIG_PATH),
        "profile": args.profile or "<default from config/config.json>",
        "endpoint_suffix": "/images/edits" if edit_inputs else "/images/generations",
        "request": request_preview,
        "outputs": [str(path) for path in build_output_paths(args.out, output_format, args.n)],
        "derived_outputs": [str(path) for path in (derived_outputs or [])],
    }


def print_request_preview(*args, **kwargs) -> None:
    """将请求预览写入标准输出，供单次命令和批量命令共用预览结构。"""

    print(json.dumps(build_request_preview(*args, **kwargs), ensure_ascii=False, indent=2))


def save_image_results(
    response_data: dict[str, Any], args: argparse.Namespace, output_format: str,
    saved_paths: Optional[list[Path]] = None,
) -> list[Path]:
    """逐张保存完整响应，兼容两种图片来源，并返回可继续后处理的原图路径。"""

    items = response_data.get("data")
    if not isinstance(items, list) or not items:
        _die("Image API response did not contain any image data.")
    if len(items) != args.n:
        _warn(f"Requested {args.n} images but received {len(items)}; saving all returned images.")
    paths = build_output_paths(args.out, output_format, max(args.n, len(items)))[:len(items)]
    for index, (item, path) in enumerate(zip(items, paths), start=1):
        raw, source = extract_image_bytes(item)
        print(f"Image {index}/{len(items)} payload source: {source}", file=sys.stderr)
        write_output(raw, path, force=args.force)
        if saved_paths is not None:
            saved_paths.append(path)
    return paths


def add_image_arguments(parser: argparse.ArgumentParser, *, batch: bool = False) -> None:
    """为生成、编辑及后处理入口注册通用参数，保持提示词、预览和多图行为一致。"""

    parser.add_argument("--profile", help="Profile name from config/config.json; defaults to its default field")
    if not batch:
        prompts = parser.add_mutually_exclusive_group(required=True)
        prompts.add_argument("--prompt")
        prompts.add_argument("--prompt-file", type=Path, help="Read a UTF-8 prompt file")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--size", default=DEFAULT_SIZE, help="Generation size; use auto when supported by the selected service")
    parser.add_argument("--quality", default="medium")
    parser.add_argument("--n", type=int, choices=range(1, 11), default=1, help="Variants of the same prompt")
    parser.add_argument("--output-format", default=DEFAULT_OUTPUT_FORMAT)
    if not batch:
        parser.add_argument("--out", required=True)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="Preview without config, credentials or network calls")
    parser.add_argument("--downscale-max-dim", type=int)
    parser.add_argument("--downscale-suffix", default=DEFAULT_DOWNSCALE_SUFFIX)
    parser.add_argument("--resize")
    parser.add_argument("--crop-center")


def add_edit_arguments(parser: argparse.ArgumentParser) -> None:
    """注册编辑专用参数；重复指定图片可按输入顺序提供参考图或合成素材。"""

    parser.add_argument("--image", type=Path, action="append", required=True, help="Input image; repeat for references or compositing")
    parser.add_argument("--mask", type=Path, help="PNG alpha mask for the first input image")
    parser.add_argument("--input-fidelity", choices=("low", "high"), help="Input fidelity for supported models; omit for gpt-image-2")


def build_edit_multipart(payload: dict[str, Any], inputs: ImageEditInputs) -> tuple[bytes, str]:
    """编码编辑接口的表单与二进制附件，返回请求体及带 boundary 的内容类型。

    单图使用 image 字段，多图使用重复的 image[] 字段；蒙版使用 mask 字段。
    上传文件名使用角色编号和原扩展名，图片顺序与命令行一致。
    """

    boundary = "imagegen-" + uuid.uuid4().hex
    parts = []
    for name, value in payload.items():
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n').encode("utf-8"))
    image_field = "image" if len(inputs.images) == 1 else "image[]"
    attachments = [(image_field, path, f"image-{index}{path.suffix.lower()}") for index, path in enumerate(inputs.images, start=1)]
    if inputs.mask:
        attachments.append(("mask", inputs.mask, "mask.png"))
    for field, path, filename in attachments:
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        header = f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{filename}"\r\nContent-Type: {content_type}\r\n\r\n'
        parts.extend((header.encode("utf-8"), path.read_bytes(), b"\r\n"))
    parts.append(f"--{boundary}--\r\n".encode("ascii"))
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def request_images(
    runtime: RuntimeConfig,
    payload: dict[str, Any],
    edit_inputs: Optional[ImageEditInputs] = None,
    *,
    timeout_seconds: int = DEFAULT_REQUEST_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """按输入类型发送 JSON 生成请求或 multipart 编辑请求，返回统一的 JSON 响应。

    地址和密钥仅取自同一运行配置；超时参数同时适用于生成与编辑请求。
    """

    endpoint_suffix = "/images/edits" if edit_inputs else "/images/generations"
    if edit_inputs:
        body, content_type = build_edit_multipart(payload, edit_inputs)
    else:
        body, content_type = json.dumps(payload).encode("utf-8"), "application/json"
    endpoint = runtime.base_url.rstrip("/") + endpoint_suffix
    request = urllib.request.Request(
        endpoint,
        data=body,
        headers={
            "Authorization": f"Bearer {runtime.api_key}",
            "Content-Type": content_type,
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise ImageAPIError(f"Image API request failed with HTTP {exc.code}: {body}",
                            status=exc.code, retry_after=exc.headers.get("Retry-After"),
                            retryable=exc.code in {429, 500, 502, 503, 504}) from exc
    except urllib.error.URLError as exc:
        raise ImageAPIError(f"Image API request failed: {exc}",
                            retryable=isinstance(exc.reason, ConnectionRefusedError)) from exc
    except TimeoutError as exc:
        raise ImageAPIError("Image API request timed out; check the service before sending it again.") from exc

    try:
        return json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError:
        raise ImageAPIError("Image API response was not valid JSON.")
    return {}  # unreachable


def _run_image_request(args: argparse.Namespace) -> None:
    output_format = normalize_output_format(args.output_format)

    if args.downscale_max_dim is not None:
        _die(
            "This is the dependency-free generation path. "
            "Use api_image_gen_post.py when you need resize/downscale post-processing."
        )
    if args.resize is not None or args.crop_center is not None:
        _die(
            "This is the dependency-free generation path. "
            "Use api_image_gen_post.py when you need resize/crop post-processing."
        )

    payload = build_image_payload(args, output_format)
    edit_inputs = resolve_edit_inputs(args)
    if args.dry_run:
        print_request_preview(args, payload, output_format, edit_inputs=edit_inputs)
        return

    runtime = resolve_runtime_config(args.profile)
    print(f"Using profile: {runtime.name}; base URL: {runtime.base_url}", file=sys.stderr)
    print(f"Calling Image API ({args.command}). This can take up to a couple of minutes.", file=sys.stderr)

    response_data = request_images(runtime, payload, edit_inputs)
    save_image_results(response_data, args, output_format)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate or edit images with named skill-local API profiles using only Python standard library."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate = subparsers.add_parser("generate", help="Create a new image")
    add_image_arguments(generate)
    generate.set_defaults(func=_run_image_request)
    edit = subparsers.add_parser("edit", help="Edit images, use references or composite multiple inputs")
    add_image_arguments(edit)
    add_edit_arguments(edit)
    edit.set_defaults(func=_run_image_request)
    from image_batch import add_batch_command
    add_batch_command(subparsers)
    return parser


def main() -> int:
    """脚本入口。"""

    parser = _build_parser()
    args = parser.parse_args()
    try:
        return args.func(args) or 0
    except ImageAPIError as exc:
        _die(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
