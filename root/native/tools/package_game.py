"""Stage the shared native runtime and the authored Dungeon Approach artwork."""

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from package import build_package
from product_contract import authored_identity, portable_ui_requested, stage_ui_fonts, verify_data


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from build_browser_site import _resolve_environment_scenes
from build_presentation import catalog_digest, load_boss_formation, load_formations, projection_digest, validate_product_bundle


def png_size(path):
    with path.open("rb") as image:
        header = image.read(24)
    if len(header) != 24 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
        raise ValueError("not a PNG: " + str(path))
    return struct.unpack(">II", header[16:])


def approach_catalog():
    catalog = json.loads((ROOT / "web/play/woodland/catalog.json").read_text("utf-8"))
    _resolve_environment_scenes(catalog, ROOT / "res/environments")
    catalog["scenes"].pop("hub-portal")
    keys = set()
    for scene in catalog["scenes"].values():
        for layer in scene["before"] + scene["after"]:
            keys.add(layer["clip"])
        if "standard" in scene:
            keys.add(scene["standard"])
    for actor in catalog["actors"].values():
        keys.update(value for name, value in actor.items() if name != "label")
    for action in catalog["actions"].values():
        keys.add(action["clip"])
        keys.update(layer["clip"] for layer in action.get("layers", ()))
    catalog["clips"] = {key: catalog["clips"][key] for key in sorted(keys)}
    catalog.update(formations=load_formations(), boss_formation=load_boss_formation(),
                   catalog_sha256=catalog_digest(), projection_sha256=projection_digest())
    return catalog


def stage(output, ffmpeg, proof=None, authored=False, portable_ui=False):
    if authored and not proof:
        raise ValueError("Authored presentation requires a compiled Approach bundle")
    output = output.resolve()
    if output.exists():
        raise ValueError("output must not exist; choose a new build directory")
    output.mkdir(parents=True)
    build_package(output / "python", game=True)
    catalog = approach_catalog()
    for clip in catalog["clips"].values():
        relative = Path(clip["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("invalid artwork path: " + str(relative))
        source = ROOT / "res" / relative
        width, height = png_size(source)
        cell_width, cell_height = clip["cell"]
        columns = clip["columns"]
        if (cell_width <= 0 or cell_height <= 0 or columns <= 0 or
                width < columns * cell_width or height % cell_height or
                len(clip["times"]) > columns * (height // cell_height)):
            raise ValueError("invalid artwork sheet: " + str(relative))
        # AAPT does not reliably flag UTF-8 ZIP names. Keep packaged paths ASCII.
        staged = relative.as_posix()
        if not staged.isascii():
            staged = "_encoded/" + hashlib.sha256(staged.encode("utf-8")).hexdigest() + ".png"
            clip["path"] = staged
        destination = output / "art" / staged
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    (output / "art").mkdir(exist_ok=True)
    (output / "art/catalog.json").write_text(
        json.dumps(catalog, separators=(",", ":"), ensure_ascii=True), "utf-8"
    )
    if proof:
        bundle = json.loads((proof / "bundle.json").read_text("utf-8"))
        assets = json.loads((proof / "assets.native.json").read_text("utf-8"))
        if authored:
            validate_product_bundle(bundle, catalog)
        if bundle.get("schema") != 1 or set(bundle["clips"]) != set(assets):
            raise ValueError("Invalid presentation proof package")
        for key, asset in assets.items():
            clip = catalog["clips"][key]
            if clip["path"] != asset["path"] and clip["path"] != (
                    "_encoded/" + hashlib.sha256(asset["path"].encode("utf-8")).hexdigest() + ".png"):
                raise ValueError("Presentation path mismatch: " + key)
            digest = hashlib.sha256((output / "art" / clip["path"]).read_bytes()).hexdigest()
            if digest != asset["sha256"] or digest != bundle["clips"][key]["sha256"]:
                raise ValueError("Presentation artwork mismatch: " + key)
        (output / "presentation-proof").mkdir()
        for name in ("bundle.json", "assets.native.json"):
            shutil.copyfile(proof / name, output / "presentation-proof" / name)
    vendor = ROOT / "native/out/vendor"
    for name in ("NotoSans-Regular.ttf", "Noto-LICENSE.txt"):
        shutil.copyfile(vendor / name, output / "art" / name)
    ui = output / "art" / "ui"
    ui.mkdir()
    ui_assets = json.loads((ROOT / "native/presentation/ui_assets.json").read_text("utf-8"))
    for name, source in ui_assets.items():
        shutil.copyfile(ROOT / source, ui / (name + ".png"))
    if portable_ui:
        stage_ui_fonts(output / "ui")
    licenses = output / "licenses"
    licenses.mkdir()
    shutil.copyfile(vendor / "SDL3-3.4.22/LICENSE.txt", licenses / "SDL3.txt")
    shutil.copyfile(vendor / "micropython/LICENSE", licenses / "MicroPython.txt")
    shutil.copyfile(ROOT / "native/THIRD_PARTY_NOTICES.txt", licenses / "Notices.txt")
    subprocess.run([
        ffmpeg, "-nostdin", "-v", "error", "-i", str(ROOT / "res/music/theme.m4a"),
        "-map_metadata", "-1", "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le",
        str(output / "art/theme.wav"),
    ], check=True)
    if authored:
        (output / "native-product.json").write_text(
            json.dumps(authored_identity(output), indent=2, sort_keys=True) + "\n", "utf-8")
    manifest = {
        path.relative_to(output).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(output.rglob("*")) if path.is_file()
    }
    (output / "game-manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", "utf-8"
    )
    if authored or portable_ui:
        verify_data(output, "authored" if authored else "proof" if proof else "legacy", portable_ui)
    print("DD_NATIVE|GAME_PACKAGE|", len(manifest), "files")


def refresh_ui(data):
    data = data.resolve()
    mode = ("authored" if (data / "native-product.json").is_file() else
            "proof" if (data / "presentation-proof").is_dir() else "legacy")
    verify_data(data, mode, portable_ui=True, require_current_ui=False)
    manifest = json.loads((data / "game-manifest.json").read_text("utf-8"))
    with tempfile.TemporaryDirectory(prefix="dd-ui-refresh-", dir=data.parent) as temp:
        staged = Path(temp) / "ui"
        stage_ui_fonts(staged)
        for source in sorted(path for path in staged.rglob("*") if path.is_file()):
            name = "ui/" + source.relative_to(staged).as_posix()
            os.replace(source, data / name)
            manifest[name] = hashlib.sha256((data / name).read_bytes()).hexdigest()
        if mode == "authored":
            product = Path(temp) / "native-product.json"
            product.write_text(json.dumps(authored_identity(data), indent=2, sort_keys=True) + "\n", "utf-8")
            os.replace(product, data / product.name)
            manifest[product.name] = hashlib.sha256((data / product.name).read_bytes()).hexdigest()
        updated = Path(temp) / "game-manifest.json"
        updated.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", "utf-8")
        os.replace(updated, data / updated.name)
    verify_data(data, mode, portable_ui=True)
    print("DD_NATIVE|UI_REFRESH|PASS|" + str(data))


def main():
    parser = argparse.ArgumentParser()
    destination = parser.add_mutually_exclusive_group(required=True)
    destination.add_argument("--output", type=Path)
    destination.add_argument("--refresh-portable-ui", type=Path, help="Refresh UI data in an opt-in package")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    presentation = parser.add_mutually_exclusive_group()
    presentation.add_argument("--presentation-proof", type=Path, help="Include the opt-in portable proof bundle")
    presentation.add_argument("--authored-presentation", type=Path, help="Include the authored product presentation bundle")
    parser.add_argument("--portable-ui", action="store_true", default=portable_ui_requested(),
                        help="Include the opt-in shared UI fonts and identity")
    args = parser.parse_args()
    if args.refresh_portable_ui:
        if args.authored_presentation or args.presentation_proof:
            parser.error("--refresh-portable-ui cannot change the presentation bundle")
        refresh_ui(args.refresh_portable_ui)
        return
    stage(args.output, args.ffmpeg, args.authored_presentation or args.presentation_proof,
          authored=bool(args.authored_presentation), portable_ui=args.portable_ui)


if __name__ == "__main__":
    main()
