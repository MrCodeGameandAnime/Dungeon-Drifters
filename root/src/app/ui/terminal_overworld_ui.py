"""Terminal input/output adapter for the shared overworld interface."""

import builtins
import shutil
import sys

from app.presentation.overworld_models import OverworldView
from app.ui.terminal_overworld_input import TerminalOverworldInputTranslator
from app.ui.terminal_overworld_renderer import TerminalOverworldRenderer


class TerminalOverworldUI:
    _REJECTED = TerminalOverworldInputTranslator._REJECTED
    _ACTION_KEYS = TerminalOverworldInputTranslator._ACTION_KEYS

    def __init__(
        self,
        *,
        input_func=None,
        output_func=None,
        width_provider=None,
        unicode_enabled=True,
        ansi_enabled=None,
        interactive=None,
    ):
        self._input = input_func or (lambda prompt: builtins.input(prompt))
        self._output = output_func or (lambda message: builtins.print(message))
        self._width_provider = width_provider or (
            lambda: shutil.get_terminal_size((100, 30)).columns
        )
        self._unicode_enabled = bool(unicode_enabled)
        if interactive is None:
            interactive = sys.stdin.isatty() and sys.stdout.isatty()
        if ansi_enabled is None:
            ansi_enabled = interactive
        self._ansi_enabled = bool(ansi_enabled)
        self._interactive = bool(interactive)
        self._input_translator = TerminalOverworldInputTranslator(self._output)
        self._renderer = TerminalOverworldRenderer(
            unicode_enabled=self._unicode_enabled,
            ansi_enabled=self._ansi_enabled,
            interactive=self._interactive,
            option_key=self._input_translator.option_key,
        )

    def render(self, view):
        if not isinstance(view, OverworldView):
            raise TypeError("view must be an OverworldView")
        width = max(1, int(self._width_provider()))
        for line in self._renderer.render_lines(view, width):
            self._output(line)

    def read_input(self, view):
        if not isinstance(view, OverworldView):
            raise TypeError("view must be an OverworldView")
        while True:
            raw_value = self._input("> ")
            if not isinstance(raw_value, str):
                self._output("That option is not available.")
                continue
            choice = raw_value.strip().lower()
            selected = self._translate_choice(view, choice)
            if selected is self._REJECTED:
                continue
            if selected is not None:
                return selected
            self._output("That option is not available.")

    def _translate_choice(self, view, choice):
        return self._input_translator.translate_choice(view, choice)

    def _option_key(self, option, view):
        return self._input_translator.option_key(option, view)

    @staticmethod
    def _merchant_blocked_message(reason):
        return TerminalOverworldRenderer._merchant_blocked_message(reason)

    @staticmethod
    def _disabled_message(reason):
        return TerminalOverworldInputTranslator._disabled_message(reason)
