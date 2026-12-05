"""Build a self-contained asset ZIP and launcher-compatible release manifest."""

import argparse
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import quote
import zipfile


def build(root: Path, output: Path, repository: str) -> dict:
    version_text = (root / "VERSION").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[1-9][0-9]*", version_text):
        raise ValueError("VERSION must be a positive integer")
    if int(version_text) > 2147483647:
        raise ValueError("VERSION must fit the launcher's signed 32-bit integer")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Repository must be owner/name")
    files = sorted((root / "UIRes").rglob("*"))
    if not any(path.is_file() for path in files):
        raise ValueError("UIRes contains no assets")
    files += sorted((root / "licenses").rglob("*"))
    files.append(root / "ATTRIBUTION.md")
    for path in files:
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Asset must be an ordinary repository file: {path}")
    files = [path for path in files if path.is_file()]
    tag = f"assets-{version_text}"
    raw_base = f"https://raw.githubusercontent.com/{repository}/{tag}/"
    assets = []
    output.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output / "assets.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            name = path.relative_to(root).as_posix()
            data = path.read_bytes()
            assets.append({
                "FileName": name,
                "Url": raw_base + quote(name, safe="/"),
                "Hash": hashlib.sha1(data).hexdigest().upper(),
            })
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    manifest = {
        "Version": int(version_text),
        "PackageUrl": f"https://github.com/{repository}/releases/download/{tag}/assets.zip",
        "Assets": assets,
    }
    (output / "meta.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", default="lizvik/DalamudAssets")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    repository_root = Path(__file__).resolve().parents[1]
    result = build(repository_root, args.output or repository_root / "dist", args.repository)
    print(f"Built assets-{result['Version']}: {len(result['Assets'])} files")
