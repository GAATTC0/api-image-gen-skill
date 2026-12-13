"""打包图片生成 Skill；分发假配置，更新时保留已有配置与虚拟环境。"""

import argparse
import json
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skill/api-imagegen"
CONFIG_PATH = Path("config/config.json")


def example_config() -> bytes:
    """生成发布用假配置，避免把开发目录中的真实凭据打进安装包。"""
    config = {
        "default": "example",
        "profiles": [
            {
                "name": "example",
                "base_url": "https://images.example.invalid/v1",
                "api_key": "replace-with-your-image-api-key",
            }
        ],
    }
    return (json.dumps(config, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def files():
    """选取入口、脚本、说明与图片资源，排除本地环境及运行产物。"""
    for name in ("SKILL.md", "licenses/LICENSE", "VERSION"):
        yield SKILL / name
    for directory, suffixes in (
        ("agents", {".yaml"}),
        ("scripts", {".py"}),
        ("references", {".md"}),
        ("assets", {".png", ".jpg", ".svg"}),
    ):
        for path in sorted((SKILL / directory).rglob("*")):
            if path.is_file() and path.suffix in suffixes and "__pycache__" not in path.parts:
                yield path


def main():
    """生成版本化 ZIP，并按需更新指定的 api-imagegen 安装目录。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install-to", type=Path, help="可选的 api-imagegen 安装目录")
    args = parser.parse_args()
    install = args.install_to.expanduser().resolve() if args.install_to else None
    if install == SKILL.resolve():
        parser.error("安装目录不能是源码目录")

    (SKILL / "licenses").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "LICENSE", SKILL / "licenses/LICENSE")
    version = (SKILL / "VERSION").read_text(encoding="utf-8").strip()
    selected = list(files())
    example = example_config()
    destination = ROOT / "dist" / f"api-imagegen-{version}.zip"
    destination.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in selected:
            archive.write(path, "api-imagegen/" + path.relative_to(SKILL).as_posix())
        archive.writestr("api-imagegen/" + CONFIG_PATH.as_posix(), example)

    if install:
        for path in selected:
            target = install / path.relative_to(SKILL)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        config = install / CONFIG_PATH
        if not config.exists():
            config.parent.mkdir(parents=True, exist_ok=True)
            config.write_bytes(example)

    print(json.dumps({
        "archive": str(destination),
        "files": len(selected) + 1,
        "installedTo": str(install) if install else None,
    }))


if __name__ == "__main__":
    main()
