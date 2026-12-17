"""Build a source-only, hash-manifested DD runtime package for N0."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path


def build_package(output, *, game=False):
    root = Path(__file__).resolve().parents[2]
    output = output.resolve()
    if output.exists():
        raise ValueError("output must not already exist; choose a new build directory")
    sources = (
        (root / "src" / "app", Path("app")),
        (root / "portability" / "micropython", Path("compat")),
        (root / "native" / "python", Path(".")),
    )
    if not game:
        sources += ((root / "native" / "tests", Path("diagnostics")),)
    manifest = {}
    for source_root, destination in sources:
        for source in sorted(source_root.rglob("*.py")):
            if source.is_symlink() or "__pycache__" in source.parts:
                continue
            if game and source_root.name == "python" and source.parent == source_root:
                if source.name not in ("dd_native_game.py", "dd_native_bootstrap.py", "dd_native_storage.py", "dd_native_json.py", "dd_native_re.py"):
                    continue
            relative = destination / source.relative_to(source_root)
            name = relative.as_posix()
            if name in manifest:
                raise ValueError("duplicate package path: " + name)
            target = output / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            manifest[name] = hashlib.sha256(source.read_bytes()).hexdigest()
    if not manifest:
        raise ValueError("empty package")
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print("DD_NATIVE|PACKAGE|", len(manifest), "files")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--game", action="store_true")
    args = parser.parse_args()
    try:
        build_package(args.output, game=args.game)
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
