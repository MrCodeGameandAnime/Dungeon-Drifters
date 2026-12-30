"""Build the opt-in presentation proof with the pinned Emscripten SDK."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "native/tools"))
from product_contract import (UI_JSON_SHA, UI_SOURCES, emit_ui_build_source, replace_ui_package, stage_ui_fonts,
                              ui_identity, verify_ui_artifact)

SDK_VERSION = "7.0.5"
SDK_REVISION = "8a4769663e53a3b44b1da03809cb079b45e032a4"
JSON_SHA = UI_JSON_SHA
EXPORTS = ("malloc", "free", "dd_load", "dd_prepare", "dd_error", "dd_clip_name",
           "dd_name", "dd_duration", "dd_required_clips", "dd_clip_uses", "dd_sample", "dd_advance", "dd_cancel",
           "dd_scene_viewport",
           "dd_release_plan", "dd_release_bundle")
UI_EXPORTS = ("malloc", "free", "dd_ui_create", "dd_ui_destroy", "dd_ui_update", "dd_ui_event",
              "dd_ui_frame", "dd_ui_feedback", "dd_ui_build_identity", "dd_ui_build_abi")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compile_ui(python, em, env, output, json_include):
    package = output / "portable-ui"
    identity = stage_ui_fonts(package)
    with tempfile.TemporaryDirectory(prefix="dd-ui-wasm-") as temp:
        shim = Path(temp) / "dd_ui_build_identity.cpp"
        emit_ui_build_source(shim)
        flags = ["-std=c++17", "-O3", "-fexceptions", "-sDISABLE_EXCEPTION_CATCHING=0",
                 "-sMODULARIZE=1", "-sEXPORT_ES6=1", "-sENVIRONMENT=web,worker,node",
                 "-sALLOW_MEMORY_GROWTH=1", "-sFILESYSTEM=0", "-sNO_EXIT_RUNTIME=1",
                 "-sEXPORTED_FUNCTIONS=" + json.dumps(["_" + name for name in UI_EXPORTS], separators=(",", ":")),
                 '-sEXPORTED_RUNTIME_METHODS=["UTF8ToString","stringToUTF8","lengthBytesUTF8","HEAPU8"]']
        subprocess.run([str(python), str(em / "em++.py"), *flags,
                        "-I" + str(ROOT / "presentation/ui"), "-I" + str(ROOT / "presentation/include"),
                        "-I" + str(ROOT / "presentation/ui/fonts"), "-I" + str(json_include.resolve()),
                        *(str(ROOT / "presentation" / source) for source in UI_SOURCES), str(shim),
                        "-o", str(package / "ui.mjs")], env=env, check=True)
    if ui_identity() != identity:
        raise ValueError("Portable UI sources changed during compilation; rebuild")
    manifest = {"schema": 1, "target": "wasm32", "ui": identity,
                "toolchain": {"emscripten": SDK_VERSION, "revision": SDK_REVISION,
                              "optimization": "O3", "exceptions": True},
                "files": {name: sha(package / name) for name in ("ui.mjs", "ui.wasm")}}
    (package / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n",
                                           encoding="utf-8")
    return package


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", required=True, type=Path)
    parser.add_argument("--bundle", type=Path, help="Scene compiler output directory")
    parser.add_argument("--output", required=True, type=Path, help="New output directory")
    parser.add_argument("--json-include", type=Path, default=ROOT / "native/out/vendor")
    parser.add_argument("--site", type=Path, help="Opt in a disposable, already-built browser site")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--portable-ui", action="store_true", help="Also compile the opt-in shared UI module")
    mode.add_argument("--ui-only", action="store_true", help="Compile UI without the scene proof")
    parser.add_argument("--rebuild", action="store_true", help="Refresh an existing --ui-only output")
    args = parser.parse_args()
    if args.rebuild and (not args.ui_only or args.site):
        parser.error("--rebuild requires --ui-only and a separate site refresh")
    if not args.ui_only and not args.bundle:
        parser.error("--bundle is required unless --ui-only is selected")
    sdk = args.sdk.resolve()
    em = sdk / "upstream/emscripten"
    if ((em / "emscripten-version.txt").read_text().strip().strip('"') != SDK_VERSION or
            (em / "emscripten-revision.txt").read_text().strip() != SDK_REVISION or
            (sha(args.json_include / "json.hpp") != JSON_SHA)):
        raise SystemExit("Unexpected Emscripten or JSON dependency identity")
    env = os.environ.copy()
    env["EM_CONFIG"] = str(sdk / ".emscripten")
    python = sdk / "python/3.13.3_64bit/python.exe"
    env["PATH"] = os.pathsep.join(map(str, (python.parent, sdk / "node/24.19.0_64bit",
                                             sdk / "upstream/bin", em))) + os.pathsep + env["PATH"]
    output = args.output.resolve()
    if args.rebuild:
        if not output.is_dir() or {path.name for path in output.iterdir()} != {"portable-ui"}:
            parser.error("--rebuild requires a previous --ui-only output directory")
        verify_ui_artifact(output / "portable-ui", require_current=False)
        with tempfile.TemporaryDirectory(prefix="rebuild-", dir=output) as temp:
            package = compile_ui(python, em, env, Path(temp), args.json_include)
            replace_ui_package(package, output / "portable-ui")
        print("DD_UI|WASM_REBUILD|PASS|" + sha(output / "portable-ui/ui.wasm"))
        return
    output.mkdir(parents=True, exist_ok=False)
    if args.ui_only:
        package = compile_ui(python, em, env, output, args.json_include)
        if args.site:
            site = args.site.resolve()
            if not (site / "woodland/catalog.json").is_file() or (site / "portable-ui").exists():
                raise SystemExit("Choose a fresh built site without a portable-ui package")
            shutil.copytree(package, site / "portable-ui")
        print("DD_UI|WASM_BUILD|PASS|" + sha(package / "ui.wasm"))
        return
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
        if (not (site / "woodland/catalog.json").is_file() or (site / "presentation-proof").exists() or
                (args.portable_ui and (site / "portable-ui").exists())):
            raise SystemExit("Choose a fresh built site without a presentation-proof package")
        shutil.copytree(output, site / "presentation-proof", ignore=shutil.ignore_patterns("portable-ui"))
        shutil.copyfile(ROOT / "web/play/woodland/presentation_wasm.mjs", site / "woodland/presentation_wasm.mjs")
    if args.portable_ui:
        package = compile_ui(python, em, env, output, args.json_include)
        if args.site:
            shutil.copytree(package, site / "portable-ui")
        print("DD_UI|WASM_BUILD|PASS|" + sha(package / "ui.wasm"))
    print("DD_PRESENTATION|WASM_BUILD|PASS|" + manifest["files"]["present.wasm"])


if __name__ == "__main__":
    main()
