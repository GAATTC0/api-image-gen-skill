**中文** | [English](README.en.md)

<div align="center">

![API ImageGen Skill 封面：独立 API 配置、生成与编辑、参考图与蒙版、并发批量任务](docs/images/cover.png)

# API ImageGen Skill

**面向 Agent 的图片生成与编辑 Skill，用独立 API 配置连接你的图片服务。**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](#运行要求)
[![Platforms](https://img.shields.io/badge/Platforms-Windows%20%7C%20Linux%20%7C%20macOS-0F766E)](#核心优势)
[![License](https://img.shields.io/badge/License-Apache--2.0-blue)](LICENSE)

安装一个 Skill · 独立图片 API · 多接口管理 · 图片直接落盘

[快速开始](#快速开始安装到-agent) · [项目介绍](#项目介绍) · [核心优势](#核心优势) · [架构设计](#架构设计) · [环境配置](#环境配置) · [更新与分发](#更新与分发)

</div>

---

## 快速开始：安装到 Agent

### 由 Agent 完成安装

将最新 Release 地址交给你的 Agent，并授权其下载安装包：

> 请从 https://github.com/GAATTC0/api-image-gen-skill/releases/latest 下载最新的 Skill 安装包（api-imagegen-版本号.zip），将解压后的 api-imagegen 目录安装到你的 Skills 目录，读取 SKILL.md 并检查 Python 运行环境，再引导我填写 config/config.json 中的图片 API 配置。普通生成无需安装第三方依赖，需要图片后处理时再准备 Pillow。

安装目录应保留 `api-imagegen/` 这一层。各 Agent 的 Skills 目录和加载方式以自身约定为准。

### 手动安装

1. 前往 [最新 Release](https://github.com/GAATTC0/api-image-gen-skill/releases/latest)，从 Assets 下载最新的 Skill 安装包（api-imagegen-版本号.zip）并解压。
2. 将整个 `api-imagegen/` 目录放入目标 Agent 的 Skills 目录。
3. 准备 Python 3.10 或更高版本；普通生成无需安装第三方依赖。
4. 在 `config/config.json` 填写实际图片 API 信息，并将默认组设为实际配置名称。
5. 按目标 Agent 的方式重新加载 Skill。

也可以从仓库取出 `skill/api-imagegen/`，按同样的目录结构安装。需要本地缩放或裁剪时，在安装副本的 Python 环境中额外安装 Pillow。

## 项目介绍

API ImageGen Skill 将 OpenAI 兼容的图片生成与编辑接口封装为本地 Skill，由 Agent 通过 Python 脚本发起文生图、参考图创作或局部编辑请求，并将结果保存到指定目录。

使用者提供图片 API 地址、专用密钥和创作需求，Agent 负责选择配置、组织提示词、设置模型与尺寸、检查生成结果并交付图片。接入地址与密钥集中保存在安装目录，与 Agent 自身使用的聊天模型配置独立。

## 核心优势

| 优势 | 带来的便利 |
| --- | --- |
| **安装简单** | 普通生成只依赖 Python 标准库，复制 Skill 并填写配置即可使用 |
| **独立 API 配置** | 图片服务单独管理地址与密钥，可使用专用图片网关 |
| **多接口集中管理** | 每个配置组绑定名称、地址和密钥，按名称选择或使用默认组 |
| **跨平台分发** | Windows、Linux、macOS 共用一套源码和同一个 ZIP 包 |
| **适配多种 Agent** | 适用于能够加载 SKILL.md 并执行本地命令的 Agent |
| **兼容两类图片响应** | 自动解码 Base64 图片，或下载接口返回的图片 URL |
| **直接保存到本地** | 生成结果写入指定文件，便于继续放入文档、页面或设计项目 |
| **生成前预览** | 先查看提示词、请求参数和预计产物，再执行生成 |
| **验图后交付** | 指引 Agent 检查文字、裁切和图示连线，再针对问题迭代 |
| **后处理按需启用** | 需要缩放、裁剪时再使用 Pillow，保留原图并另存派生图片 |
| **批量任务可控** | 并发数与重试次数可配置，逐项汇总状态并保留成功产物 |

生成脚本直接调用图片 HTTP API，无需额外常驻服务。默认路径仅保存接口返回的原图；缩放和裁剪由单独的后处理脚本完成。

## 生成能力

| 能力 | 适用场景 |
| --- | --- |
| 文生图 | 根据提示词生成插画、封面、图标与视觉素材 |
| 图片编辑 | 基于原图修正文字、调整布局或替换指定内容 |
| 参考图创作 | 结合输入图片的风格、配色或构图生成新作品 |
| 多图合成 | 按顺序上传多张素材，描述它们在结果中的关系 |
| 蒙版编辑 | 使用首张图片对应的 PNG 透明蒙版指定编辑区域 |
| 模型与画质选择 | 使用服务支持的模型、尺寸、画质和输出格式 |
| 自动尺寸 | 使用 auto 让服务选择尺寸，也可明确指定宽高 |
| 多张候选图 | 同一提示词请求多张结果，逐张编号保存 |
| 批量生成与编辑 | 使用 JSONL 组织多个独立任务，按任务选择配置与参数 |
| 并发与结果汇总 | 控制并发、有限重试，输出成功、失败和跳过任务的报告 |
| 长提示词文件 | 从 UTF-8 文件读取完整的多行创作要求 |
| 请求预览 | 查看生成参数与文件名，普通生成和后处理均支持 |
| 配置组管理 | 添加或更新图片服务配置，并指定默认组 |
| 图片结果落盘 | 将 Base64 或 URL 响应保存到本地路径 |
| 最大边缩放 | 生成适合网页或文档使用的较小派生图片 |
| 指定尺寸缩放 | 按目标宽高导出图片 |
| 中心裁剪 | 从原图中心截取目标尺寸的派生图片 |

默认模型为 **gpt-image-2.6-sunburst**，备选为 **gpt-image-2.6-flare** 或服务支持的 **gpt-image-2.5 系列**等其他模型。Agent 可按任务指定模型；服务不支持所选模型时，可在同一接口配置下选择可用的备选模型并说明变更。

具体参数、调用方式和排障指引集中在 Skill 内，供 Agent 按需读取。

## 架构设计

![API ImageGen Skill 架构设计：Agent、CLI 参数准备、独立配置与批量调度、生成与编辑 API、结果保存与可选后处理](docs/images/architecture.png)

Agent 按任务读取 Skill 指引，准备提示词、原图、参考图和蒙版。两个 CLI 入口共用安装目录中的配置，分别通过 JSON 或 multipart 请求调用生成与编辑接口，将 Base64 或 URL 响应中的全部图片保存到本地；可选 Pillow 后处理另存派生图片。

batch 将 JSONL 清单交给有界线程池，默认并发 3 个任务，每个 API 请求最多尝试 3 次。任务产物保存在独立目录，batch-results.json 汇总状态和文件路径。dry-run 在本地预览请求与产物路径；正式调用时才读取接口配置。

## 环境配置

配置文件固定为：

```text
<Skills 目录>/api-imagegen/config/config.json
```

Skill 指引和脚本都使用这一文件，路径与当前工作目录无关。默认附带[假配置](skill/api-imagegen/config/config.json)，使用前填写实际图片 API 地址与专用密钥，并设置默认组，也可以让 Agent 代为保存。

| 配置项 | 含义 |
| --- | --- |
| default | 默认使用的配置组名称 |
| profiles | 图片 API 配置组列表 |
| name | 配置组名称，用于选择接口 |
| base_url | OpenAI 兼容 API 的基础地址，按任务追加 /images/generations 或 /images/edits |
| api_key | 对应图片服务的专用 API Key |

每个配置组的地址和密钥一起读取。脚本仅使用这个配置文件，不从 Agent 登录信息、聊天模型设置或环境变量补齐凭据。

当前只有占位配置时，通过配置保存脚本首次写入真实地址和密钥，会自动移除占位组并将真实组设为默认，无需额外指定默认组。已有真实配置会保留，包括名为 example 的真实组。

每个安装副本独立保存实际配置。安装包始终附带假配置；使用仓库的安装更新工具时，会保留已有 `config/config.json` 和 `.venv`。

## 运行要求

| 项目 | 要求 |
| --- | --- |
| Python | 3.10 或更高版本 |
| 生成与编辑 | 仅使用 Python 标准库 |
| 可选后处理 | Pillow，按需安装 |
| 网络 | 可访问图片 API；接口返回 URL 时，可访问对应图片地址 |
| 认证 | 图片 API 基础地址与具有图片生成权限的专用 API Key |
| Agent 能力 | 支持本地 Skill，并能执行 Python 命令 |

文生图使用 `/images/generations`，图片输入与编辑使用支持 multipart 上传的 `/images/edits`。模型、尺寸、画质与格式由所选服务决定，Agent 会结合服务能力设置参数。

## 更新与分发

将[最新 Release](https://github.com/GAATTC0/api-image-gen-skill/releases/latest) 地址交给 Agent，下载最新安装包并更新本地安装。仓库提供 `tools/package_skill.py`，用于生成 `dist/api-imagegen-<版本>.zip`，也可通过 `--install-to` 更新指定安装目录。

发布包包含 Skill 入口、Python 脚本、假配置、参考说明、图标、版本文件和 LICENSE。打包工具始终生成假配置，不复制开发目录中的实际凭据；更新已有安装时保留配置和虚拟环境。手动更新时保留本机配置，仅替换其余 Skill 文件。

## 项目结构

```text
api-image-gen-skill/
├── README.md                中文项目介绍与安装说明
├── README.en.md             英文项目介绍与安装说明
├── LICENSE                  Apache License 2.0
├── docs/images/             项目封面与架构设计图
├── tools/package_skill.py   打包与安装更新工具
└── skill/api-imagegen/
    ├── SKILL.md             Agent 入口与生成指引
    ├── VERSION              安装包版本
    ├── config/config.json   默认假配置，安装后填写真实接口
    ├── scripts/             图片请求、批量调度、后处理与配置脚本
    ├── references/          提示词、参数与排障指引
    ├── agents/              Agent 界面元数据
    ├── assets/              Skill 图标
    └── LICENSE              安装包许可
```

## 兼容范围与许可

当前提供文生图、参考图创作、多图合成、蒙版编辑，以及结果的本地缩放和裁剪。接口按 OpenAI 兼容的图片生成与编辑协议接入，支持返回 `data[].b64_json` 或 `data[].url` 的服务。

本项目使用 [Apache License 2.0](LICENSE)。
