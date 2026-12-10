from app.commands.battle import ActionIntent as CommandActionIntent
from app.commands.battle import BattleInput as CommandBattleInput
from app.commands.battle import ChooseAction as CommandChooseAction
from app.commands.overworld import OverworldAction as CommandOverworldAction
from app.commands.overworld import OverworldInput as CommandOverworldInput
from app.commands.overworld import ChooseOverworldAction as CommandChooseOverworldAction
from app.presentation.battle_models import ActionIntent as ViewActionIntent
from app.presentation.overworld_models import OverworldAction as ViewOverworldAction
from app.ui.battle_ui import (
    ActionIntent as UiActionIntent,
    BattleInput as UiBattleInput,
    ChooseAction as UiChooseAction,
)
from app.ui.overworld_ui import (
    ChooseOverworldAction as UiChooseOverworldAction,
    OverworldAction as UiOverworldAction,
    OverworldInput as UiOverworldInput,
)


def test_battle_commands_have_one_neutral_owner_and_keep_compatibility_imports():
    assert CommandActionIntent is ViewActionIntent is UiActionIntent
    assert CommandBattleInput is UiBattleInput
    assert CommandChooseAction is UiChooseAction
    assert CommandChooseAction(CommandActionIntent.DEFEND) == UiChooseAction(
        UiActionIntent.DEFEND
    )


def test_overworld_commands_have_one_neutral_owner_and_keep_compatibility_imports():
    assert CommandOverworldAction is ViewOverworldAction is UiOverworldAction
    assert CommandOverworldInput is UiOverworldInput
    assert CommandChooseOverworldAction is UiChooseOverworldAction
    assert CommandChooseOverworldAction(
        CommandOverworldAction.RETURN_TO_HUB
    ) == UiChooseOverworldAction(UiOverworldAction.RETURN_TO_HUB)
