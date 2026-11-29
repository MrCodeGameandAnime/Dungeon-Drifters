from pathlib import Path


APP_ROOT = Path(__file__).resolve().parents[1] / "src" / "app"


def test_terminal_input_translation_has_a_separate_owner():
    ui_source = (APP_ROOT / "ui" / "terminal_overworld_ui.py").read_text(
        encoding="utf-8"
    )
    translator_source = (
        APP_ROOT / "ui" / "terminal_overworld_input.py"
    ).read_text(encoding="utf-8")

    assert "self._input_translator.translate_choice(view, choice)" in ui_source
    assert "def translate_choice(self, view, choice):" in translator_source
    assert "app.ui.terminal_overworld_ui" not in translator_source
    assert "def _body_lines(self, view, width):" not in ui_source


def test_terminal_rendering_has_a_screen_renderer_separate_from_the_adapter():
    ui_source = (APP_ROOT / "ui" / "terminal_overworld_ui.py").read_text(
        encoding="utf-8"
    )
    renderer_path = APP_ROOT / "ui" / "terminal_overworld_renderer.py"
    renderer_source = renderer_path.read_text(encoding="utf-8")

    assert "self._renderer.render_lines(view, width)" in ui_source
    assert "def _body_lines(self, view, width):" not in ui_source
    assert "class TerminalOverworldRenderer:" in renderer_source
    assert "def _body_lines(self, view, width):" in renderer_source
    assert "def _hub_economy_lines(view):" in renderer_source
    assert "def _equipment_lines(view):" in renderer_source
    assert "def _map_lines(self, view, width):" in renderer_source
    assert "app.ui.terminal_overworld_ui" not in renderer_source
