#!/usr/bin/env python3
"""将名称、接口地址和专用密钥成组保存到技能目录的 config/config.json。"""

from __future__ import annotations

import argparse
import json
from api_image_gen import CONFIG_PATH, _die, load_config


def _mask_key(value: str) -> str:
    if len(value) < 12:
        return "***"
    return value[:6] + "..." + value[-4:]


def _is_placeholder_profile(profile: dict) -> bool:
    """按示例地址和密钥识别未填写的占位组，不依据配置组名称判断。"""
    return (profile.get("base_url", "").rstrip("/") == "https://images.example.invalid/v1"
            or profile.get("api_key") in {"replace-with-your-image-api-key", "<dedicated-image-api-key>"})


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Save a named Image API profile into skill-local config/config.json")
    parser.add_argument("--name", required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--api-key", required=True)
    parser.add_argument("--default", action="store_true", help="Make this profile the default")
    return parser


def main() -> int:
    """保存具名接口配置；首次替换占位组时自动设为默认，保留其他真实配置。"""
    parser = _build_parser()
    args = parser.parse_args()

    profile = {"name": args.name.strip(), "base_url": args.base_url.strip().rstrip("/"), "api_key": args.api_key.strip()}
    if not all(profile.values()):
        _die("name, base-url and api-key must not be empty.")

    config = load_config()
    profiles = config.setdefault("profiles", [])
    # 首次保存真实配置时移除唯一的占位组，避免默认组继续指向假密钥。
    if len(profiles) == 1 and _is_placeholder_profile(profiles[0]) and not _is_placeholder_profile(profile):
        profiles.clear()
        config.pop("default", None)
    existing = next((item for item in profiles if item["name"] == profile["name"]), None)
    if existing is None:
        profiles.append(profile)
    else:
        existing.update(profile)
    if args.default or not config.get("default"):
        config["default"] = profile["name"]

    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    if CONFIG_PATH.exists():
        original = CONFIG_PATH.read_bytes()
        encoding = "utf-8-sig" if original.startswith(b"\xef\xbb\xbf") else "utf-8"
        newline = "\r\n" if b"\r\n" in original else "\n"
        final_newline = newline if original.endswith(b"\n") else ""
    else:
        encoding, newline, final_newline = "utf-8", "\n", "\n"
    content = json.dumps(config, ensure_ascii=False, indent=2).replace("\n", newline) + final_newline
    CONFIG_PATH.write_bytes(content.encode(encoding))

    print(f"Saved profile {profile['name']} to {CONFIG_PATH}")
    print(f"Stored key: {_mask_key(profile['api_key'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
