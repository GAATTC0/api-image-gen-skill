[中文](README.md) | **English**

<div align="center">

![API ImageGen Skill cover: independent API configuration, generation and editing, references and masks, concurrent batch jobs](docs/images/cover.png)

# API ImageGen Skill

**Image generation and editing for Agents, connecting your image service through independent API configuration.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](#runtime-requirements)
[![Platforms](https://img.shields.io/badge/Platforms-Windows%20%7C%20Linux%20%7C%20macOS-0F766E)](#key-benefits)
[![License](https://img.shields.io/badge/License-Apache--2.0-blue)](LICENSE)

Install one Skill · Independent image API · Multiple API profiles · Images saved directly to disk

[Quick start](#quick-start-install-into-your-agent) · [Overview](#overview) · [Key benefits](#key-benefits) · [Architecture](#architecture) · [Configuration](#configuration) · [Updates and distribution](#updates-and-distribution)

</div>

---

## Quick start: Install into your Agent

### Install with your Agent

Give your Agent the latest Release URL and authorize it to download and install the package:

> Please download the latest Skill package (api-imagegen-version.zip) from https://github.com/GAATTC0/api-image-gen-skill/releases/latest, install the extracted api-imagegen directory into your Skills directory, read SKILL.md and check the Python environment, then guide me through filling in the image API settings in config/config.json. Ordinary generation requires no third-party dependencies; prepare Pillow only when image post-processing is needed.

Keep the `api-imagegen/` directory level in the installation. Each Agent determines its own Skills directory and loading mechanism.

### Manual installation

1. Open the [latest Release](https://github.com/GAATTC0/api-image-gen-skill/releases/latest), download the latest Skill package (api-imagegen-version.zip) from Assets, and extract it.
2. Place the entire `api-imagegen/` directory in your Agent's Skills directory.
3. Prepare Python 3.10 or later; ordinary generation requires no third-party dependencies.
4. Fill in the actual image API details in `config/config.json` and set the default profile to the actual profile name.
5. Reload the Skill using your Agent's mechanism.

You can also take `skill/api-imagegen/` from the repository and install it with the same directory structure. For local resizing or cropping, additionally install Pillow in the installed copy's Python environment.

## Overview

API ImageGen Skill wraps OpenAI-compatible image generation and editing APIs as a local Skill. Agents use Python scripts to request text-to-image generation, reference-guided creation, or targeted edits, and save the results to a specified directory.

You provide the image API URL, dedicated key, and creative requirements. The Agent selects a profile, prepares prompts, sets the model and dimensions, reviews the results, and delivers the images. API URLs and keys are stored together in the installation directory, independently of the Agent's own chat model configuration.

## Key benefits

| Benefit | What it provides |
| --- | --- |
| **Easy installation** | Ordinary generation uses only the Python standard library; copy the Skill and fill in the configuration to get started |
| **Independent API configuration** | Manage image service URLs and keys separately, including dedicated image gateways |
| **Centralized API profiles** | Each named profile binds a URL and key; select it by name or use the default profile |
| **Cross-platform distribution** | Windows, Linux, and macOS share the same source code and ZIP package |
| **Works with multiple Agents** | Suitable for Agents that can load SKILL.md and execute local commands |
| **Two image response formats** | Automatically decode Base64 images or download image URLs returned by the API |
| **Direct local output** | Save generated images to specified files for use in documents, pages, or design projects |
| **Preview before generation** | Review prompts, request parameters, and expected outputs before generating |
| **Review before delivery** | Guide Agents to check text, cropping, and diagram connections, then iterate on issues |
| **Optional post-processing** | Use Pillow only for resizing or cropping; preserve originals and save derivatives separately |
| **Controlled batch jobs** | Configure concurrency and retries, summarize each job's status, and retain successful outputs |

The generation script calls the image HTTP API directly, without an additional background service. The default path saves only the originals returned by the API; a separate post-processing script handles resizing and cropping.

## Generation capabilities

| Capability | Use cases |
| --- | --- |
| Text-to-image generation | Create illustrations, covers, icons, and visual assets from prompts |
| Image editing | Correct text, adjust layouts, or replace specified content in an existing image |
| Reference-guided creation | Create new work using the style, colors, or composition of input images |
| Multi-image compositing | Upload multiple assets in order and describe their relationships in the result |
| Masked editing | Use a transparent PNG mask matching the first image to specify editable regions |
| Model and quality selection | Use models, dimensions, quality levels, and output formats supported by the service |
| Automatic dimensions | Let the service choose dimensions with auto, or specify width and height explicitly |
| Multiple candidates | Request multiple results for one prompt and save each with a numbered filename |
| Batch generation and editing | Organize independent jobs in JSONL, choosing profiles and parameters per job |
| Concurrency and result summaries | Control concurrency and bounded retries, with reports for succeeded, failed, and skipped jobs |
| Long prompt files | Read complete multiline creative requirements from UTF-8 files |
| Request previews | Review generation parameters and filenames for both ordinary generation and post-processing |
| Profile management | Add or update image service profiles and select the default profile |
| Local image output | Save Base64 or URL responses to local paths |
| Maximum-edge downscaling | Create smaller derivatives suitable for websites or documents |
| Exact-size resizing | Export images at the target width and height |
| Center cropping | Crop a derivative of the target size from the center of the original |

The default model is **gpt-image-2.6-sunburst**. Alternatives include **gpt-image-2.6-flare**, service-supported models in the **gpt-image-2.5 family**, and other models. Agents can specify a model for each task; if the service does not support the selected model, they can choose an available alternative within the same API profile and explain the change.

Detailed parameters, invocation methods, and troubleshooting guidance are kept inside the Skill for Agents to read as needed.

## Architecture

![API ImageGen Skill architecture: Agent, CLI parameter preparation, independent configuration and batch scheduling, generation and editing APIs, result saving and optional post-processing](docs/images/architecture.png)

The Agent reads task-specific Skill guidance and prepares prompts, originals, references, and masks. Both CLI entry points share the installation directory's configuration and call generation and editing APIs through JSON or multipart requests, saving every image in Base64 or URL responses locally. Optional Pillow post-processing saves derivatives separately.

batch passes a JSONL manifest to a bounded thread pool, with 3 concurrent jobs and up to 3 attempts per API request by default. Job outputs are saved in separate directories, and batch-results.json summarizes statuses and file paths. dry-run previews requests and output paths locally; API configuration is read only for actual calls.

## Configuration

The configuration file has a fixed location:

```text
<Skills directory>/api-imagegen/config/config.json
```

The Skill guidance and scripts use this file regardless of the current working directory. A [placeholder configuration](skill/api-imagegen/config/config.json) is included by default. Before use, fill in the actual image API URL and dedicated key, and select the default profile. Your Agent can also save these settings for you.

| Setting | Meaning |
| --- | --- |
| default | Name of the default profile |
| profiles | List of image API profiles |
| name | Profile name used to select an API |
| base_url | OpenAI-compatible API base URL; /images/generations or /images/edits is appended for the task |
| api_key | Dedicated API Key for the image service |

Each profile's URL and key are read together. The scripts use only this configuration file; they do not obtain missing credentials from Agent login information, chat model settings, or environment variables.

When only placeholder configuration exists, saving the first real URL and key through the configuration helper automatically removes the placeholder profile and makes the real profile the default, without requiring an explicit default selection. Existing real profiles are preserved, including a real profile named example.

Each installed copy stores its actual configuration independently. Packages always include placeholder configuration. The repository's installation and update tool preserves existing `config/config.json` and `.venv` directories.

## Runtime requirements

| Item | Requirement |
| --- | --- |
| Python | 3.10 or later |
| Generation and editing | Python standard library only |
| Optional post-processing | Pillow, installed as needed |
| Network | Access to the image API and, for URL responses, the corresponding image URLs |
| Authentication | Image API base URL and a dedicated API Key with image generation permission |
| Agent capabilities | Local Skill support and the ability to execute Python commands |

Text-to-image generation uses `/images/generations`; image inputs and editing use `/images/edits` with multipart uploads. Models, dimensions, quality, and formats depend on the selected service, and the Agent chooses parameters according to its capabilities.

## Updates and distribution

Give your Agent the [latest Release](https://github.com/GAATTC0/api-image-gen-skill/releases/latest) URL to download the latest package and update the local installation. The repository provides `tools/package_skill.py` to generate `dist/api-imagegen-<version>.zip`, and `--install-to` can update a specified installation directory.

Packages contain the Skill entry point, Python scripts, placeholder configuration, references, icon, version file, and LICENSE. The packaging tool always generates placeholder configuration and does not copy actual credentials from the development directory. Updates preserve existing configuration and virtual environments. For manual updates, retain your local configuration and replace the other Skill files.

## Project structure

```text
api-image-gen-skill/
├── README.md                Chinese overview and installation instructions
├── README.en.md             English overview and installation instructions
├── LICENSE                  Apache License 2.0
├── docs/images/             Project cover and architecture diagram
├── tools/package_skill.py   Packaging and installation update tool
└── skill/api-imagegen/
    ├── SKILL.md             Agent entry point and generation guidance
    ├── VERSION              Package version
    ├── config/config.json   Placeholder configuration; enter actual API details after installation
    ├── scripts/             Image requests, batch scheduling, post-processing, and configuration scripts
    ├── references/          Prompting, parameters, and troubleshooting guidance
    ├── agents/              Agent UI metadata
    ├── assets/              Skill icon
    └── licenses/LICENSE     Package license
```

## Compatibility and license

The Skill currently provides text-to-image generation, reference-guided creation, multi-image compositing, masked editing, and local resizing and cropping. It connects through OpenAI-compatible image generation and editing protocols and supports services returning `data[].b64_json` or `data[].url`.

This project uses the [Apache License 2.0](LICENSE).
