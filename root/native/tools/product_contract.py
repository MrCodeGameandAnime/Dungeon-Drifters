"""Validate the native executable/data configuration boundary before a build."""

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[2]
UI_ABI = 1
UI_SCHEMA = 1
UI_JSON_SHA = "aaf127c04cb31c406e5b04a63f1ae89369fccde6d8fa7cdda1ed4f32dfc5de63"
UI_FEATURES = ("overworld-rail-u1", "startup-selection-u2", "overworld-support-u3", "combat-u4")
UI_SOURCES = ("ui/dd_ui.cpp",)
UI_HEADERS = ("ui/dd_ui.h", "ui/core.hpp", "ui/font_layout.hpp", "ui/dd_overworld.hpp", "ui/dd_battle.hpp",
              "ui/dd_feedback.hpp")
UI_FACES = ("gelasio_regular", "gelasio_bold", "noto_sans_regular", "noto_sans_bold")
UI_FONT_BUILD_FILES = ("font_metrics.h", "font_types.h", "text_layout.h", "generate.py",
                       "Gelasio-Variable.ttf", "NotoSans-Variable.ttf")
UI_FONT_LICENSES = ("OFL-Gelasio.txt", "OFL-NotoSans.txt")


def portable_ui_requested():
    return os.environ.get("DD_PORTABLE_UI") == "1"


def canonical_sha256(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def ui_identity():
    presentation = ROOT / "presentation"
    sources = {}
    for name in (*UI_SOURCES, *UI_HEADERS):
        path = presentation / name
        if not path.is_file():
            raise ValueError("Missing portable UI source: " + name)
        sources[name] = sha256(path)
    fonts = presentation / "ui/fonts"
    font_files = (*UI_FONT_BUILD_FILES, *UI_FONT_LICENSES, "font_manifest.json",
                  *(face + ".png" for face in UI_FACES))
    for name in font_files:
        path = fonts / name
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise ValueError("Missing or invalid portable UI font file: " + name)
    manifest = json.loads((fonts / "font_manifest.json").read_text("utf-8"))
    if (manifest.get("schema") != 1 or set(manifest.get("faces", {})) != set(UI_FACES) or
            manifest.get("metrics_sha256") != sha256(fonts / "font_metrics.h") or
            manifest.get("sources") != {name: sha256(fonts / name) for name in UI_FONT_BUILD_FILES
                                        if name.endswith(".ttf")}):
        raise ValueError("Portable UI font metrics or source identity mismatch")
    for face in UI_FACES:
        item = manifest["faces"][face]
        atlas = fonts / (face + ".png")
        with atlas.open("rb") as stream:
            header = stream.read(24)
        if (len(header) != 24 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" or
                struct.unpack(">II", header[16:]) != (item.get("width"), item.get("height")) or
                item.get("atlas") != atlas.name or item.get("sha256") != sha256(atlas) or
                not item.get("glyph_count") or type(item.get("kern_count")) is not int or item["kern_count"] < 0):
            raise ValueError("Portable UI font atlas mismatch: " + face)
    assets = {name: sha256(fonts / name) for name in sorted((*UI_FONT_LICENSES, "font_manifest.json",
                                                           *(face + ".png" for face in UI_FACES)))}
    font_sources = {name: sha256(fonts / name) for name in UI_FONT_BUILD_FILES}
    identity = {"schema": UI_SCHEMA, "abi": UI_ABI, "features": list(UI_FEATURES),
                "source_sha256": canonical_sha256(sources), "sources": sources,
                "font_sources": font_sources, "fonts_sha256": canonical_sha256(assets), "fonts": assets}
    return {**identity, "identity_sha256": canonical_sha256(identity)}


def emit_ui_build_source(path):
    identity = ui_identity()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        '#include "dd_ui.h"\n#include <type_traits>\n'
        '#ifdef DD_UI_ABI_VERSION\nstatic_assert(DD_UI_ABI_VERSION == ' + str(UI_ABI) +
        ', "Portable UI ABI mismatch");\n#endif\n'
        'static_assert(std::is_same<decltype(&dd_ui_create), DD_UI*(*)(void)>::value, "create ABI");\n'
        'static_assert(std::is_same<decltype(&dd_ui_destroy), void(*)(DD_UI*)>::value, "destroy ABI");\n'
        'static_assert(std::is_same<decltype(&dd_ui_update), int(*)(DD_UI*, const char*)>::value, "update ABI");\n'
        'static_assert(std::is_same<decltype(&dd_ui_event), int(*)(DD_UI*, const char*)>::value, "event ABI");\n'
        'static_assert(std::is_same<decltype(&dd_ui_frame), const char*(*)(DD_UI*)>::value, "frame ABI");\n'
        '#if defined(_WIN32)\n#define DD_UI_EXPORT __declspec(dllexport)\n'
        '#elif defined(__GNUC__)\n#define DD_UI_EXPORT __attribute__((visibility("default"), used))\n'
        '#else\n#define DD_UI_EXPORT\n#endif\n'
        'extern "C" DD_UI_EXPORT const char *dd_ui_build_identity() { return "' + identity["identity_sha256"] + '"; }\n'
        'extern "C" DD_UI_EXPORT unsigned dd_ui_build_abi() { return ' + str(UI_ABI) + 'u; }\n', encoding="ascii")


def stage_ui_fonts(output):
    identity = ui_identity()
    fonts = ROOT / "presentation/ui/fonts"
    for name in identity["fonts"]:
        destination = output / "fonts" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((fonts / name).read_bytes())
    (output / "identity.json").write_text(json.dumps(identity, indent=2, sort_keys=True) + "\n", "utf-8")
    return identity


def verify_ui_assets(directory, identity, require_current=True):
    expected_fonts = {*UI_FONT_LICENSES, "font_manifest.json", *(face + ".png" for face in UI_FACES)}
    if (not isinstance(identity, dict) or identity.get("schema") != UI_SCHEMA or identity.get("abi") != UI_ABI or
            not isinstance(identity.get("fonts"), dict) or set(identity["fonts"]) != expected_fonts or
            identity.get("identity_sha256") != canonical_sha256(
                {key: value for key, value in identity.items() if key != "identity_sha256"})):
        raise ValueError("Invalid portable UI identity")
    if require_current and identity != ui_identity():
        raise ValueError("Portable UI source or font identity differs from this checkout")
    fonts = directory / "fonts"
    actual = {path.relative_to(fonts).as_posix(): sha256(path) for path in fonts.rglob("*") if path.is_file()}
    if actual != identity["fonts"]:
        raise ValueError("Portable UI font assets do not match the shared identity")


def write_ui_artifact(path, binary, compiler, config):
    identity = ui_identity()
    if identity["identity_sha256"].encode("ascii") not in binary.read_bytes():
        raise ValueError("Native binary does not contain the portable UI identity")
    record = {"schema": 1, "target": "native", "ui": identity, "binary_sha256": sha256(binary),
              "compiler": compiler, "config": config}
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", "utf-8")


def verify_native_ui_binary(binary, identity):
    record_path = binary.with_name(binary.name + ".ui.json")
    record = json.loads(record_path.read_text("utf-8"))
    if (record.get("schema") != 1 or record.get("target") != "native" or record.get("ui") != identity or
            record.get("binary_sha256") != sha256(binary) or
            identity["identity_sha256"].encode("ascii") not in binary.read_bytes()):
        raise ValueError("Native portable UI binary identity mismatch")
    return {"identity_sha256": identity["identity_sha256"], "binary_sha256": record["binary_sha256"],
            "artifact_sha256": sha256(record_path)}


def verify_ui_artifact(directory, require_current=True):
    identity = json.loads((directory / "identity.json").read_text("utf-8"))
    verify_ui_assets(directory, identity, require_current)
    manifest = json.loads((directory / "manifest.json").read_text("utf-8"))
    files = {name: sha256(directory / name) for name in ("ui.mjs", "ui.wasm")}
    if (manifest.get("schema") != 1 or manifest.get("target") != "wasm32" or
            manifest.get("ui") != identity or manifest.get("files") != files):
        raise ValueError("Portable UI WASM artifact manifest mismatch")
    expected = {"identity.json", "manifest.json", *files, *("fonts/" + name for name in identity["fonts"])}
    actual = {path.relative_to(directory).as_posix() for path in directory.rglob("*") if path.is_file()}
    if actual != expected or any(path.is_symlink() for path in directory.rglob("*")):
        raise ValueError("Portable UI WASM artifact inventory mismatch")
    return identity


def replace_ui_package(source, destination):
    verify_ui_artifact(source)
    if not destination.exists():
        shutil.copytree(source, destination)
        return
    verify_ui_artifact(destination, require_current=False)
    # Publish the manifest last so readers never accept a partially refreshed package.
    files = sorted((path for path in source.rglob("*") if path.is_file()),
                   key=lambda path: (path.name == "manifest.json", path.as_posix()))
    for path in files:
        target = destination / path.relative_to(source)
        temporary = target.with_name(target.name + ".new")
        shutil.copyfile(path, temporary)
        os.replace(temporary, target)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def authored_identity(data):
    identity = {
        "schema": 1,
        "presentation": "authored",
        "resource_experiment": False,
        "catalog_sha256": sha256(data / "art/catalog.json"),
        "bundle_sha256": sha256(data / "presentation-proof/bundle.json"),
        "native_assets_sha256": sha256(data / "presentation-proof/assets.native.json"),
    }
    if (data / "ui/identity.json").is_file():
        identity["portable_ui_sha256"] = sha256(data / "ui/identity.json")
    return identity


def verify_data(data, expected, portable_ui=False, require_current_ui=True):
    data = data.resolve()
    manifest = json.loads((data / "game-manifest.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or not manifest:
        raise ValueError("Native game manifest is empty or invalid")
    for name, digest in manifest.items():
        relative = PurePosixPath(name)
        if (relative.is_absolute() or ".." in relative.parts or str(relative) != name or
                "\\" in name or ":" in name or not isinstance(digest, str) or
                not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise ValueError("Invalid native data manifest entry: " + name)
        path = data / name
        if path.resolve() != path or not path.is_file() or sha256(path) != digest:
            raise ValueError("Missing or changed native data: " + name)
    actual = {path.relative_to(data).as_posix() for path in data.rglob("*") if path.is_file()}
    if actual != set(manifest) | {"game-manifest.json"}:
        raise ValueError("Native data inventory differs from its manifest")
    identity = data / "native-product.json"
    proof = data / "presentation-proof"
    ui = data / "ui"
    if portable_ui:
        ui_identity_data = json.loads((ui / "identity.json").read_text(encoding="utf-8"))
        verify_ui_assets(ui, ui_identity_data, require_current_ui)
    elif ui.exists():
        raise ValueError("Portable UI data requires an explicit opt-in")
    if expected == "authored":
        required = {"native-product.json", "art/catalog.json",
                    "presentation-proof/bundle.json", "presentation-proof/assets.native.json"}
        if not required <= set(manifest) or not identity.is_file():
            raise ValueError("Authored presentation resources are required")
        if json.loads(identity.read_text(encoding="utf-8")) != authored_identity(data):
            raise ValueError("Authored native data identity does not match its resources")
    elif expected in ("legacy", "proof"):
        if identity.exists() or proof.exists() != (expected == "proof"):
            raise ValueError("Native data does not match the " + expected + " configuration")
    else:
        raise ValueError("Unknown native presentation configuration")
    return len(manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--data", type=Path)
    action.add_argument("--ui-sources", action="store_true")
    action.add_argument("--ui-json-sha", action="store_true")
    action.add_argument("--emit-ui-source", type=Path)
    action.add_argument("--write-ui-artifact", type=Path)
    action.add_argument("--verify-ui-binary", type=Path)
    parser.add_argument("--expect", choices=("legacy", "proof", "authored"))
    parser.add_argument("--portable-ui", action="store_true", default=portable_ui_requested())
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--compiler", default="unknown")
    parser.add_argument("--config", default="unknown")
    args = parser.parse_args()
    try:
        if args.ui_sources:
            print(";".join(UI_SOURCES), end="")
            return
        if args.ui_json_sha:
            print(UI_JSON_SHA, end="")
            return
        if args.emit_ui_source:
            emit_ui_build_source(args.emit_ui_source)
            return
        if args.write_ui_artifact:
            if not args.binary:
                parser.error("--write-ui-artifact requires --binary")
            write_ui_artifact(args.write_ui_artifact, args.binary, args.compiler, args.config)
            return
        if args.verify_ui_binary:
            record = verify_native_ui_binary(args.verify_ui_binary, ui_identity())
            print("DD_UI|NATIVE_BINARY|PASS|" + record["identity_sha256"])
            return
        if not args.expect:
            parser.error("--data requires --expect")
        count = verify_data(args.data, args.expect, args.portable_ui)
    except (OSError, ValueError) as error:
        parser.exit(1, "Native data validation failed: " + str(error) + "\n")
    print("DD_NATIVE|DATA_CONTRACT|PASS|" + args.expect + "|files=" + str(count))


if __name__ == "__main__":
    main()
