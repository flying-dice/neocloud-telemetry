#!/usr/bin/env python3
"""Build and verify a sealed Telemetry archive using the published neoc CLI."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

from package_release import package

SOURCE = Path(__file__).resolve().parents[1] / "app"
TARGET = "linux_x64"
RUNTIME = "0.4.0-alpha.2"


def seal(tag: str, output: Path, neoc: str) -> Path:
    with tempfile.TemporaryDirectory(prefix="telemetry-release-") as scratch:
        root = Path(scratch)
        source = package(SOURCE, tag, root)
        project = root / "project"
        project.mkdir()
        with tarfile.open(source) as archive:
            members = archive.getnames()
            for name in members:
                target = project / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.extractfile(name).read())
        manifest = json.loads((project / "neocloud.json").read_text(encoding="utf-8"))
        app, version, entry = (json.dumps(manifest[key]) for key in ("app", "version", "entry"))
        (project / "loom.config.luau").write_text(
            f"""return {{
    package = {{ name = {app}, version = {version} }},
    neoc = {{ runtime = "{RUNTIME}", entry = {entry}, targets = {{ "{TARGET}" }} }},
}}
""",
            encoding="utf-8",
        )
        subprocess.run(
            [neoc, "build", "--project", str(project), "--target", TARGET, "--out", str(root)],
            check=True,
        )
        artifact = root / f"{manifest['app']}-{manifest['version']}-{TARGET}.app.ntar"
        with tarfile.open(artifact) as archive:
            for name in members:
                archived = archive.extractfile(name)
                if archived is None or archived.read() != project.joinpath(name).read_bytes():
                    raise ValueError(f"The sealed Telemetry archive changed {name}.")
        output.mkdir(parents=True, exist_ok=True)
        return Path(shutil.copyfile(artifact, output / artifact.name)).resolve()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("output", type=Path)
    parser.add_argument("--neoc", default="neoc")
    args = parser.parse_args()
    try:
        print(seal(args.tag, args.output, args.neoc))
    except (KeyError, OSError, ValueError, tarfile.TarError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
