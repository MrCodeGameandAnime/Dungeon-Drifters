"""Build the opt-in presentation proof with the pinned Emscripten SDK."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SDK_VERSION = "7.0.5"
SDK_REVISION = "8a4769663e53a3b44b1da03809cb079b45e032a4"
JSON_SHA = "aaf127c04cb31c406e5b04a63f1ae89369fccde6d8fa7cdda1ed4f32dfc5de63"
EXPORTS = ("malloc", "free", "dd_load", "dd_prepare", "dd_error", "dd_clip_name",
           "dd_name", "dd_duration", "dd_required_clips", "dd_clip_uses", "dd_sample", "dd_advance", "dd_cancel",
           "dd_release_plan", "dd_release_bundle")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", required=True, type=Path)
    parser.add_argument("--bundle", required=True, type=Path, help="Compiler output directory")
    parser.add_argument("--output", required=True, type=Path, help="New output directory")
    parser.add_argument("--json-include", type=Path, default=ROOT / "native/out/vendor")
    parser.add_argument("--site", type=Path, help="Opt in a disposable, already-built browser site")
    args = parser.parse_args()
    sdk = args.sdk.resolve()
    em = sdk / "upstream/emscripten"
    if ((em / "emscripten-version.txt").read_text().strip().strip('"') != SDK_VERSION or
            (em / "emscripten-revision.txt").read_text().strip() != SDK_REVISION or
            sha(args.json_include / "json.hpp") != JSON_SHA):
        raise SystemExit("Unexpected Emscripten or JSON dependency identity")
    env = os.environ.copy()
    env["EM_CONFIG"] = str(sdk / ".emscripten")
    python = sdk / "python/3.13.3_64bit/python.exe"
    env["PATH"] = os.pathsep.join(map(str, (python.parent, sdk / "node/24.19.0_64bit",
                                             sdk / "upstream/bin", em))) + os.pathsep + env["PATH"]
    args.output.mkdir(parents=True, exist_ok=False)
    output = args.output.resolve()
    flags = ["-std=c++17", "-O3", "-fexceptions", "-sDISABLE_EXCEPTION_CATCHING=0",
             "-sMODULARIZE=1", "-sEXPORT_ES6=1", "-sENVIRONMENT=web,worker,node",
             "-sALLOW_MEMORY_GROWTH=1", "-sFILESYSTEM=0", "-sNO_EXIT_RUNTIME=1",
             "-sEXPORTED_FUNCTIONS=" + json.dumps(["_" + name for name in EXPORTS], separators=(",", ":")),
             '-sEXPORTED_RUNTIME_METHODS=["UTF8ToString","HEAPU8"]']
    subprocess.run([str(python), str(em / "em++.py"), *flags,
                    "-I" + str(args.json_include.resolve()), "-I" + str(ROOT / "presentation/include"),
                    str(ROOT / "presentation/src/evaluator.cpp"), str(ROOT / "presentation/src/route.cpp"),
                    "-o", str(output / "present.mjs")], env=env, check=True)
    for name in ("bundle.json", "assets.browser.json"):
        shutil.copyfile(args.bundle / name, output / name)
    files = ("present.mjs", "present.wasm", "bundle.json", "assets.browser.json")
    manifest = {"schema": 1, "sdk": SDK_VERSION, "revision": SDK_REVISION,
                "files": {name: sha(output / name) for name in files}}
    (output / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n",
                                          encoding="utf-8")
    if args.site:
        site = args.site.resolve()
        if not (site / "woodland/catalog.json").is_file() or (site / "presentation-proof").exists():
            raise SystemExit("Choose a fresh built site without a presentation-proof package")
        shutil.copytree(output, site / "presentation-proof")
        shutil.copyfile(ROOT / "web/play/woodland/presentation_wasm.mjs", site / "woodland/presentation_wasm.mjs")
    print("DD_PRESENTATION|WASM_BUILD|PASS|" + manifest["files"]["present.wasm"])


if __name__ == "__main__":
    main()
