---
name: api-imagegen
description: Generate or edit images through named OpenAI-compatible image API profiles stored in the skill directory's config/config.json. Use for dedicated image API keys, custom gateways, reference-guided creation, multi-image compositing, masked edits, concurrent JSONL batches and local image outputs.
---

# API ImageGen

Generate or edit images through a dedicated OpenAI-compatible image API and save them locally. Keep each API's name, base URL and key together in this skill's `config/config.json`.

## Configuration

Resolve the config path relative to the installed skill directory, not the working directory. Both generation scripts use the same config:

```json
{
  "default": "example",
  "profiles": [
    {
      "name": "example",
      "base_url": "https://images.example.invalid/v1",
      "api_key": "<dedicated-image-api-key>"
    }
  ]
}
```

- Select a group with `--profile <name>`. When omitted, use `default`.
- Read the base URL and key from the selected group together.
- Do not read or write `~/.codex/auth.json`, inherit the provider in `~/.codex/config.toml`, or override fields from environment variables.
- Do not fall back to `OPENAI_API_KEY` or mix values from different groups.
- If configuration is missing, ask for the missing name, base URL or dedicated key. Save a supplied group with `scripts/save_imagegen_key.py`, then continue.
- Keep credentials in `config/config.json`; do not copy real keys into instructions, examples or logs.

Run from the skill directory to add or update a group:

```powershell
python scripts/save_imagegen_key.py --name example --base-url https://images.example.invalid/v1 --api-key "<dedicated-image-api-key>" --default
```

Saving an existing name updates that group and preserves the other groups. When only an unconfigured placeholder group exists, saving the first real profile removes that placeholder and makes the real profile the default, even without `--default`. A real profile named `example` is preserved. The first group becomes the default automatically; use `--default` to change the default later. The helper prints only a masked key.

## Workflow

1. Identify the intended asset, required dimensions, exact text, destination and visual constraints. Use `generate` for text-only creation. When images provide an edit target, style reference or compositing material, inspect them and use `edit`; label each image's role and preserve its input order. Read [references/editing.md](references/editing.md) for image inputs and masks.
2. Shape the prompt around the user's intent. Preserve detailed requirements; add composition or style details only when they help a broad request. For text-heavy images and diagrams, read [references/prompting.md](references/prompting.md).
3. Choose the API profile, model, size and quality. Default to `gpt-image-2.6-sunburst`; alternatives are `gpt-image-2.6-flare` or a service-supported model from the `gpt-image-2.5` family. Honor an explicitly requested model. If the service reports that the selected model is unavailable, choose a supported alternative from the same profile and report the change; use the service's exact model identifier. Keep `1024x1024` for square drafts; use `auto` when the service should choose the dimensions. `--n` creates variants of one prompt. For many distinct assets or edits, prepare a JSONL manifest and use `batch`; read [references/batching.md](references/batching.md).
4. Put long or multiline prompts in a UTF-8 file and use `--prompt-file`. Use `--dry-run` when a request preview helps check the prompt, parameters and output names.
5. Generate and wait for the process to finish. Save every returned image and keep alternatives under distinct filenames.
6. Open the saved images with the Agent's image viewer. Check the subject, exact text, composition, cropping, arrows and user constraints. Check every image intended for delivery.
7. If a correction is needed, use `edit` with the previous image and state what changes and what stays. Keep each revision as a separate file and review it against the original.
8. Deliver the selected image paths and the final prompt or prompt-file path. For project assets, place the selected files in the project and update consuming references.

## Generation

Use `scripts/api_image_gen.py` for ordinary generation and gateway checks. It uses only Python's standard library and supports responses containing either `data[].b64_json` or `data[].url`.

```powershell
python scripts/api_image_gen.py generate --profile example --model gpt-image-2.6-sunburst --size 1024x1024 --quality medium --out "output.png" --prompt "A friendly robot reading in a sunlit library, warm amber and teal, no text."
```

The bundled profile is a placeholder. If no real profile is configured, ask the user for an image API base URL and dedicated key; replace the example profile or save a real profile with `--default`. With an existing profile, use the default model unless the task or service requires an alternative.

Both scripts support `--prompt-file`, `--dry-run` and `--n 1..10`. Use either `--prompt` or `--prompt-file`. Dry-run prints JSON without reading configuration, requiring credentials, making network requests or creating output directories. See [references/cli.md](references/cli.md) for request previews and output naming.

### Image inputs and editing

Use the `edit` subcommand for reference-guided creation, targeted changes or multi-image compositing. Repeat `--image` in the intended order; use `--mask` for an optional PNG alpha mask over the first image. Both scripts upload images through `/images/edits` using the same profile as generation. Dry-run validates file paths and previews their roles as ordered input paths without uploading them.

For `gpt-image-2`, omit `--input-fidelity`: image inputs already use high fidelity. For models that support the option, `--input-fidelity low|high` is available. See [references/editing.md](references/editing.md) for mask semantics and preservation prompts.

### Batch jobs

Both scripts also provide `batch` with bounded concurrency, finite request retries and a saved result report. Batch jobs may mix generation and editing, and override the profile or model per job. Use `--dry-run` to review the entire manifest before execution. The post-processing script supports batch derivatives with the same per-job filenames and preservation rules.

### Optional local post-processing

Use `scripts/api_image_gen_post.py` only when the user wants local resizing, downscaling, center cropping or derived exports. This path requires Pillow. Explain the optional path and ask whether to use it before switching.

```powershell
python scripts/api_image_gen_post.py generate --profile example --model gpt-image-2.6-sunburst --size 1024x1024 --downscale-max-dim 256 --out "icon.png" --prompt "A clean compact technology icon."
```

Do not silently resize or crop when the requested final dimensions differ from a supported generation size. Confirm the desired treatment first.

## Size constraints

Check the selected service's supported dimensions for `gpt-image-2.6-sunburst`, `gpt-image-2.6-flare` or the chosen `gpt-image-2.5` model. The default size is `1024x1024`; use `auto` when supported. The following local size checks apply only when explicitly selecting the legacy `gpt-image-2` model:

- `auto` lets the service select dimensions; the default remains `1024x1024`.
- Width and height must be multiples of 16.
- The longest edge must be at most 3840 pixels.
- Total pixels must be between 655,360 and 8,294,400.
- The longest-to-shortest edge ratio must not exceed 3:1.

Tiny sizes such as 256x256 require generation at a supported size followed by the optional local post-processing path.

## Long-running requests

Image generation can take several minutes without intermediate output. The scripts allow 300 seconds for each API request. Keep polling a running process until it succeeds, reports an error or times out; do not interpret silence as failure.

If the process finishes without the expected file, inspect stdout, stderr and neighboring outputs. For permission failures or missing models, report the gateway's error and ask for corrected configuration rather than silently switching groups.

## Delivery

- Save the source image to the requested local output path.
- Save all returned images, including when the response count differs from `--n`. Single-image output keeps the requested name; multiple images use numbered filenames.
- Only the optional post-processing script writes local derivatives.
- Inspect selected images before delivery, especially text, cropped edges and diagram connections. Preserve the user's exact wording and visual requirements during iteration.
- Report whether the image was decoded from `b64_json` or downloaded from `url`.
- For troubleshooting, read [references/troubleshooting.md](references/troubleshooting.md).
