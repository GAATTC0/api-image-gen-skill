# Image inputs and editing

## Choose the input roles

Use `edit` whenever a request includes local image inputs. A reference-guided request may create a new composition; it still uses the edits endpoint to upload its references.

- **Edit target:** preserve the existing image while changing specified details.
- **Reference:** borrow only the stated style, layout, palette or subject features.
- **Compositing material:** insert or combine content from multiple images.

Inspect the inputs first. Describe them by their upload order, such as “Image 1 is the layout to preserve; Image 2 supplies the illustration style.” Repeat `--image` in that order. Use local PNG, JPEG or WebP files, up to 16 images and 50 MB per file. Input order is preserved in the multipart upload.

## Preserve the intended content

State both the requested change and the invariants in the prompt. For example: change only the title position; keep every label, node, arrow direction, color and overall composition unchanged.

For references, identify which features to borrow and which to ignore. For compositing, specify what moves into the base image and how lighting, perspective and scale should match. Repeat the relevant invariants for each revision.

Use the previous output as the next edit target when correcting a specific issue. Save the result under a new filename and compare it with the source before delivery.

## Apply an optional mask

Pass `--mask` with a PNG that has an alpha channel and matches the first input image's dimensions. Fully transparent regions are the edit area; opaque regions indicate content to preserve. With multiple input images, the mask applies to the first image.

Describe the desired change and preservation constraints in the prompt as well. A mask guides the edit; inspect the result for changes beyond the intended region. The CLI checks the mask file and PNG extension; prepare its dimensions and alpha channel before calling the service.

## Select input fidelity

`gpt-image-2` always uses high input fidelity, so omit `--input-fidelity`. Other supporting models can use `--input-fidelity low|high`. Keep the selected profile and model explicit when their editing capabilities differ.

## Preview and process results

Both scripts support `edit --dry-run`. The preview includes `/images/edits`, ordered image paths, an optional mask path and expected output filenames. It needs the input files but does not read their image content or require API credentials.

Editing shares multi-result saving, Base64/URL handling and optional Pillow post-processing with generation. Originals remain unchanged unless replacement is explicitly requested with `--force`. If the configured service rejects the edits endpoint, report its response and request a service that supports editing rather than silently recreating the image from text.
