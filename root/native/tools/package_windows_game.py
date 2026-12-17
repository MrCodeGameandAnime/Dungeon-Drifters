"""Create a self-contained Windows folder and deterministic ZIP from staged data."""

import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path, PurePosixPath


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def package(executable, data, output, archive):
    if output.exists() or archive.exists():
        raise ValueError("output and archive must not already exist")
    manifest = json.loads((data / "game-manifest.json").read_text("utf-8"))
    for name, digest in manifest.items():
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or str(relative) != name:
            raise ValueError(f"invalid data path: {name}")
        if sha256(data / name) != digest:
            raise ValueError(f"data hash mismatch: {name}")
    output.mkdir(parents=True)
    shutil.copyfile(executable, output / "DungeonDrifters.exe")
    for name in sorted(set(manifest) | {"game-manifest.json"}):
        destination = output / "game-data" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(data / name, destination)
    files = {
        path.relative_to(output).as_posix(): sha256(path)
        for path in sorted(output.rglob("*")) if path.is_file()
    }
    (output / "package-manifest.json").write_text(
        json.dumps(files, sort_keys=True, indent=2) + "\n", "utf-8"
    )
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as dest:
        for path in sorted(output.rglob("*")):
            if not path.is_file():
                continue
            name = "DungeonDrifters/" + path.relative_to(output).as_posix()
            entry = zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o100644 << 16
            with path.open("rb") as source, dest.open(entry, "w") as target:
                shutil.copyfileobj(source, target, 1024 * 1024)
    print(f"DD_NATIVE|WINDOWS_PACKAGE|PASS|files={len(files)}|sha256={sha256(archive)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", required=True, type=Path)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--archive", required=True, type=Path)
    args = parser.parse_args()
    package(args.exe, args.data, args.output, args.archive)
