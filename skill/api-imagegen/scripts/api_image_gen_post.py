#!/usr/bin/env python3
"""使用技能目录中的成组配置生成图片，并执行可选后处理。

该脚本在无依赖生成路径基础上额外依赖 Pillow，适合：
1. 生成后按最大边缩放
2. 生成后精确 resize 到指定尺寸
3. 生成后中心裁剪到指定尺寸
"""

from __future__ import annotations

import argparse
from io import BytesIO
from pathlib import Path
import sys
from typing import Tuple

from api_image_gen import (
    _die,
    ImageAPIError,
    add_edit_arguments,
    add_image_arguments,
    build_image_payload,
    build_output_paths,
    derive_downscale_path,
    normalize_output_format,
    print_request_preview,
    request_images,
    resolve_edit_inputs,
    resolve_runtime_config,
    save_image_results,
    write_output,
)


def _parse_size(size: str) -> Tuple[int, int]:
    parts = size.lower().split("x")
    if len(parts) != 2:
        _die("post-process size must be WIDTHxHEIGHT, for example 256x256.")
    try:
        width = int(parts[0])
        height = int(parts[1])
    except ValueError:
        _die("post-process size must be WIDTHxHEIGHT, for example 256x256.")
    if width < 1 or height < 1:
        _die("post-process size must be positive.")
    return width, height


def _load_pillow_image(image_bytes: bytes):
    try:
        from PIL import Image
    except Exception:
        _die(
            "Post-processing requires Pillow. Install it with `python -m pip install pillow`, "
            "or switch back to api_image_gen.py for generation-only use."
        )
    image = Image.open(BytesIO(image_bytes))
    image.load()
    return image, Image


def _save_image_bytes(image, image_module, output_format: str) -> bytes:
    target = image
    fmt = output_format.upper()
    if fmt == "JPEG":
        if target.mode in ("RGBA", "LA") or ("transparency" in getattr(target, "info", {})):
            bg = image_module.new("RGB", target.size, (255, 255, 255))
            rgba = target.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[-1])
            target = bg
        else:
            target = target.convert("RGB")

    out = BytesIO()
    target.save(out, format=fmt)
    return out.getvalue()


def _resize_image_bytes(image_bytes: bytes, target_size: Tuple[int, int], output_format: str) -> bytes:
    image, image_module = _load_pillow_image(image_bytes)
    try:
        resized = image.resize(target_size, image_module.Resampling.LANCZOS)
        return _save_image_bytes(resized, image_module, output_format)
    finally:
        image.close()


def _downscale_image_bytes(image_bytes: bytes, max_dim: int, output_format: str) -> bytes:
    if max_dim < 1:
        _die("--downscale-max-dim must be >= 1.")

    image, image_module = _load_pillow_image(image_bytes)
    try:
        width, height = image.size
        scale = min(1.0, float(max_dim) / float(max(width, height)))
        target = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
        resized = image if target == (width, height) else image.resize(target, image_module.Resampling.LANCZOS)
        return _save_image_bytes(resized, image_module, output_format)
    finally:
        image.close()


def _crop_center_image_bytes(image_bytes: bytes, target_size: Tuple[int, int], output_format: str) -> bytes:
    image, image_module = _load_pillow_image(image_bytes)
    try:
        target_width, target_height = target_size
        width, height = image.size
        left = max(0, int(round((width - target_width) / 2)))
        top = max(0, int(round((height - target_height) / 2)))
        right = min(width, left + target_width)
        bottom = min(height, top + target_height)
        cropped = image.crop((left, top, right, bottom))
        return _save_image_bytes(cropped, image_module, output_format)
    finally:
        image.close()


def _write_post_output(
    image_bytes: bytes,
    output_path: Path,
    *,
    force: bool,
    suffix: str,
) -> Path:
    derived_path = derive_downscale_path(output_path, suffix)
    write_output(image_bytes, derived_path, force=force)
    return derived_path


def _run_image_request(args: argparse.Namespace) -> None:
    output_format = normalize_output_format(args.output_format)
    payload = build_image_payload(args, output_format)
    edit_inputs = resolve_edit_inputs(args)
    suffixes = _postprocessing_suffixes(args)

    if args.dry_run:
        derived = [
            derive_downscale_path(path, suffix)
            for path in build_output_paths(args.out, output_format, args.n)
            for suffix in suffixes
        ]
        print_request_preview(args, payload, output_format, derived, edit_inputs)
        return

    runtime = resolve_runtime_config(args.profile)
    print(f"Using profile: {runtime.name}; base URL: {runtime.base_url}", file=sys.stderr)
    print(f"Calling Image API ({args.command} with post-processing path). This can take up to a couple of minutes.", file=sys.stderr)

    response_data = request_images(runtime, payload, edit_inputs)
    output_paths = save_image_results(response_data, args, output_format)
    for output_path in output_paths:
        _process_output(args, output_path, output_format)


def _postprocessing_suffixes(args: argparse.Namespace) -> list[str]:
    """校验后处理尺寸并返回派生文件后缀，供单次执行和批量预览共用。"""

    suffixes = []
    if args.downscale_max_dim is not None:
        if args.downscale_max_dim < 1:
            _die("--downscale-max-dim must be >= 1.")
        suffixes.append(args.downscale_suffix)
    if args.resize is not None:
        _parse_size(args.resize)
        suffixes.append("-resized")
    if args.crop_center is not None:
        _parse_size(args.crop_center)
        suffixes.append("-cropped")

    return suffixes


def _process_output(args: argparse.Namespace, output_path: Path, output_format: str) -> list[Path]:
    """对一张已保存的原图生成派生图片；多张结果使用各自的编号文件名。"""

    raw = output_path.read_bytes()
    post_outputs: list[Path] = []

    if args.downscale_max_dim is not None:
        downscaled = _downscale_image_bytes(raw, args.downscale_max_dim, output_format)
        post_outputs.append(
            _write_post_output(
                downscaled,
                output_path,
                force=args.force,
                suffix=args.downscale_suffix,
            )
        )

    if args.resize is not None:
        resized = _resize_image_bytes(raw, _parse_size(args.resize), output_format)
        post_outputs.append(
            _write_post_output(
                resized,
                output_path,
                force=args.force,
                suffix="-resized",
            )
        )

    if args.crop_center is not None:
        cropped = _crop_center_image_bytes(raw, _parse_size(args.crop_center), output_format)
        post_outputs.append(
            _write_post_output(
                cropped,
                output_path,
                force=args.force,
                suffix="-cropped",
            )
        )

    if not post_outputs:
        print(
            "No post-processing option was provided. "
            "If you only need generation, api_image_gen.py is the lighter default path.",
            file=sys.stderr,
        )
    return post_outputs


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate or edit images with named skill-local API profiles and optional Pillow post-processing."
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
    add_batch_command(subparsers, _postprocessing_suffixes, _process_output)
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
