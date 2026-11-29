"""Terminal/UI port for renderer-neutral overworld commands."""

from typing import Protocol, runtime_checkable

from app.commands.overworld import *
from app.presentation.overworld_models import OverworldView
from app.runtime_contracts import is_overworld_ui


@runtime_checkable
class OverworldUI(Protocol):
    def render(self, view: OverworldView) -> None:
        ...

    def read_input(self, view: OverworldView) -> OverworldInput:
        ...


_OVERWORLD_UI_CALLABLE_MEMBERS = ("render", "read_input")
