"""Build the static GitHub Pages browser playtest artifact."""

import argparse
import importlib.util
import json
import os
import shutil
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


@dataclass(frozen=True)
class SiteBuildResult:
    output_root: Path
    runtime_file_count: int


def _copy(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(Path(source).read_bytes())


def build_site(source_root, output_root, shell_root=None, bridge_path=None):
    """Stage one deterministic static site around the authoritative app archive."""
    repository_root = _repository_root()
    source_root = Path(source_root)
    output_root = validate_output_root(output_root, repository_root)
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
        "catalog.json", "catalog.mjs", "projection.mjs", "scene.mjs",
        "battle.mjs", "woodland.css",
    )
    catalog = json.loads((woodland / "catalog.json").read_text(encoding="utf-8"))
    woodland_art = tuple(dict.fromkeys(entry["path"] for entry in catalog["clips"].values()))
    for path in woodland_art:
        relative = Path(path)
        source = (asset_root / relative).resolve()
        if (relative.anchor or ".." in relative.parts or
                not source.is_relative_to(asset_root.resolve()) or source.suffix != ".png"):
            raise ValueError("invalid Woodland Road art path: " + path)

    required = (
        *(woodland / name for name in woodland_modules),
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
    for name in woodland_modules:
        _copy(woodland / name, output_root / "woodland" / name)
    for path in woodland_art:
        _copy(asset_root / path, output_root / "assets" / "woodland" / path)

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
    (output_root / "build-metadata.json").write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return SiteBuildResult(output_root, runtime_file_count)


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
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    result = build_site(args.source, args.output, args.shell, args.bridge)
    print(
        "PYD6|BUILD|PASS|FILES|%s|OUTPUT|%s"
        % (result.runtime_file_count, result.output_root)
    )


if __name__ == "__main__":
    main()
