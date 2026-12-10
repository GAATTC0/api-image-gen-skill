# Troubleshooting

## Missing or incomplete profile

Check the installed skill's `config/config.json`. Each entry in `profiles` needs `name`, `base_url` and `api_key`. The `default` field must name an existing group unless `--profile` explicitly selects one.

Add or update a group from the skill directory:

```powershell
python scripts/save_imagegen_key.py --name example --base-url https://images.example.invalid/v1 --api-key "<dedicated-image-api-key>" --default
```

The scripts use this file exclusively. Changes to Agent authentication, provider settings or environment variables do not change the image API profile.

## HTTP 403 or image generation not enabled

Check that the selected group's base URL is the intended image endpoint and that its key has image-generation access. The Agent chat proxy and the image endpoint can have different permissions. Ask for corrected configuration when needed; do not silently switch profiles.

## Local post-processing

Generation and editing share the same post-processing options and preserve every returned original before producing derivatives.

The default `scripts/api_image_gen.py` needs only Python's standard library. For resizing, downscaling or center cropping, explain the optional Pillow path and confirm it before running `scripts/api_image_gen_post.py`.

If Pillow is missing, install it for that Python environment:

```powershell
python -m pip install pillow
```

If generation succeeds but local post-processing fails, the source image should already be saved. Check Pillow availability and the requested transform parameters.

## URL response instead of base64

Some gateways return `data[].url` instead of `data[].b64_json`. Both scripts download the returned image URL automatically.

## Preview and prompt files

Use `--dry-run` to inspect the request and expected outputs before generating. It works without API configuration and makes no network requests. A real generation uses the installed skill's config/config.json.

Pass exactly one of `--prompt` and `--prompt-file`. Save prompt files as UTF-8. If the file cannot be read or contains only whitespace, correct the file before retrying.

## Fewer or more images than requested

`--n` requests variants of the same prompt. The service may return a different count; the scripts report it and save every returned image. Check the printed file paths and the service's image-count support before requesting additional generations.

## Unsupported tiny generation size

For `gpt-image-2`, generate at a supported size such as 1024x1024, then use the optional post-processing path for a 256x256 export.

## Image edits or masks rejected

Check that the selected service supports `/images/edits` and multipart uploads. `--image` accepts local files; repeat it for multiple inputs. The mask is a PNG with alpha, has the first image's dimensions and applies only to that image. Transparent regions mark the editable area.

For `gpt-image-2`, remove `--input-fidelity`; that model already uses high fidelity. If the service does not support editing, report its error rather than silently switching profiles or generating a replacement from text.

## Batch failures

Read batch-results.json for per-job status, attempts, saved files and failure reasons. A failed or skipped job makes the command exit with code 1 while successful images remain available. Lower concurrency when the service returns rate-limit errors.

Only temporary API request failures are retried. For a timeout, inspect the service before requesting the image again. For failed downloads or post-processing, inspect the job directory and reuse saved originals rather than regenerating successful requests.
