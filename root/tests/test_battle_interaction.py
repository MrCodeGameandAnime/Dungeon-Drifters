from types import SimpleNamespace

from app.commands.battle import ActionIntent, ChooseAction, ChooseTarget
from app.combat.battle_interaction import (
    back_navigation_transition,
    input_rejection_reason,
)
from app.presentation.battle_models import InputRejectionReason, InteractionPhase


def test_back_navigation_returns_the_existing_phase_and_cleanup_policy():
    cases = (
        (
            InteractionPhase.TARGETS,
            InteractionPhase.REGULAR_MOVES,
            (InteractionPhase.REGULAR_MOVES, False, False, True, False),
        ),
        (
            InteractionPhase.HEALING_TARGETS,
            None,
            (InteractionPhase.ACTIONS, False, False, False, True),
        ),
        (
            InteractionPhase.INVENTORY_ITEM,
            None,
            (InteractionPhase.INVENTORY, True, False, False, False),
        ),
        (
            InteractionPhase.INVENTORY_INSPECT,
            None,
            (InteractionPhase.INVENTORY_ITEM, False, True, False, False),
        ),
        (
            InteractionPhase.INVENTORY_COMBINATION,
            None,
            (InteractionPhase.INVENTORY_ITEM, False, True, False, False),
        ),
        (
            InteractionPhase.INVENTORY_CONFIRMATION,
            None,
            (InteractionPhase.INVENTORY_COMBINATION, False, True, False, False),
        ),
        (
            InteractionPhase.SUPER_MOVES,
            None,
            (InteractionPhase.ACTIONS, True, False, True, False),
        ),
    )

    for phase, originating_phase, expected in cases:
        assert back_navigation_transition(phase, originating_phase) == expected


def test_input_eligibility_keeps_target_validation_with_battle_owner():
    view = SimpleNamespace(interaction_phase=InteractionPhase.TARGETS)
    calls = []

    def target_check(target_id):
        calls.append(target_id)
        return InputRejectionReason.TARGET_UNAVAILABLE

    result = input_rejection_reason(
        view,
        ChooseTarget("enemy_2"),
        target_rejection_reason=target_check,
    )

    assert result is InputRejectionReason.TARGET_UNAVAILABLE
    assert calls == ["enemy_2"]


def test_input_eligibility_preserves_enabled_action_semantics():
    view = SimpleNamespace(
        interaction_phase=InteractionPhase.ACTIONS,
        action_options=(
            SimpleNamespace(intent=ActionIntent.DEFEND, enabled=True),
        ),
    )

    assert input_rejection_reason(
        view,
        ChooseAction(ActionIntent.DEFEND),
        target_rejection_reason=lambda _target_id: None,
    ) is None
