# Image generation and editing CLI

Run commands with paths resolved from the installed skill directory. Both generation scripts share the parameters below.

Both scripts provide `generate` for text-only creation, `edit` for local image inputs, and `batch` for a JSONL manifest of generation or editing jobs.

| Parameter | Meaning |
| --- | --- |
| --profile | Profile name from config/config.json; otherwise use its default |
| --prompt | Prompt text; mutually exclusive with --prompt-file |
| --prompt-file | Path to a UTF-8 prompt file |
| --model | Image model; default gpt-image-2.6-sunburst; alternatives include gpt-image-2.6-flare and service-supported gpt-image-2.5 models |
| --size | Image size; default 1024x1024; use auto when supported by the selected service |
| --quality | Service-supported quality; default medium |
| --n | Variants of one prompt, from 1 to 10; default 1 |
| --output-format | png, jpeg or webp; jpg is accepted as jpeg |
| --out | Output file path; an extension is added when absent |
| --force | Allow replacing existing output files |
| --dry-run | Print the request and output paths without calling the API |

## Preview a long prompt

Save the final prompt to a UTF-8 file, then preview:

```powershell
python scripts/api_image_gen.py generate --prompt-file "prompt.txt" --size auto --n 2 --out "output/cover.png" --dry-run
```

The JSON preview contains the prompt, model, size, quality, image count, output format, configuration location and expected filenames. It does not read the API configuration or print credentials. It works before configuration, without network access or third-party packages, and creates no output directories.

After reviewing the parameters, run the command without `--dry-run` to generate using the selected profile.

## Multiple image outputs

For a single image, `--out output/cover.png` produces `output/cover.png`.

For `--n 2`, it produces `output/cover-1.png` and `output/cover-2.png`. All response entries are saved, whether they contain Base64 or an image URL. If the service returns a different count, the script reports the difference and saves every returned image. Numbering uses the larger of the requested and returned counts, so partial multi-image responses keep their numbered names.

## Edit and reference inputs

| Parameter | Meaning |
| --- | --- |
| --image | Required local image path; repeat for up to 16 ordered inputs |
| --mask | Optional PNG alpha mask over the first image |
| --input-fidelity | low or high for supporting models; omit for gpt-image-2 |

Preview an edit with a target and a style reference:

```powershell
python scripts/api_image_gen.py edit --image "layout.png" --image "style.png" --prompt-file "edit-prompt.txt" --size auto --out "output/layout-v2.png" --dry-run
```

The prompt should label Image 1 as the target and Image 2 as the reference, then state which content must remain. Remove `--dry-run` to upload the inputs as multipart data to `/images/edits`. A single image uses the `image` field; multiple images use repeated `image[]` fields. Each file must be at most 50 MB.

For a regional edit, add `--mask "mask.png"`. The mask must match the first image's dimensions and have an alpha channel: transparent areas are editable. See [editing.md](editing.md) for input roles and preservation guidance.

## Optional post-processing

Use `scripts/api_image_gen_post.py` with these additional parameters:

| Parameter | Meaning |
| --- | --- |
| --downscale-max-dim | Maximum edge of a downscaled copy |
| --downscale-suffix | Downscaled-copy suffix; default -web |
| --resize | Exact WIDTHxHEIGHT for a resized copy |
| --crop-center | WIDTHxHEIGHT for a center crop |

Every original is saved before post-processing begins. Derivatives inherit each original's numbered name, for example `cover-1-web.png`, `cover-1-resized.png` and `cover-1-cropped.png`.

Use `--dry-run` to preview original and derived paths without Pillow or credentials. Actual post-processing requires Pillow in the Python environment running the script.

## Batch jobs

Use `batch --input jobs.jsonl --out-dir output/batch` for concurrent independent jobs. Shared model, profile, size, image count and post-processing flags provide defaults; each JSONL job can override them. Batch uses `--out-dir` instead of `--out`, and prompt sources are provided by each job.

`--concurrency` defaults to 3, `--max-attempts` defaults to 3, and `--fail-fast` stops further dispatch after a job fails. `--dry-run` previews all jobs without configuration or network access. Progress goes to stderr; stdout and `batch-results.json` contain the final result report. See [batching.md](batching.md) for manifest fields, output directories, retries and exit codes.
