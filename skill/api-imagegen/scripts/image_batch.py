"""使用标准库调度 JSONL 图片任务，提供有界并发、有限重试和结果报告。"""

from __future__ import annotations

import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import sys
from threading import Event
from typing import Callable, Optional

from api_image_gen import (
    ImageAPIError, ImageEditInputs, RuntimeConfig, _die, add_image_arguments,
    build_image_payload, build_output_paths, build_request_preview,
    derive_downscale_path, normalize_output_format, request_images,
    resolve_edit_inputs, resolve_runtime_config, save_image_results,
)


@dataclass
class BatchJob:
    """保存已校验的任务参数、请求及配置，执行报告仅显式提取非密钥字段。"""

    index: int
    label: str
    args: argparse.Namespace
    payload: dict
    output_format: str
    inputs: Optional[ImageEditInputs]
    derived: list[Path]
    runtime: Optional[RuntimeConfig]


def prepare_jobs(args: argparse.Namespace, prepare_post: Optional[Callable]) -> list[BatchJob]:
    """在发送请求前校验全部 JSONL 任务，相对输入路径基于清单目录解析。

    每个任务使用独立的编号目录，避免并发产物冲突；预览不加载 API 配置。
    """

    source = args.input.expanduser().resolve()
    try:
        lines = source.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        _die(f"Cannot read batch input {source}: {exc}")
    jobs = []
    allowed = {"id", "command", "prompt", "prompt_file", "profile", "model", "size", "quality",
               "n", "output_format", "out", "image", "mask", "input_fidelity",
               "downscale_max_dim", "downscale_suffix", "resize", "crop_center"}
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            job = json.loads(line)
            if not isinstance(job, dict) or set(job) - allowed:
                raise ValueError("Expected a job object with supported fields")
            values = vars(args).copy()
            values.update(command="generate", prompt=None, prompt_file=None, image=[], mask=None, input_fidelity=None)
            values.update(job)
            command = values["command"]
            if command not in {"generate", "edit"}:
                raise ValueError("command must be generate or edit")
            if not isinstance(values["n"], int) or isinstance(values["n"], bool) or not 1 <= values["n"] <= 10:
                raise ValueError("n must be an integer from 1 to 10")
            if (values["prompt"] is None) == (values["prompt_file"] is None):
                raise ValueError("Set exactly one of prompt or prompt_file")
            for key in ("model", "size", "quality", "output_format", "downscale_suffix"):
                if not isinstance(values[key], str):
                    raise ValueError(f"{key} must be a string")
            if values["prompt"] is not None and not isinstance(values["prompt"], str):
                raise ValueError("prompt must be a string")
            for key in ("prompt_file", "mask"):
                if values[key] is not None:
                    values[key] = source.parent / Path(values[key]).expanduser()
            images = values["image"]
            if not isinstance(images, list) or not all(isinstance(path, str) for path in images):
                raise ValueError("image must be an ordered list of paths")
            values["image"] = [source.parent / Path(path).expanduser() for path in images]
            if command == "edit" and not images:
                raise ValueError("edit requires at least one image")
            if command == "generate" and (images or values["mask"] or values["input_fidelity"]):
                raise ValueError("Image inputs, masks and input_fidelity require command edit")
            if values["input_fidelity"] not in {None, "low", "high"}:
                raise ValueError("input_fidelity must be low or high")
            filename = job.get("out", "image")
            if not isinstance(filename, str) or not filename or Path(filename).name != filename or filename in {".", ".."} or "/" in filename or "\\" in filename or ":" in filename:
                raise ValueError("out must be a filename without a directory")
            index = len(jobs) + 1
            values["out"] = str(args.out_dir.expanduser().resolve() / f"job-{index:04d}" / filename)
            item = argparse.Namespace(**values)
            output_format = normalize_output_format(item.output_format)
            payload = build_image_payload(item, output_format)
            inputs = resolve_edit_inputs(item)
            if prepare_post:
                suffixes = prepare_post(item)
            else:
                if any(getattr(item, key) is not None for key in ("downscale_max_dim", "resize", "crop_center")):
                    raise ValueError("Post-processing requires api_image_gen_post.py")
                suffixes = []
            outputs = build_output_paths(item.out, output_format, item.n)
            derived = [derive_downscale_path(path, suffix) for path in outputs for suffix in suffixes]
            if len(set(outputs + derived)) != len(outputs + derived):
                raise ValueError("Output filenames overlap; use distinct post-processing suffixes")
            if not item.dry_run and not item.force and any(path.exists() for path in outputs + derived):
                raise ValueError("Output already exists; select a new out-dir or use --force")
            runtime = None if item.dry_run else resolve_runtime_config(item.profile)
            jobs.append(BatchJob(index, str(job.get("id", f"job-{index:04d}")), item, payload,
                                 output_format, inputs, derived, runtime))
            if len(jobs) > 500:
                raise ValueError("A batch accepts at most 500 jobs")
        except (ValueError, TypeError, AttributeError, OSError, SystemExit) as exc:
            _die(f"Invalid batch job at line {line_number}: {exc}")
    if not jobs:
        _die("Batch input contains no jobs.")
    return jobs


def retry_delay(error: ImageAPIError, attempt: int) -> float:
    """优先解析 Retry-After 秒数或日期，否则指数退避；单次等待最多 60 秒。"""

    if error.retry_after:
        try:
            delay = float(error.retry_after)
        except ValueError:
            try:
                delay = (parsedate_to_datetime(error.retry_after) - datetime.now(timezone.utc)).total_seconds()
            except (TypeError, ValueError, OverflowError):
                delay = 2 ** attempt
    else:
        delay = 2 ** attempt
    return max(0.0, min(60.0, delay))


def run_job(job: BatchJob, args: argparse.Namespace, stop: Event, process_output: Optional[Callable]) -> dict:
    """重试范围仅覆盖 API 请求；下载、落盘与后处理失败直接记入任务结果。"""

    result = {"index": job.index, "id": job.label, "command": job.args.command,
              "profile": job.runtime.name, "status": "failed", "attempts": 0,
              "output_dir": str(Path(job.args.out).parent), "outputs": [], "derived_outputs": []}
    saved = []
    try:
        for attempt in range(1, args.max_attempts + 1):
            result["attempts"] = attempt
            try:
                print(f"[{job.label}] attempt {attempt}/{args.max_attempts}", file=sys.stderr)
                response = request_images(job.runtime, job.payload, job.inputs)
                break
            except ImageAPIError as exc:
                if not exc.retryable or attempt == args.max_attempts or stop.is_set():
                    raise
                delay = retry_delay(exc, attempt)
                print(f"[{job.label}] retrying in {delay:.1f}s: {exc}", file=sys.stderr)
                if stop.wait(delay):
                    raise
        save_image_results(response, job.args, job.output_format, saved)
        if process_output:
            for path in saved:
                result["derived_outputs"].extend(str(value) for value in process_output(job.args, path, job.output_format))
        result["status"] = "succeeded"
    except (Exception, SystemExit) as exc:
        result["error"] = str(exc).replace(job.runtime.api_key, "[redacted]")
        if isinstance(exc, ImageAPIError):
            result["http_status"] = exc.status
    result["outputs"] = [str(path) for path in saved]
    print(f"[{job.label}] {result['status']}", file=sys.stderr)
    return result


def run_batch(args: argparse.Namespace, prepare_post: Optional[Callable], process_output: Optional[Callable]) -> int:
    """有界派发任务，失败停止模式仅停止后续派发，并将最终结果按输入顺序写入报告。"""

    jobs = prepare_jobs(args, prepare_post)
    if args.dry_run:
        preview = [{"index": job.index, "id": job.label, "command": job.args.command,
                    **build_request_preview(job.args, job.payload, job.output_format, job.derived, job.inputs)} for job in jobs]
        print(json.dumps({"dry_run": True, "concurrency": args.concurrency,
                          "max_attempts": args.max_attempts, "fail_fast": args.fail_fast,
                          "jobs": preview}, ensure_ascii=False, indent=2))
        return 0
    stop = Event()
    results = {}
    cursor = 0
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        pending = {}
        while cursor < len(jobs) or pending:
            while not stop.is_set() and cursor < len(jobs) and len(pending) < args.concurrency:
                job = jobs[cursor]
                pending[pool.submit(run_job, job, args, stop, process_output)] = job
                cursor += 1
            if not pending:
                break
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                job = pending.pop(future)
                result = future.result()
                results[job.index] = result
                if args.fail_fast and result["status"] == "failed":
                    stop.set()
    for job in jobs[cursor:]:
        results[job.index] = {"index": job.index, "id": job.label, "command": job.args.command,
                              "status": "skipped", "reason": "fail_fast", "attempts": 0,
                              "outputs": [], "derived_outputs": []}
    ordered = [results[job.index] for job in jobs]
    report_path = args.out_dir.expanduser().resolve() / "batch-results.json"
    report = {"report": str(report_path), "input": str(args.input.expanduser().resolve()),
              "concurrency": args.concurrency, "max_attempts": args.max_attempts,
              "summary": {"total": len(jobs),
              **{status: sum(item["status"] == status for item in ordered)
                 for status in ("succeeded", "failed", "skipped")}}, "jobs": ordered}
    report_path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(report, ensure_ascii=False, indent=2)
    report_path.write_text(content + "\n", encoding="utf-8", newline="\n")
    print(content)
    return 1 if report["summary"]["failed"] or report["summary"]["skipped"] else 0


def add_batch_command(subparsers, prepare_post: Optional[Callable] = None,
                      process_output: Optional[Callable] = None) -> None:
    """为普通和后处理入口注册批量命令；默认并发 3、每个请求最多尝试 3 次。"""

    parser = subparsers.add_parser("batch", help="Run JSONL generation or editing jobs")
    add_image_arguments(parser, batch=True)
    parser.add_argument("--input", type=Path, required=True, help="UTF-8 JSONL job file")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--concurrency", type=int, choices=range(1, 26), default=3)
    parser.add_argument("--max-attempts", type=int, choices=range(1, 11), default=3)
    parser.add_argument("--fail-fast", action="store_true", help="Stop dispatching after a failed job; finish running work")
    parser.set_defaults(func=lambda args: run_batch(args, prepare_post, process_output))
