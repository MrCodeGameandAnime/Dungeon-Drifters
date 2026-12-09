"""Equipment selection, confirmation, and specialist-service workflow."""

from dataclasses import dataclass

from app.commands.overworld import ChooseEquipmentAction, ChooseEquipmentConfirmation
from app.content.armor_spec import get_armor_modifier
from app.content.equipment_spec import get_equipment_template
from app.content.hub_economy import get_supply_item
from app.content.weapon_progression_spec import get_material_spec
from app.game.alchemist import AlchemistService, AlchemistStatus
from app.game.armor_progression import ArmorProgressionService, ArmorProgressionStatus
from app.game.equipment import (
    EquipmentActionStatus,
    EquipmentService,
    can_manage_equipment_target,
)
from app.presentation.overworld_models import (
    EquipmentConfirmationView,
    OverworldScreen,
)


@dataclass(frozen=True)
class EquipmentWorkflowResult:
    game_state: object
    screen: OverworldScreen
    notice: str | None
    adventure_text: str | None


class EquipmentWorkflow:
    """Own equipment-specific transient selections and transaction requests."""

    def __init__(self):
        self.selected_target_id = None
        self.selected_instance_id = None
        self.preview = None
        self.pending_input = None
        self.return_screen = OverworldScreen.EQUIPMENT

    def select_target(self, drifter_id):
        self.selected_target_id = drifter_id

    def select_instance(self, game_state, screen, session_input):
        if screen not in {
            OverworldScreen.EQUIPMENT,
            OverworldScreen.BLACKSMITH,
            OverworldScreen.ENCHANTER,
        }:
            return "That equipment is not available."
        try:
            game_state.party_state.equipment_instance(session_input.instance_id)
        except ValueError:
            return "That equipment is not available."
        self.selected_instance_id = session_input.instance_id
        return None

    @staticmethod
    def _result(game_state, screen, notice, adventure_text):
        return EquipmentWorkflowResult(game_state, screen, notice, adventure_text)

    @staticmethod
    def _weapon_material(item_id):
        try:
            get_material_spec(item_id)
        except ValueError:
            return False
        return True

    def perform_action(
        self, game_state, view, session_input, *, save_port, adventure_text=None
    ):
        screen = view.screen
        allowed_operations = {
            OverworldScreen.EQUIPMENT: {"equip"},
            OverworldScreen.BLACKSMITH: {"upgrade", "advance_rarity", "sell", "dismantle"},
            OverworldScreen.ENCHANTER: {"extract", "affix", "apply_learned_affix"},
        }.get(screen, set())
        if (
            not allowed_operations
            or session_input.operation.value not in allowed_operations
        ):
            return self._result(game_state, screen, "That equipment service is not available here.", adventure_text)
        if not can_manage_equipment_target(
            game_state, session_input.target_drifter_id
        ):
            return self._result(game_state, screen, "That Drifter is not available for equipment management.", adventure_text)
        try:
            game_state.party_state.equipment_instance(
                session_input.equipment_instance_id
            )
        except ValueError:
            return self._result(game_state, screen, "That equipment is not available.", adventure_text)
        self.selected_target_id = session_input.target_drifter_id
        self.selected_instance_id = session_input.equipment_instance_id

        operation = session_input.operation.value
        if operation == "equip":
            result = EquipmentService(save_port=save_port).equip(
                game_state,
                target_drifter_id=session_input.target_drifter_id,
                instance_id=session_input.equipment_instance_id,
            )
            return self._result(
                result.game_state if result.status is EquipmentActionStatus.EQUIPPED else game_state,
                screen,
                "Equipment assigned to the selected Drifter."
                if result.status is EquipmentActionStatus.EQUIPPED
                else "That equipment could not be assigned: "
                + result.status.value.replace("_", " ")
                + ".",
                adventure_text,
            )

        if operation in {"upgrade", "advance_rarity"}:
            service = ArmorProgressionService(save_port=save_port)
            if operation == "upgrade":
                result = service.upgrade_stat(game_state, instance_id=session_input.equipment_instance_id)
                success = ArmorProgressionStatus.UPGRADED
                completed = "Armor stats upgraded."
            else:
                result = service.advance_rarity(game_state, instance_id=session_input.equipment_instance_id)
                success = ArmorProgressionStatus.RARITY_ADVANCED
                completed = "Armor rarity advanced."
            return self._result(
                result.game_state if result.status is success else game_state,
                screen,
                completed
                if result.status is success
                else "That armor action could not be completed: "
                + result.status.value.replace("_", " ")
                + ".",
                adventure_text,
            )

        if operation == "sell":
            preview = AlchemistService.preview_sale(game_state, instance_id=session_input.equipment_instance_id)
        elif operation == "dismantle":
            preview = AlchemistService.preview_dismantle(game_state, instance_id=session_input.equipment_instance_id)
        elif operation == "extract":
            preview = AlchemistService.preview_extraction(game_state, instance_id=session_input.equipment_instance_id)
        elif operation == "affix":
            preview = AlchemistService.preview_affix(
                game_state,
                instance_id=session_input.equipment_instance_id,
                modifier_instance_id=session_input.modifier_instance_id,
            )
        elif operation == "apply_learned_affix":
            if session_input.expected_transaction_sequence != game_state.party_state.hub_economy_state.transaction_sequence:
                return self._result(game_state, screen, "That Enchanter view is out of date. Reopen it and try again.", adventure_text)
            preview = AlchemistService.preview_learned_affix(
                game_state,
                instance_id=session_input.equipment_instance_id,
                modifier_id=session_input.affix_id,
            )
        else:
            return self._result(game_state, screen, "That equipment action is not available.", adventure_text)
        if not preview.can_apply:
            return self._result(
                game_state,
                screen,
                "That equipment service is unavailable: " + preview.status.value.replace("_", " ") + ".",
                adventure_text,
            )
        if operation == "apply_learned_affix" and not preview.displaced_modifiers:
            result = AlchemistService(save_port=save_port).apply_learned_affix(
                game_state,
                instance_id=session_input.equipment_instance_id,
                modifier_id=session_input.affix_id,
                confirmation=preview,
            )
            if result.status is AlchemistStatus.LEARNED_AFFIX_APPLIED:
                return self._result(
                    result.game_state,
                    screen,
                    f"Applied learned affix {get_armor_modifier(session_input.affix_id).name}.",
                    adventure_text,
                )
            return self._result(
                game_state,
                screen,
                "The learned affix could not be applied: " + result.status.value.replace("_", " ") + ".",
                adventure_text,
            )

        self.preview = preview
        self.pending_input = session_input
        self.return_screen = screen
        return self._result(game_state, OverworldScreen.EQUIPMENT_CONFIRMATION, None, adventure_text)

    def confirm_action(
        self, game_state, view, session_input, *, save_port, adventure_text=None
    ):
        if (
            view.screen is not OverworldScreen.EQUIPMENT_CONFIRMATION
            or self.preview is None
            or self.pending_input is None
        ):
            return self._result(game_state, view.screen, "That confirmation is not available.", adventure_text)
        if not session_input.confirmed:
            self.preview = None
            self.pending_input = None
            return self._result(game_state, self.return_screen, "Cancelled. Nothing changed.", adventure_text)

        pending = self.pending_input
        preview = self.preview
        if not can_manage_equipment_target(
            game_state, pending.target_drifter_id
        ):
            self.preview = None
            self.pending_input = None
            return self._result(
                game_state,
                self.return_screen,
                "That Drifter is no longer available for equipment management.",
                adventure_text,
            )
        instance_id = pending.equipment_instance_id
        try:
            definition_id = game_state.party_state.equipment_instance(instance_id).definition_id
            item_name = get_equipment_template(definition_id).name
        except ValueError:
            item_name = "Equipment"
        alchemist = AlchemistService(save_port=save_port)
        if pending.operation.value == "sell":
            result = alchemist.sell(game_state, instance_id=instance_id, confirmation=preview)
            success = AlchemistStatus.SOLD
            notice = (
                f"Sold {item_name}; gained {preview.gold_award} gold. "
                "The exact item is available for buyback during this Hub visit."
            )
        elif pending.operation.value == "dismantle":
            result = alchemist.dismantle(game_state, instance_id=instance_id, confirmation=preview)
            success = AlchemistStatus.DISMANTLED
            notice = f"Dismantled {item_name}; gained authored salvage. Installed modifiers were destroyed."
        elif pending.operation.value == "extract":
            result = alchemist.extract(game_state, instance_id=instance_id, confirmation=preview)
            success = AlchemistStatus.EXTRACTED
            notice = f"Extracted modifiers from {item_name}; the donor armor was destroyed."
        elif pending.operation.value == "affix":
            result = alchemist.affix(
                game_state,
                instance_id=instance_id,
                modifier_instance_id=pending.modifier_instance_id,
                confirmation=preview,
            )
            success = AlchemistStatus.REPLACED if preview.displaced_modifiers else AlchemistStatus.AFFIXED
            notice = f"Installed {get_armor_modifier(preview.incoming_modifier).name}."
            if preview.displaced_modifiers:
                displaced = ", ".join(get_armor_modifier(value).name for value in preview.displaced_modifiers)
                notice += f" {displaced} was permanently destroyed."
        elif pending.operation.value == "apply_learned_affix":
            result = alchemist.apply_learned_affix(
                game_state,
                instance_id=instance_id,
                modifier_id=pending.affix_id,
                confirmation=preview,
            )
            success = AlchemistStatus.REPLACED if preview.displaced_modifiers else AlchemistStatus.LEARNED_AFFIX_APPLIED
            notice = f"Applied learned affix {get_armor_modifier(pending.affix_id).name}."
            if preview.displaced_modifiers:
                displaced = ", ".join(get_armor_modifier(value).name for value in preview.displaced_modifiers)
                notice += f" {displaced} was permanently destroyed."
        else:
            return self._result(game_state, view.screen, "That confirmation is not available.", adventure_text)

        self.preview = None
        self.pending_input = None
        if result.status is success:
            if pending.operation.value in {"sell", "dismantle", "extract"}:
                self.selected_instance_id = None
            return self._result(result.game_state, self.return_screen, notice, adventure_text)
        return self._result(
            game_state,
            self.return_screen,
            "Nothing changed. The action could not be completed: "
            + result.status.value.replace("_", " ")
            + ".",
            adventure_text,
        )

    def cancel_confirmation(self):
        self.preview = None
        self.pending_input = None
        return self.return_screen

    def confirmation_view(self, screen):
        if screen is not OverworldScreen.EQUIPMENT_CONFIRMATION or self.preview is None:
            return None
        preview = self.preview
        details = []
        if preview.gold_cost:
            details.append(f"Cost: {preview.gold_cost} gold")
        if preview.gold_award:
            details.append(f"Gain: {preview.gold_award} gold")
        if preview.material_costs:
            details.append(
                "Materials consumed: "
                + ", ".join(
                    f"{quantity} {get_material_spec(item_id).display_name}"
                    if self._weapon_material(item_id)
                    else f"{quantity} {get_supply_item(item_id).display_name}"
                    if get_supply_item(item_id) is not None
                    else f"{quantity} {item_id.replace('_', ' ')}"
                    for item_id, quantity in preview.material_costs
                )
            )
        if preview.material_yields:
            details.append(
                "Salvage gained: "
                + ", ".join(
                    f"{quantity} {get_material_spec(item_id).display_name}"
                    for item_id, quantity in preview.material_yields
                )
            )
        if preview.incoming_modifier is not None:
            details.append("Incoming modifier consumed: " + get_armor_modifier(preview.incoming_modifier).name)
        if preview.destroyed_modifiers and preview.action != "sell":
            names = ", ".join(get_armor_modifier(value).name for value in preview.destroyed_modifiers)
            details.append(f"Modifiers permanently destroyed: {names}")
        if preview.extracted_modifiers:
            names = ", ".join(get_armor_modifier(value).name for value in preview.extracted_modifiers)
            details.append(f"Modifiers recovered: {names}")
        if preview.destroys_equipment:
            details.append("Donor armor will be destroyed.")
        if preview.action == "sell":
            details.append(
                "Only authored gold is awarded. The exact armor and its modifiers "
                "remain available for buyback during this Hub visit; anything not "
                "recovered is discarded when the visit ends."
            )
        elif preview.action == "dismantle":
            details.append("Only authored salvage is awarded; attached modifiers are not returned.")
        elif preview.action == "extract":
            details.append("Installed modifiers are preserved; the donor armor is sacrificed.")
        elif preview.action in {"affix", "learned_affix"}:
            details.append("The incoming modifier and listed costs will be consumed.")
            if preview.displaced_modifiers:
                details.append("Replacing the installed modifier permanently destroys it.")
        action = preview.action.replace("_", " ").title()
        return EquipmentConfirmationView(
            title=f"Confirm {action}",
            details=tuple(details) or ("Proceed with this equipment action?",),
        )
