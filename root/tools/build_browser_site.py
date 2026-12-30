"""Build the static GitHub Pages browser playtest artifact."""

import argparse
import importlib.util
import json
import math
import os
import shutil
import struct
import tempfile
from dataclasses import dataclass
from pathlib import Path


PYODIDE_VERSION = "314.0.7"


def _repository_root():
    return Path(__file__).resolve().parents[2]


def validate_output_root(output_root, repository_root=None):
    repository_root = Path(repository_root or _repository_root()).resolve()
    output_root = Path(output_root).resolve()
    try:
        relative_output = output_root.relative_to(repository_root)
    except ValueError:
        system_temp_root = Path(tempfile.gettempdir()).resolve()
        if output_root == system_temp_root or system_temp_root not in output_root.parents:
            raise ValueError(
                "external build output must be a descendant of the system temp directory"
            )
        return output_root

    web_dist = (repository_root / "root" / "web" / "dist").resolve()
    pages_dist = (repository_root / "root" / "pages-dist").resolve()
    if (
        output_root == web_dist
        or output_root == pages_dist
        or pages_dist in output_root.parents
    ):
        return output_root

    if os.environ.get("DD_KEEP_PREVIEWS") != "1":
        raise ValueError("custom repository build output requires DD_KEEP_PREVIEWS=1")
    if not any(part.startswith(".pytest-tmp-") for part in relative_output.parts):
        raise ValueError("preview output must use a gitignored .pytest-tmp-* path")
    return output_root


def _runtime_builder():
    path = Path(__file__).with_name("build_browser_runtime.py")
    spec = importlib.util.spec_from_file_location("browser_runtime_builder", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build_runtime


def _ui_contract():
    path = Path(__file__).resolve().parents[1] / "native/tools/product_contract.py"
    spec = importlib.util.spec_from_file_location("portable_ui_contract", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@dataclass(frozen=True)
class SiteBuildResult:
    output_root: Path
    runtime_file_count: int


def _copy(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(Path(source).read_bytes())


def _resolve_environment_scenes(catalog, environment_root):
    """Compile the active environment layers to the browser painter format."""
    manifest = json.loads((environment_root / "environments.json").read_text(encoding="utf-8"))
    canvas = manifest["canvas"]
    if manifest["schemaVersion"] != 1 or canvas != [1920, 1080]:
        raise ValueError("unsupported environmental manifest version or world dimensions")

    def register_asset(asset_id):
        if asset_id in catalog["clips"]:
            raise ValueError(f"environmental asset shadows a graphical clip: {asset_id}")
        asset = manifest["assets"][asset_id]
        path = Path(asset["path"])
        source = (environment_root / path).resolve()
        if (path.anchor or ".." in path.parts or path.suffix != ".png" or
                not source.is_relative_to(environment_root.resolve())):
            raise ValueError(f"invalid environmental artwork path for {asset_id}: {path}")
        with source.open("rb") as image:
            header = image.read(24)
        if header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" or len(header) != 24:
            raise ValueError(f"invalid environmental PNG: {source}")
        width, height = struct.unpack(">II", header[16:])
        clip = {"path": "environments/" + path.as_posix(), "pivot": [0, 0]}
        if "cell" in asset:
            cell_width, cell_height = asset["cell"]
            columns, count, frame_ms = (asset[name] for name in ("columns", "frames", "frameMs"))
            fields = (cell_width, cell_height, columns, count, frame_ms)
            if (any(type(value) is not int or value <= 0 for value in fields) or
                    asset["playback"] != "loop" or
                    width != cell_width * columns or height % cell_height or
                    count > columns * (height // cell_height)):
                raise ValueError(f"invalid environmental loop atlas: {asset_id}")
            clip.update(cell=asset["cell"], columns=columns, times=[frame_ms] * count)
        else:
            if not width or not height:
                raise ValueError(f"invalid environmental artwork dimensions: {asset_id}")
            clip.update(cell=[width, height], columns=1, times=[])
        catalog["clips"][asset_id] = clip

    registered = set()

    def resolve_layer(layer):
        layer = {"asset": layer} if isinstance(layer, str) else layer
        if "placement" in layer:
            if len(layer) != 1:
                raise ValueError(f"unexpected placement override: {layer}")
            layer = manifest["placements"][layer["placement"]]
        if set(layer) - {"asset", "origin", "size", "opacity", "offsetMs"}:
            raise ValueError(f"unsupported production environmental layer: {layer}")
        asset_id = layer["asset"]
        if asset_id not in registered:
            register_asset(asset_id)
            registered.add(asset_id)
        origin = layer.get("origin", [0, 0])
        size = layer.get("size", catalog["clips"][asset_id]["cell"])
        opacity = layer.get("opacity", 1)
        offset = layer.get("offsetMs", 0)
        if (len(origin) != 2 or len(size) != 2 or
                any(not isinstance(value, (int, float)) or not math.isfinite(value)
                    for value in (*origin, *size, opacity, offset)) or
                min(size) <= 0 or not 0 <= opacity <= 1 or offset < 0):
            raise ValueError(f"invalid environmental placement: {layer}")
        return {"clip": asset_id, "anchor": origin, "size": size, "opacity": opacity, "offset": offset}

    for scene_id, item in catalog["scenes"].items():
        if "environment" not in item:
            continue
        if set(item) - {"environment", "standard"}:
            raise ValueError(f"duplicate environmental composition: {scene_id}")
        scene = manifest["environments"][item["environment"]]
        before = [resolve_layer(layer) for layer in scene["beforeActors"]]
        if not before:
            raise ValueError(f"environment has no production artwork: {scene_id}")
        catalog["scenes"][scene_id] = {
            **{key: value for key, value in item.items() if key != "environment"},
            "label": scene["name"],
            "before": before,
            "after": [resolve_layer(layer) for layer in scene["afterActors"]],
        }


def build_site(source_root, output_root, shell_root=None, bridge_path=None, portable_ui=None):
    """Stage one deterministic static site around the authoritative app archive."""
    repository_root = _repository_root()
    source_root = Path(source_root)
    output_root = validate_output_root(output_root, repository_root)
    ui_identity = None
    if portable_ui is not None:
        portable_ui = Path(portable_ui).resolve()
        if portable_ui.is_relative_to(output_root) or output_root.is_relative_to(portable_ui):
            raise ValueError("Portable UI input and site output must be separate")
        ui_identity = _ui_contract().verify_ui_artifact(portable_ui)
    shell_root = Path(shell_root or repository_root / "root" / "web" / "play")
    bridge_path = Path(bridge_path or repository_root / "root" / "web" / "python" / "dd_bridge.py")
    asset_root = repository_root / "root" / "res"
    logo_path = asset_root / "Dungeon Drifters Logo.png"
    music_path = asset_root / "music" / "theme.m4a"
    icon_names = (
        "exit-fullscreen.png",
        "fullscreen.png",
        "music-off.png",
        "music-on.png",
        "restart.png",
    )
    icon_paths = tuple(asset_root / "icons" / name for name in icon_names)
    drifter_sprites = {
        "branoc.png": (
            asset_root / "sprites" / "Ser Branoc" / "Ser Branoc Sprite.png"
        ),
        "azhvielle.png": (
            asset_root / "sprites" / "Azhvielle" / "Azhvielle Sprite.png"
        ),
        "zhaivra.png": (
            asset_root / "sprites" / "Zhaivra Kelyth" / "Zhaivra Kelyth Sprite.png"
        ),
        "joruun.png": (
            asset_root / "sprites" / "Joruun Veyr" / "Joruun Veyr Sprite.png"
        ),
    }
    m8_visual_assets = {
        "regions/drowned-reliquary.webp": asset_root / "m8" / "regions" / "drowned-reliquary.webp",
        "regions/ashen-vault.webp": asset_root / "m8" / "regions" / "ashen-vault.webp",
        "portraits/reliquary-sentinel.webp": asset_root / "m8" / "portraits" / "reliquary-sentinel.webp",
        "portraits/brine-oracle.webp": asset_root / "m8" / "portraits" / "brine-oracle.webp",
        "portraits/drowned-stalker.webp": asset_root / "m8" / "portraits" / "drowned-stalker.webp",
        "portraits/ashbound-hound.webp": asset_root / "m8" / "portraits" / "ashbound-hound.webp",
        "portraits/tidebound-curator.webp": asset_root / "m8" / "portraits" / "tidebound-curator.webp",
        "portraits/ashen-regent.webp": asset_root / "m8" / "portraits" / "ashen-regent.webp",
    }

    parchment = asset_root / "misc" / "map_parchment.png"
    woodland = shell_root / "woodland"
    woodland_modules = (
        "catalog.mjs", "projection.mjs", "scene.mjs", "presentation_client.mjs",
        "presentation_delivery.mjs", "presentation_wasm.mjs", "deadline_schedule.mjs", "verified_images.mjs",
        "battle.mjs", "batch_projection.mjs", "scene_feedback.mjs", "woodland.css",
    )
    resource_modules = ("deadline_queue.mjs", "verified_images.mjs", "select_resource_uses.mjs", "batch_preparation.mjs")
    resources = shell_root / "resources"
    catalog = json.loads((woodland / "catalog.json").read_text(encoding="utf-8"))
    _resolve_environment_scenes(catalog, asset_root / "environments")
    woodland_art = tuple(dict.fromkeys(entry["path"] for entry in catalog["clips"].values()))
    for path in woodland_art:
        relative = Path(path)
        source = (asset_root / relative).resolve()
        if (relative.anchor or ".." in relative.parts or
                not source.is_relative_to(asset_root.resolve()) or source.suffix != ".png"):
            raise ValueError("invalid Woodland Road art path: " + path)

    required = (
        *(woodland / name for name in woodland_modules),
        *(resources / name for name in resource_modules),
        *(asset_root / path for path in woodland_art),
        shell_root / "index.html",
        shell_root / "styles.css",
        shell_root / "js" / "pyd4_runtime.js",
        shell_root / "js" / "pyd4_startup.js",
        shell_root / "js" / "pyd4_audio.js",
        shell_root / "js" / "pyd4_viewport.js",
        shell_root / "js" / "pyd4_renderer_shared.js",
        shell_root / "js" / "pyd4_character_renderer.js",
        shell_root / "js" / "pyd4_hub_renderer.js",
        shell_root / "js" / "pyd4_route_renderer.js",
        shell_root / "js" / "pyd4_overworld_renderer.js",
        shell_root / "js" / "pyd4_battle_renderer.js",
        shell_root / "js" / "pyd4.js",
        shell_root / "python" / "boot.py",
        bridge_path,
        logo_path,
        music_path,
        *icon_paths,
        *drifter_sprites.values(),
        *m8_visual_assets.values(),
        parchment,
    )
    missing = [path for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError("browser site input missing: " + ", ".join(map(str, missing)))

    if output_root.exists():
        if output_root.is_dir():
            shutil.rmtree(output_root)
        else:
            output_root.unlink()
    output_root.mkdir(parents=True, exist_ok=True)

    _copy(shell_root / "index.html", output_root / "index.html")
    _copy(shell_root / "styles.css", output_root / "styles.css")
    _copy(shell_root / "js" / "pyd4_runtime.js", output_root / "js" / "pyd4_runtime.js")
    _copy(shell_root / "js" / "pyd4_startup.js", output_root / "js" / "pyd4_startup.js")
    _copy(shell_root / "js" / "pyd4_audio.js", output_root / "js" / "pyd4_audio.js")
    _copy(shell_root / "js" / "pyd4_viewport.js", output_root / "js" / "pyd4_viewport.js")
    for script_name in (
        "pyd4_renderer_shared.js",
        "pyd4_character_renderer.js",
        "pyd4_hub_renderer.js",
        "pyd4_route_renderer.js",
        "pyd4_overworld_renderer.js",
        "pyd4_battle_renderer.js",
    ):
        _copy(
            shell_root / "js" / script_name,
            output_root / "js" / script_name,
        )
    _copy(shell_root / "js" / "pyd4.js", output_root / "js" / "pyd4.js")
    _copy(shell_root / "python" / "boot.py", output_root / "python" / "boot.py")
    _copy(bridge_path, output_root / "python" / "dd_bridge.py")
    _copy(logo_path, output_root / "assets" / "dungeon-drifters-logo.png")
    _copy(music_path, output_root / "assets" / "theme.m4a")
    for name, source in zip(icon_names, icon_paths):
        _copy(source, output_root / "assets" / "icons" / name)
    for name, source in drifter_sprites.items():
        _copy(source, output_root / "assets" / "drifters" / name)
    for relative_path, source in m8_visual_assets.items():
        _copy(source, output_root / "assets" / "m8" / relative_path)

    _copy(parchment, output_root / "assets" / "woodland" / parchment.name)
    (output_root / "woodland").mkdir(parents=True, exist_ok=True)
    (output_root / "woodland" / "catalog.json").write_text(
        json.dumps(catalog, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8"
    )
    for name in woodland_modules:
        _copy(woodland / name, output_root / "woodland" / name)
    for name in resource_modules:
        _copy(resources / name, output_root / "resources" / name)
    for path in woodland_art:
        _copy(asset_root / path, output_root / "assets" / "woodland" / path)
    if portable_ui is not None:
        shutil.copytree(portable_ui, output_root / "portable-ui")
        for name in ("portable_ui.mjs", "portable_ui_surface.mjs"):
            _copy(woodland / name, output_root / "woodland" / name)

    runtime_path = output_root / "game" / "dd_runtime.zip"
    runtime_file_count = len(_runtime_builder()(source_root, runtime_path))

    qualification_root = output_root / "qualification"
    qualification_source = repository_root / "root" / "web" / "qualification"
    _copy(qualification_source / "index.html", qualification_root / "index.html")
    _copy(qualification_source / "js" / "pyd2.js", qualification_root / "js" / "pyd2.js")
    _copy(qualification_source / "python" / "boot.py", qualification_root / "python" / "boot.py")
    _runtime_builder()(source_root, qualification_root / "game" / "dd_runtime.zip")

    (output_root / ".nojekyll").write_bytes(b"")
    metadata = {
        "pyodide_version": PYODIDE_VERSION,
        "runtime_file_count": runtime_file_count,
        "shell": "play",
    }
    if ui_identity is not None:
        metadata["portable_ui"] = ui_identity["identity_sha256"]
    (output_root / "build-metadata.json").write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return SiteBuildResult(output_root, runtime_file_count)


def refresh_portable_ui(site, package):
    site, package = Path(site).resolve(), Path(package).resolve()
    if package.is_relative_to(site) or site.is_relative_to(package):
        raise ValueError("Portable UI input and site output must be separate")
    contract = _ui_contract()
    identity = contract.verify_ui_artifact(package)
    metadata_path = site / "build-metadata.json"
    metadata = json.loads(metadata_path.read_text("utf-8"))
    if ("portable_ui" not in metadata or not (site / "woodland/portable_ui.mjs").is_file() or
            not (site / "woodland/portable_ui_surface.mjs").is_file()):
        raise ValueError("Refresh requires an existing opt-in portable UI site")
    contract.replace_ui_package(package, site / "portable-ui")
    metadata["portable_ui"] = identity["identity_sha256"]
    metadata_path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _parser():
    repository_root = _repository_root()
    parser = argparse.ArgumentParser(
        description="Build the static Dungeon Drifters GitHub Pages site."
    )
    parser.add_argument("--source", default=str(repository_root / "root" / "src"))
    parser.add_argument(
        "--shell",
        default=str(repository_root / "root" / "web" / "play"),
    )
    parser.add_argument(
        "--bridge",
        default=str(repository_root / "root" / "web" / "python" / "dd_bridge.py"),
    )
    parser.add_argument(
        "--output",
        default=str(repository_root / "root" / "web" / "dist"),
    )
    ui = parser.add_mutually_exclusive_group()
    ui.add_argument("--portable-ui", type=Path, help="Include a verified opt-in portable UI WASM package")
    ui.add_argument("--refresh-portable-ui", type=Path, help="Refresh only the UI package in an opt-in site")
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    if args.refresh_portable_ui:
        refresh_portable_ui(args.output, args.refresh_portable_ui)
        print("DD_UI|SITE_REFRESH|PASS|" + str(Path(args.output).resolve()))
        return
    result = build_site(args.source, args.output, args.shell, args.bridge, args.portable_ui)
    print(
        "PYD6|BUILD|PASS|FILES|%s|OUTPUT|%s"
        % (result.runtime_file_count, result.output_root)
    )


if __name__ == "__main__":
    main()
