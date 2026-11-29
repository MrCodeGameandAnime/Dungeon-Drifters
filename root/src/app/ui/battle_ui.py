"""Terminal/UI port for renderer-neutral battle commands."""

from typing import Protocol, runtime_checkable

from app.commands.battle import (
    ActionIntent,
    BattleInput,
    ChooseAction,
    ChooseHealingTarget,
    ChooseInventoryCommand,
    ChooseInventoryCompanion,
    ChooseInventoryItem,
    ChooseMove,
    ChooseTarget,
    ConfirmInventoryUse,
    GoBack,
)
from app.player.run_items import InventoryCommand
from app.presentation.battle_models import BattleView
from app.runtime_contracts import has_required_members


@runtime_checkable
class BattleUI(Protocol):
    def render(self, view: BattleView) -> None:
        ...

    def read_input(self, view: BattleView) -> BattleInput:
        ...


_BATTLE_UI_CALLABLE_MEMBERS = ("render", "read_input")


def is_battle_ui(value):
    return has_required_members(
        value,
        _BATTLE_UI_CALLABLE_MEMBERS,
        _BATTLE_UI_CALLABLE_MEMBERS,
    )
