import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZipFile

import pytest


ROOT = Path(__file__).parents[1]
REPOSITORY_ROOT = ROOT.parent
TOOL_PATH = ROOT / "tools" / "build_browser_site.py"
PAGES_TOOL_PATH = ROOT / "tools" / "build_pages_site.py"
WORKFLOW_PATH = ROOT.parent / ".github" / "workflows" / "pages.yml"
SPEC = importlib.util.spec_from_file_location("build_browser_site", TOOL_PATH)
site_builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(site_builder)
PAGES_SPEC = importlib.util.spec_from_file_location("build_pages_site", PAGES_TOOL_PATH)
pages_builder = importlib.util.module_from_spec(PAGES_SPEC)
PAGES_SPEC.loader.exec_module(pages_builder)


def test_site_builder_stages_only_the_static_playtest_and_runtime(tmp_path):
    output = tmp_path / "site"

    result = site_builder.build_site(
        source_root=ROOT / "src",
        output_root=output,
    )

    assert result.runtime_file_count == 394
    with ZipFile(output / "game" / "dd_runtime.zip") as runtime_archive:
        runtime_files = runtime_archive.namelist()
        assert "app/game/party_operations.py" in runtime_files
        assert "app/game/character_operations.py" in runtime_files
        assert "app/game/inventory_operations.py" in runtime_files
    assert (output / "index.html").is_file()
    assert (output / "styles.css").is_file()
    for script_name in (
        "pyd4_runtime.js",
        "pyd4_startup.js",
        "pyd4_audio.js",
        "pyd4_viewport.js",
        "pyd4_renderer_shared.js",
        "pyd4_character_renderer.js",
        "pyd4_hub_renderer.js",
        "pyd4_route_renderer.js",
        "pyd4_overworld_renderer.js",
        "pyd4_battle_renderer.js",
        "pyd4.js",
    ):
        assert (output / "js" / script_name).is_file()
    assert (output / "python" / "boot.py").is_file()
    assert (output / "python" / "dd_bridge.py").is_file()
    assert (output / "game" / "dd_runtime.zip").is_file()
    assert (output / "qualification" / "game" / "dd_runtime.zip").is_file()
    logo_source = ROOT / "res" / "Dungeon Drifters Logo.png"
    logo_output = output / "assets" / "dungeon-drifters-logo.png"
    assert logo_source.is_file()
    assert logo_output.read_bytes() == logo_source.read_bytes()
    music_source = ROOT / "res" / "music" / "theme.m4a"
    music_output = output / "assets" / "theme.m4a"
    assert music_source.is_file()
    assert music_output.read_bytes() == music_source.read_bytes()
    assert (output / ".nojekyll").is_file()
    assert (output / "build-metadata.json").is_file()
    assert not (output / "app").exists()
    assert not (output / "graphics-lab").exists()
    manifest = json.loads((output / "woodland" / "catalog.json").read_text(encoding="utf-8"))
    assert (output / "woodland" / "battle.mjs").is_file()
    assert (output / "woodland" / "batch_projection.mjs").is_file()
    # The standard package omits the opt-in portable UI modules. Its battle
    # entry must still resolve all of its static imports.
    if node := shutil.which("node"):
        result = subprocess.run(
            [node, "--input-type=module", "-e", "await import(process.argv[1])",
             (output / "woodland" / "battle.mjs").as_uri()],
            capture_output=True, text=True, check=False,
        )
        assert result.returncode == 0, result.stderr
    for name in ("deadline_queue.mjs", "verified_images.mjs", "select_resource_uses.mjs", "batch_preparation.mjs"):
        assert (output / "resources" / name).read_bytes() == (ROOT / "web" / "play" / "resources" / name).read_bytes()
    assert (output / "assets" / "woodland" / "map_parchment.png").read_bytes() == (
        ROOT / "res" / "misc" / "map_parchment.png"
    ).read_bytes()
    for entry in manifest["clips"].values():
        path = entry["path"]
        assert (output / "assets" / "woodland" / path).read_bytes() == (ROOT / "res" / path).read_bytes()
    assert not (output / "assets" / "woodland" / "environments" /
                "Dungeon Approach" / "Woodland Road" / "Environment MASTER.png").exists()
    source = json.loads((ROOT / "res" / "environments" / "environments.json").read_text(encoding="utf-8"))
    source_catalog = json.loads((ROOT / "web" / "play" / "woodland" / "catalog.json").read_text(encoding="utf-8"))
    for name, binding in source_catalog["scenes"].items():
        if "environment" not in binding:
            continue
        authored = source["environments"][binding["environment"]]
        for phase, order in (("before", "beforeActors"), ("after", "afterActors")):
            expected = []
            for layer in authored[order]:
                if isinstance(layer, str):
                    expected.append(layer)
                elif "placement" in layer:
                    expected.append(source["placements"][layer["placement"]]["asset"])
                else:
                    expected.append(layer["asset"])
            assert [layer["clip"] for layer in manifest["scenes"][name][phase]] == expected
    for rest in ("woodland-rest", "ritual-rest", "final-rest"):
        tracks = manifest["scenes"][rest]["before"]
        assert {"cflame", "csmoke", "cembers"} <= {layer["clip"] for layer in tracks}
    assert manifest["clips"]["woodland-rest-background"]["path"] == (
        "environments/rests/Woodland Rest/Background.png"
    )
    assert not (output / "assets" / "woodland" / "environments" / "Floor I").exists()



def test_browser_rendering_is_split_by_screen_family_and_combat_boundary():
    javascript = ROOT / "web" / "play" / "js"
    character = (javascript / "pyd4_character_renderer.js").read_text(
        encoding="utf-8"
    )
    hub = (javascript / "pyd4_hub_renderer.js").read_text(encoding="utf-8")
    route = (javascript / "pyd4_route_renderer.js").read_text(encoding="utf-8")
    battle = (javascript / "pyd4_battle_renderer.js").read_text(
        encoding="utf-8"
    )
    overworld = (javascript / "pyd4_overworld_renderer.js").read_text(
        encoding="utf-8"
    )

    assert "function renderEquipment(view)" in character
    assert "function renderHubEconomy(view)" in hub
    assert "function renderExpeditions(view)" in route
    assert "function renderBattle(view)" in battle
    assert "function renderOverworld(view)" in overworld
    assert "renderBattle" not in overworld


def test_browser_map_screens_render_authoritative_route_projections():
    html = (ROOT / "web" / "play" / "index.html").read_text(encoding="utf-8")
    route = (ROOT / "web" / "play" / "js" / "pyd4_route_renderer.js").read_text(
        encoding="utf-8"
    )
    overworld = (
        ROOT / "web" / "play" / "js" / "pyd4_overworld_renderer.js"
    ).read_text(encoding="utf-8")

    assert 'id="route-map-panel"' in html
    assert 'id="route-map-nodes"' in html
    assert 'id="encounter-inspection-panel"' in html
    assert "view.route_map.nodes" in route
    assert "view.encounter_inspection" in route
    assert "renderMap" in overworld
    assert 'map_inspect: "ENCOUNTER INSPECTION"' in overworld


def test_custom_repository_build_output_requires_preview_opt_in(monkeypatch):
    output = REPOSITORY_ROOT / "root" / "web" / ".pytest-tmp-contract-preview"
    monkeypatch.delenv("DD_KEEP_PREVIEWS", raising=False)

    with pytest.raises(ValueError, match="DD_KEEP_PREVIEWS=1"):
        site_builder.validate_output_root(output)
    with pytest.raises(ValueError, match="DD_KEEP_PREVIEWS=1"):
        site_builder.build_site(ROOT / "src", output)
    with pytest.raises(ValueError, match="DD_KEEP_PREVIEWS=1"):
        pages_builder.build_pages_site(output)


def test_preview_opt_in_requires_gitignored_output_path(monkeypatch):
    output = REPOSITORY_ROOT / "root" / "web" / "browser-preview"
    monkeypatch.setenv("DD_KEEP_PREVIEWS", "1")

    with pytest.raises(ValueError, match=r"gitignored \.pytest-tmp-\* path"):
        site_builder.validate_output_root(output)


def test_preview_opt_in_accepts_gitignored_path_and_standard_build_paths(monkeypatch, tmp_path):
    preview = REPOSITORY_ROOT / "root" / "web" / ".pytest-tmp-contract-preview"
    monkeypatch.setenv("DD_KEEP_PREVIEWS", "1")

    assert site_builder.validate_output_root(preview) == preview.resolve()
    assert site_builder.validate_output_root(REPOSITORY_ROOT / "root" / "web" / "dist") == (
        REPOSITORY_ROOT / "root" / "web" / "dist"
    ).resolve()
    assert site_builder.validate_output_root(REPOSITORY_ROOT / "root" / "pages-dist" / "play") == (
        REPOSITORY_ROOT / "root" / "pages-dist" / "play"
    ).resolve()
    assert site_builder.validate_output_root(tmp_path / "site") == (tmp_path / "site").resolve()


def test_external_build_outputs_must_be_strict_descendants_of_system_temp(tmp_path):
    temp_root = Path(tempfile.gettempdir()).resolve()
    safe_output = temp_root / "dd-browser-build-contract"
    outside_output = REPOSITORY_ROOT.parent / "dd-browser-build-contract"

    assert site_builder.validate_output_root(safe_output) == safe_output.resolve()
    with pytest.raises(ValueError, match="descendant of the system temp directory"):
        site_builder.validate_output_root(temp_root)
    with pytest.raises(ValueError, match="descendant of the system temp directory"):
        site_builder.validate_output_root(outside_output)


@pytest.mark.parametrize("builder", ("browser", "pages"))
def test_rejected_external_build_preserves_existing_output(monkeypatch, tmp_path, builder):
    allowed_temp = tmp_path / "system-temp"
    allowed_temp.mkdir()
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(allowed_temp))
    output = tmp_path / "existing-output"
    output.mkdir()
    marker = output / "keep.txt"
    marker.write_text("do not delete", encoding="utf-8")

    with pytest.raises(ValueError, match="descendant of the system temp directory"):
        if builder == "browser":
            site_builder.build_site(ROOT / "src", output)
        else:
            pages_builder.build_pages_site(output)

    assert marker.read_text(encoding="utf-8") == "do not delete"


def test_site_builder_stages_utility_icons_without_modifying_source_images(tmp_path):
    output = tmp_path / "site"

    site_builder.build_site(ROOT / "src", output)

    for name in (
        "exit-fullscreen.png",
        "fullscreen.png",
        "music-off.png",
        "music-on.png",
        "restart.png",
    ):
        source = ROOT / "res" / "icons" / name
        staged = output / "assets" / "icons" / name
        assert source.is_file()
        assert staged.read_bytes() == source.read_bytes()


def test_site_builder_stages_drifter_sprites_without_modifying_source_images(tmp_path):
    output = tmp_path / "site"

    site_builder.build_site(ROOT / "src", output)

    sprites = {
        "branoc.png": Path("Ser Branoc") / "Ser Branoc Sprite.png",
        "azhvielle.png": Path("Azhvielle") / "Azhvielle Sprite.png",
        "zhaivra.png": Path("Zhaivra Kelyth") / "Zhaivra Kelyth Sprite.png",
        "joruun.png": Path("Joruun Veyr") / "Joruun Veyr Sprite.png",
    }
    for output_name, source_relative_path in sprites.items():
        source = ROOT / "res" / "sprites" / source_relative_path
        staged = output / "assets" / "drifters" / output_name
        assert source.is_file()
        assert staged.read_bytes() == source.read_bytes()


def test_site_builder_stages_all_m8_visual_assets_without_modifying_sources(tmp_path):
    output = tmp_path / "site"

    site_builder.build_site(ROOT / "src", output)

    assets = (
        "regions/drowned-reliquary.webp",
        "regions/ashen-vault.webp",
        "portraits/reliquary-sentinel.webp",
        "portraits/brine-oracle.webp",
        "portraits/drowned-stalker.webp",
        "portraits/ashbound-hound.webp",
        "portraits/tidebound-curator.webp",
        "portraits/ashen-regent.webp",
    )
    for relative_path in assets:
        source = ROOT / "res" / "m8" / relative_path
        staged = output / "assets" / "m8" / relative_path
        assert source.is_file()
        assert staged.is_file()
        assert staged.read_bytes() == source.read_bytes()


def test_site_builder_metadata_and_archive_are_deterministic(tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"

    site_builder.build_site(ROOT / "src", first)
    site_builder.build_site(ROOT / "src", second)

    assert (first / "game" / "dd_runtime.zip").read_bytes() == (
        second / "game" / "dd_runtime.zip"
    ).read_bytes()
    assert (first / "build-metadata.json").read_bytes() == (
        second / "build-metadata.json"
    ).read_bytes()
    metadata = json.loads((first / "build-metadata.json").read_text())
    assert metadata == {
        "pyodide_version": "314.0.7",
        "runtime_file_count": 394,
        "shell": "play",
    }


def test_site_paths_are_relative_for_project_pages_deployment(tmp_path):
    output = tmp_path / "site"
    site_builder.build_site(ROOT / "src", output)
    html = (output / "index.html").read_text()
    javascript = (output / "js" / "pyd4.js").read_text()
    runtime_javascript = (output / "js" / "pyd4_runtime.js").read_text()

    assert 'href="styles.css"' in html
    assert 'src="js/pyd4.js"' in html
    assert 'src="js/pyd4_runtime.js"' in html
    assert 'src="assets/theme.m4a"' in html
    assert 'fetch("game/dd_runtime.zip")' in runtime_javascript
    assert 'fetch("python/dd_bridge.py")' in runtime_javascript
    assert "src=\"/" not in html
    assert "fetch(\"/" not in javascript + runtime_javascript


def test_play_navigation_follows_home_on_every_normal_website_page():
    pages = (
        REPOSITORY_ROOT / "index.html",
        *sorted((ROOT / "web" / "site").rglob("*.html")),
    )

    for page in pages:
        html = page.read_text(encoding="utf-8")
        navigation = re.search(
            r'<nav class="site-nav"[^>]*>(.*?)</nav>', html, flags=re.DOTALL
        )
        assert navigation is not None, page
        links = re.findall(
            r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
            navigation.group(1),
            flags=re.DOTALL,
        )
        first_two_labels = [
            re.sub(r"<[^>]+>", "", label).strip() for _, label in links[:2]
        ]
        if page == REPOSITORY_ROOT / "index.html":
            expected_play_href = "play/"
        elif page.parent.name == "characters":
            expected_play_href = "../../play/"
        else:
            expected_play_href = "../play/"

        assert first_two_labels == ["Home", "Play"], page
        assert links[1][0] == expected_play_href, page


def test_pages_workflow_builds_and_deploys_a_staged_site():
    workflow = WORKFLOW_PATH.read_text()

    for required in (
        "branches:\n      - master",
        "actions/checkout@v6",
        "actions/setup-python@v6",
        "python tools/build_pages_site.py --output pages-dist",
        "actions/upload-pages-artifact@v3",
        "actions/deploy-pages@v4",
    ):
        assert required in workflow


def test_pages_builder_preserves_public_site_layout(tmp_path):
    output = tmp_path / "pages"

    pages_builder.build_pages_site(output)

    assert (output / "index.html").is_file()
    assert (output / ".nojekyll").is_file()
    assert (output / "site" / "css" / "site.css").is_file()
    assert (output / "site" / "characters" / "branoc.html").is_file()
    assert (output / "play" / "index.html").is_file()
    assert (output / "play" / "game" / "dd_runtime.zip").is_file()
    assert (output / "play" / "qualification" / "game" / "dd_runtime.zip").is_file()
    assert (output / "res" / "Dungeon Drifters Heros.png").is_file()
    for relative_path in pages_builder.PUBLIC_ASSETS:
        source = ROOT / "res" / relative_path
        staged = output / "res" / relative_path
        assert source.is_file()
        assert staged.read_bytes() == source.read_bytes()
    assert not (output / "root").exists()
    assert not (output / "docs").exists()
    assert not (output / "web_tests").exists()


def test_character_sprite_links_resolve_in_pages_and_readme(tmp_path):
    output = tmp_path / "pages"
    pages_builder.build_pages_site(output)
    sprites = {
        "branoc": (
            "res/sprites/Ser%20Branoc/Ser%20Branoc%20Sprite.png",
            "../../res/sprites/Ser%20Branoc/Ser%20Branoc%20Sprite.png",
            "../root/res/sprites/Ser%20Branoc/Ser%20Branoc%20Sprite.png",
        ),
        "azhvielle": (
            "res/sprites/Azhvielle/Azhvielle%20Sprite.png",
            "../../res/sprites/Azhvielle/Azhvielle%20Sprite.png",
            "../root/res/sprites/Azhvielle/Azhvielle%20Sprite.png",
        ),
        "zhaivra": (
            "res/sprites/Zhaivra%20Kelyth/Zhaivra%20Kelyth%20Sprite.png",
            "../../res/sprites/Zhaivra%20Kelyth/Zhaivra%20Kelyth%20Sprite.png",
            "../root/res/sprites/Zhaivra%20Kelyth/Zhaivra%20Kelyth%20Sprite.png",
        ),
        "joruun": (
            "res/sprites/Joruun%20Veyr/Joruun%20Veyr%20Sprite.png",
            "../../res/sprites/Joruun%20Veyr/Joruun%20Veyr%20Sprite.png",
            "../root/res/sprites/Joruun%20Veyr/Joruun%20Veyr%20Sprite.png",
        ),
    }
    readme = (REPOSITORY_ROOT / "docs" / "README.md").read_text(encoding="utf-8")
    for character, (home_href, profile_href, readme_href) in sprites.items():
        homepage = (output / "index.html").read_text(encoding="utf-8")
        profile = (output / "site" / "characters" / f"{character}.html").read_text(
            encoding="utf-8"
        )
        assert home_href in homepage
        assert profile_href in profile
        assert readme_href in readme
        assert (output / unquote(home_href)).is_file()
        assert (
            output / "site" / "characters" / unquote(profile_href)
        ).resolve().is_file()
        assert (
            REPOSITORY_ROOT / "docs" / unquote(readme_href)
        ).resolve().is_file()


def test_pages_artifact_does_not_include_tests_or_docs(tmp_path):
    output = tmp_path / "site"
    site_builder.build_site(ROOT / "src", output)
    files = tuple(path.relative_to(output).as_posix() for path in output.rglob("*"))

    assert all(not path.startswith(("tests/", "web_tests/", "docs/")) for path in files)
    assert all(not path.endswith((".pyc", ".pytest_cache")) for path in files)
