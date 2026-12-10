#!/usr/bin/env python3
"""Package the runtime files of an app into a NeoCloud release asset."""

import argparse
import gzip
import io
import json
from pathlib import Path
import re
import tarfile

APP_NAME = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,46}[a-z0-9])?")
NUMBER = r"(?:0|[1-9][0-9]*)"
PRERELEASE = r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
VERSION_TAG = re.compile(rf"v{NUMBER}\.{NUMBER}\.{NUMBER}{PRERELEASE}")


def bundle_files(source: Path):
    """Select Luau modules and public assets. Leave local and hidden files out."""
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        if any(part.startswith(".") for part in relative.parts):
            continue
        if path.is_symlink():
            raise ValueError(f"symlinks are unsupported in app packages: {relative}")
        if path.is_file() and (relative.parts[0] == "public" or path.suffix in {".lua", ".luau"}):
            yield relative.as_posix(), path


def package(source: Path, tag: str, output: Path) -> Path:
    if VERSION_TAG.fullmatch(tag) is None:
        raise ValueError("use a version tag such as v1.2.3 or v1.2.3-rc.1")

    manifest_path = source / "neocloud.json"
    if manifest_path.is_symlink():
        raise ValueError("neocloud.json must be a file inside the app")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    app = manifest.get("app")
    if not isinstance(app, str) or APP_NAME.fullmatch(app) is None:
        raise ValueError("neocloud.json needs an app name with lowercase letters, digits and inner hyphens")

    files = dict(bundle_files(source))
    entry = manifest.get("entry", "main.luau")
    if not isinstance(entry, str) or entry not in files or Path(entry).suffix not in {".lua", ".luau"}:
        raise ValueError("neocloud.json needs an entry pointing to a Luau file inside the app")

    manifest["version"] = version = tag[1:]
    encoded = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.mkdir(parents=True, exist_ok=True)
    archive = (output / f"{app}-{version}.tar.gz").resolve()
    with (
        archive.open("wb") as stream,
        gzip.GzipFile(fileobj=stream, filename="", mode="wb", mtime=0) as compressed,
        tarfile.open(fileobj=compressed, mode="w") as release,
    ):
        add_file(release, "neocloud.json", encoded)
        for name, path in files.items():
            add_file(release, name, path.read_bytes())
    return archive


def add_file(archive: tarfile.TarFile, name: str, data: bytes) -> None:
    header = tarfile.TarInfo(name)
    header.size = len(data)
    archive.addfile(header, io.BytesIO(data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1] / "app"
    try:
        archive = package(source, args.tag, args.output)
    except (OSError, ValueError, tarfile.TarError) as error:
        parser.error(str(error))
    print(archive)


if __name__ == "__main__":
    main()
