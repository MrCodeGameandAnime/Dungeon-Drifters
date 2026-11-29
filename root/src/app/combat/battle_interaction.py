"""Pure command-eligibility and navigation policy for battle interaction."""

from app.commands.battle import (
    ActionIntent,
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
from app.presentation.battle_models import InputRejectionReason, InteractionPhase


def back_navigation_transition(interaction_phase, originating_move_phase):
    if interaction_phase == InteractionPhase.TARGETS:
        return originating_move_phase, False, False, True, False
    if interaction_phase == InteractionPhase.HEALING_TARGETS:
        return InteractionPhase.ACTIONS, False, False, False, True
    if interaction_phase == InteractionPhase.INVENTORY_ITEM:
        return InteractionPhase.INVENTORY, True, False, False, False
    if interaction_phase in {
        InteractionPhase.INVENTORY_INSPECT,
        InteractionPhase.INVENTORY_COMBINATION,
    }:
        return InteractionPhase.INVENTORY_ITEM, False, True, False, False
    if interaction_phase == InteractionPhase.INVENTORY_CONFIRMATION:
        return InteractionPhase.INVENTORY_COMBINATION, False, True, False, False
    return InteractionPhase.ACTIONS, True, False, True, False


def input_rejection_reason(view, battle_input, *, target_rejection_reason):
    if isinstance(battle_input, ChooseAction):
        if battle_input.intent == ActionIntent.SUPER:
            if view.super_meter.activation_offered:
                return None
            return InputRejectionReason.SUPER_UNAVAILABLE
        if view.interaction_phase != InteractionPhase.ACTIONS:
            return InputRejectionReason.ACTION_UNAVAILABLE
        if any(
            option.intent == battle_input.intent and option.enabled
            for option in view.action_options
        ):
            return None
        return InputRejectionReason.ACTION_UNAVAILABLE

    if isinstance(battle_input, ChooseMove):
        if view.interaction_phase == InteractionPhase.ACTIONS:
            return InputRejectionReason.MOVE_UNAVAILABLE
        if any(
            option.selection_key == battle_input.move_key and option.enabled
            for option in view.move_options
        ):
            return None
        return InputRejectionReason.MOVE_UNAVAILABLE

    if isinstance(battle_input, ChooseTarget):
        return target_rejection_reason(battle_input.target_id)

    if isinstance(battle_input, ChooseHealingTarget):
        if view.interaction_phase != InteractionPhase.HEALING_TARGETS:
            return InputRejectionReason.TARGET_UNAVAILABLE
        return (
            None
            if battle_input.item_id == view.healing_item_id
            and any(
                option.target_id == battle_input.target_id
                for option in view.healing_target_options
            )
            else InputRejectionReason.TARGET_UNAVAILABLE
        )

    if isinstance(battle_input, ChooseInventoryItem):
        if view.interaction_phase != InteractionPhase.INVENTORY:
            return InputRejectionReason.INVENTORY_ITEM_UNAVAILABLE
        if any(
            option.item_id == battle_input.item_id and option.enabled
            for option in view.inventory_items
        ):
            return None
        return InputRejectionReason.INVENTORY_ITEM_UNAVAILABLE

    if isinstance(battle_input, ChooseInventoryCommand):
        if view.interaction_phase != InteractionPhase.INVENTORY_ITEM:
            return InputRejectionReason.INVENTORY_COMMAND_UNAVAILABLE
        if any(
            option.command == battle_input.command and option.enabled
            for option in view.inventory_commands
        ):
            return None
        return InputRejectionReason.INVENTORY_COMMAND_UNAVAILABLE

    if isinstance(battle_input, ChooseInventoryCompanion):
        if view.interaction_phase != InteractionPhase.INVENTORY_COMBINATION:
            return InputRejectionReason.INVENTORY_COMPANION_UNAVAILABLE
        if any(
            option.item_id == battle_input.item_id and option.enabled
            for option in view.inventory_companions
        ):
            return None
        return InputRejectionReason.INVENTORY_COMPANION_UNAVAILABLE

    if isinstance(battle_input, ConfirmInventoryUse):
        if (
            view.interaction_phase == InteractionPhase.INVENTORY_CONFIRMATION
            and view.inventory_confirmation is not None
        ):
            return None
        return InputRejectionReason.INVENTORY_CONFIRMATION_UNAVAILABLE

    if isinstance(battle_input, GoBack):
        if view.interaction_phase != InteractionPhase.ACTIONS:
            return None
        return InputRejectionReason.BACK_UNAVAILABLE

    return InputRejectionReason.ACTION_UNAVAILABLE
