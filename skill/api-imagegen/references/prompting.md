# Prompt design and visual review

## Match the request

For a detailed request, organize the supplied requirements without inventing content. For a broad request, add useful visual direction such as composition, lighting and the intended use. Choose details that support the asset rather than adding unrelated objects, branding or slogans.

Use a short structured brief when it improves clarity:

```text
Asset: <cover, illustration, diagram, icon or other intended use>
Main request: <the user's subject and goal>
Style: <visual treatment supported by the request>
Composition: <hierarchy, framing, alignment and useful whitespace>
Text: "<exact wording, including punctuation>"
Constraints: <required content, dimensions and items to preserve>
Input images: <Image 1 role; Image 2 role, when present>
Avoid: <specific unwanted elements>
```

Include only the fields that matter. Keep explicit user wording and requested labels intact.

## Keep text and diagrams readable

- Supply every visible label verbatim and specify the reading order.
- Describe the title area, label placement and comfortable margins. Leave space around text, nodes and arrowheads.
- For diagrams, state which nodes connect, the arrow direction and whether a connection is one-way or two-way.
- Give related nodes consistent colors and align their edges. Keep connectors clear of text and avoid crossings.
- Use medium or high quality for dense labels and diagrams. Choose a canvas large enough for the amount of content.
- Spell uncommon words or identifiers explicitly when needed; require the image to reproduce the supplied text exactly.

## Choose variants and output sizes

Use `--n` for alternatives to one prompt. Distinct assets need separate prompts and output paths.

The default size is `1024x1024`; `auto` delegates the size to the service. For `gpt-image-2`, common explicit sizes include `1536x1024`, `1024x1536`, `2048x2048`, `3840x2160` and `2160x3840`. Apply the constraints in SKILL.md when choosing other dimensions.

Use low quality for fast drafts and medium or high quality when text and detail matter. Local resizing and cropping use the separate Pillow script and produce additional files.

## Review and revise

For image inputs, label each image by upload order and role. Describe which properties to preserve in the target and which to borrow from references. For edits, state “change only X; keep Y unchanged” and repeat those invariants during iteration. Read [editing.md](editing.md) when preparing multiple inputs or a mask.

Open the saved image and check:

1. The subject and style match the request.
2. All text is correct, readable and inside the canvas.
3. Spacing, alignment and visual hierarchy are clear.
4. Diagram arrows connect the intended nodes in the right direction.
5. Required details remain present and unwanted elements are absent.

For each revision, address a specific defect and repeat the requirements that must remain. Use `edit` with the previous image to preserve its composition, save under a new filename and review the final selected image again.
