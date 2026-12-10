# Concurrent image batches

## Prepare a JSONL manifest

Use `batch` for multiple independent assets or edits. Each non-empty line is one JSON object, with up to 500 jobs per manifest. Use `n` for variants of that job's prompt.

```jsonl
{"id":"cover","prompt_file":"prompts/cover.txt","out":"cover.png","size":"auto","n":2}
{"id":"diagram-fix","command":"edit","image":["inputs/diagram.png"],"mask":"inputs/mask.png","prompt":"Move only the title into the top margin; preserve all labels and connections.","out":"diagram-v2.png"}
```

| Field | Meaning |
| --- | --- |
| id | Optional label in progress messages and the result report |
| command | generate by default, or edit for image inputs |
| prompt / prompt_file | Exactly one prompt source |
| image | Ordered list of local input paths for edit |
| mask / input_fidelity | Optional edit parameters, with the same model constraints as single requests |
| profile / model / size / quality / n / output_format | Override the corresponding command defaults |
| out | Output filename without directories; defaults to image plus the output extension |
| downscale_max_dim / downscale_suffix / resize / crop_center | Per-job post-processing overrides, using api_image_gen_post.py |

Relative prompt-file, image and mask paths are resolved from the manifest's directory. Output locations are resolved from `--out-dir`, relative to the calling directory. Every job receives its own `job-0001/`, `job-0002/` directory; multi-image results and derivatives keep the existing numbered naming scheme inside it.

All jobs are checked before requests begin. Use a new output directory for a new run, or `--force` when replacing existing results is intended.

## Preview and run

```powershell
python scripts/api_image_gen.py batch --input "jobs.jsonl" --out-dir "output/campaign" --concurrency 3 --max-attempts 3 --dry-run
```

The preview is one JSON object with every job's request and expected output paths. It requires the manifest and any referenced input files, but no API credentials, network access or output directories. Remove `--dry-run` to execute.

Use the same command with `api_image_gen_post.py` for batch post-processing. Command-level generation and post-processing parameters are defaults that each job may override.

## Control concurrency and retries

- `--concurrency`: defaults to 3; accepts 1–25 simultaneous jobs.
- `--max-attempts`: defaults to 3; accepts 1–10 attempts per API request, including the first attempt.
- Temporary HTTP 429, 500, 502, 503 and 504 responses and refused connections can be retried. Retry-After seconds or dates take precedence over exponential backoff; each wait is capped at 60 seconds.
- Timeouts, other HTTP errors and malformed responses are reported without automatic regeneration. Image downloads, file writes and local post-processing are outside the request retry loop.
- `--fail-fast` stops dispatching new jobs after a terminal failure. Running requests finish; pending retry waits stop. Jobs that were not dispatched are marked skipped.

## Read the results

Progress and file messages go to stderr. Stdout contains one final JSON report, also saved as `batch-results.json` under the output directory.

The report preserves manifest order and includes each job's label, command, profile, status, request attempts, saved original paths, completed derivatives and any failure reason. Partial originals remain listed when a later download or save fails; the job's output directory also provides the files available for inspection.

Summary counts distinguish succeeded, failed and skipped jobs. A batch exits with code 0 only when all jobs succeed; failed or skipped jobs produce code 1. Review the failed job records and prepare a new manifest for the jobs that need another attempt.
