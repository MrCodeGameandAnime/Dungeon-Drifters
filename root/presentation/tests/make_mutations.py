"""Compile isolated authored edits for native/Wasm propagation checks."""

import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from build_presentation import compile_bundle, encode, load_catalog  # noqa: E402


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wasm", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    original, authored = load_catalog()
    boundary = original["clips"]["branoc-idle"]["times"][0]
    for name in ("baseline", "pivot", "timing"):
        catalog = copy.deepcopy(original)
        clip = catalog["clips"]["branoc-idle"]
        if name == "pivot":
            clip["pivot"][0] += 2
        if name == "timing":
            clip["times"][0] += 1
        bundle, maps, _ = compile_bundle(catalog, authored, ROOT / "res")
        folder = args.output / name
        folder.mkdir()
        for filename in ("present.mjs", "present.wasm"):
            shutil.copyfile(args.wasm / filename, folder / filename)
        (folder / "bundle.json").write_bytes(encode(bundle))
        (folder / "assets.browser.json").write_bytes(encode(maps["browser"]))
        files = {name: sha(folder / name) for name in
                 ("present.mjs", "present.wasm", "bundle.json", "assets.browser.json")}
        (folder / "manifest.json").write_bytes(encode({"schema": 1, "sdk": "7.0.5",
            "revision": "8a4769663e53a3b44b1da03809cb079b45e032a4", "files": files}))
    (args.output / "boundary.json").write_bytes(encode({"time": boundary}))


if __name__ == "__main__":
    main()
