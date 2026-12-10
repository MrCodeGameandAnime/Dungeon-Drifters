"""Hub commerce and specialist-service interaction workflows."""

from dataclasses import dataclass

from app.content.catalog import WEAPON_SPECS, get_weapon_spec
from app.content.equipment_spec import get_equipment_template
from app.content.hub_economy import get_alchemy_recipe, get_supply_item
from app.content.vendor_catalog import VENDOR_MERCHANDISE
from app.content.weapon_progression_spec import (
    get_material_spec,
    get_weapon_component_spec,
)
from app.commands.overworld import (
    ChooseAlchemyRecipe,
    ChooseBlacksmithInstallComponent,
    ChooseHubBuyback,
    ChooseMerchantCraftComponent,
    ChooseMerchantImprove,
    ChooseMerchantTierV,
)
from app.game.alchemy import AlchemyService, AlchemyStatus
from app.game.alchemist import AlchemistService, AlchemistStatus
from app.game.armor_progression import (
    ArmorProgressionService,
    ArmorProgressionStatus,
)
from app.game.equipment import EquipmentActionStatus, EquipmentService
from app.game.hub_economy import HubEconomyService
from app.game.hub_vendor import HubVendorService
from app.iteration import first_or_none
from app.presentation.overworld_models import OverworldScreen


@dataclass(frozen=True)
class HubWorkflowResult:
    game_state: object
    screen: OverworldScreen
    notice: str | None
    adventure_text: str | None


class HubWorkflow:
    """Resolve Hub actions without depending on session orchestration."""

    def __init__(self):
        self.alchemy_preview = None
        self.alchemy_return_screen = OverworldScreen.ALCHEMIST

    @staticmethod
    def _result(game_state, screen, notice, adventure_text):
        return HubWorkflowResult(game_state, screen, notice, adventure_text)

    @staticmethod
    def alchemy_craft_notice(preview):
        item_id, quantity = preview.outputs[0]
        item = get_supply_item(item_id)
        name = item.display_name if item is not None else item_id.replace("_", " ").title()
        if quantity != 1:
            name += "s"
        notice = f"Crafted {quantity} {name}."
        if preview.experience_award:
            notice = (
                f"Crafted {quantity} {name}; gained "
                f"{preview.experience_award} Alchemy XP."
            )
        return notice

    def confirm_alchemy_craft(
        self, game_state, *, screen, notice, adventure_text, save_port
    ):
        if (
            screen is not OverworldScreen.ALCHEMY_CONFIRMATION
            or self.alchemy_preview is None
        ):
            return self._result(
                game_state,
                screen,
                "That Alchemy confirmation is not available.",
                adventure_text,
            )
        preview = self.alchemy_preview
        result = AlchemyService(save_port=save_port).craft_return_talisman(
            game_state,
            expected_transaction_sequence=preview.transaction_sequence,
            confirmation=preview,
        )
        self.alchemy_preview = None
        next_screen = self.alchemy_return_screen
        if result.status is AlchemyStatus.CRAFTED:
            return self._result(
                result.game_state,
                next_screen,
                self.alchemy_craft_notice(result.preview),
                None,
            )
        return self._result(
            game_state,
            next_screen,
            {
                AlchemyStatus.STALE_TRANSACTION: "That Alchemist view is out of date. Reopen it and try again.",
                AlchemyStatus.INSUFFICIENT_INGREDIENTS: "The rare recipe ingredients are no longer available.",
                AlchemyStatus.SAVE_FAILED: "The craft could not be saved; nothing changed.",
            }.get(result.status, "The Return Talisman craft was rejected."),
            None,
        )

    def cancel_alchemy_craft(self, *, screen):
        self.alchemy_preview = None
        return self.alchemy_return_screen if screen is OverworldScreen.ALCHEMY_CONFIRMATION else screen

    def perform_economy_action(
        self,
        game_state,
        view,
        session_input,
        *,
        save_port,
        adventure_text=None,
    ):
        screen = view.screen
        vendor_ids = {
            OverworldScreen.MERCHANT: "merchant",
            OverworldScreen.BLACKSMITH: "blacksmith",
            OverworldScreen.ALCHEMIST: "alchemist",
        }
        if isinstance(session_input, ChooseHubBuyback):
            vendor_id = vendor_ids.get(screen)
            if vendor_id is None:
                notice = "Buyback is only available from the originating vendor."
                return self._result(game_state, screen, notice, adventure_text)
            result = HubVendorService(save_port=save_port).buyback(
                game_state,
                vendor_id=vendor_id,
                sale_id=session_input.sale_id,
                quantity=session_input.quantity,
                expected_transaction_sequence=session_input.expected_transaction_sequence,
            )
            if not result.success:
                notice = {
                    "stale_transaction": "That vendor view is out of date. Reopen it and try again.",
                    "insufficient_gold": "You do not have enough gold for that buyback.",
                    "not_buyback_eligible": "That buyback is no longer available.",
                    "save_failed": "The buyback could not be saved; nothing changed.",
                }.get(result.status.value, "That buyback was rejected.")
                return self._result(game_state, screen, notice, adventure_text)
            return self._result(
                result.game_state,
                screen,
                f"Recovered {session_input.quantity} {self._item_display_name(result.item_id)}.",
                adventure_text,
            )

        if isinstance(session_input, ChooseAlchemyRecipe):
            if screen is not OverworldScreen.ALCHEMIST:
                return self._result(
                    game_state, screen,
                    "Alchemy recipes are only available from the Alchemist.",
                    adventure_text,
                )
            result = AlchemyService(save_port=save_port).craft(
                game_state,
                recipe_id=session_input.recipe_id,
                expected_transaction_sequence=session_input.expected_transaction_sequence,
            )
            if result.status is AlchemyStatus.CONFIRMATION_REQUIRED:
                self.alchemy_preview = result.preview
                self.alchemy_return_screen = screen
                recipe = get_alchemy_recipe(result.preview.recipe_id)
                recipe_name = (
                    recipe.display_name
                    if recipe is not None
                    else result.preview.recipe_id.replace("_", " ").title()
                )
                costs = " + ".join(
                    f"{quantity} {self._item_display_name(item_id)}"
                    for item_id, quantity in result.preview.ingredient_costs
                )
                text = (
                    f"Confirm crafting {recipe_name}? This consumes {costs}. "
                    "This rare recipe grants no Alchemy XP."
                )
                return self._result(
                    game_state,
                    OverworldScreen.ALCHEMY_CONFIRMATION,
                    None,
                    text,
                )
            if result.status is AlchemyStatus.CRAFTED:
                return self._result(
                    result.game_state,
                    screen,
                    self.alchemy_craft_notice(result.preview),
                    adventure_text,
                )
            if (
                result.preview is not None
                and result.preview.status is AlchemyStatus.UNKNOWN_RECIPE
            ):
                notice = "That Alchemy recipe is not available."
            else:
                notice = {
                    AlchemyStatus.STALE_TRANSACTION: "That Alchemist view is out of date. Reopen it and try again.",
                    AlchemyStatus.INSUFFICIENT_INGREDIENTS: "The recipe ingredients are no longer available.",
                    AlchemyStatus.SAVE_FAILED: "The craft could not be saved; nothing changed.",
                    AlchemyStatus.NOT_AVAILABLE: "Alchemy is only available at the Hub.",
                }.get(result.status, "The Alchemy recipe could not be completed.")
            return self._result(
                game_state,
                screen,
                notice,
                adventure_text,
            )

        operation = session_input.operation.value
        vendor_id = vendor_ids.get(screen)
        if operation in {"buy", "sell"} and vendor_id is None:
            notice = (
                "That vendor transaction is not available here."
            )
            return self._result(game_state, screen, notice, adventure_text)
        if operation in {"load", "unload"} and screen is not OverworldScreen.HUB_INVENTORY:
            return self._result(game_state, screen, "Supply packing belongs to Hub Inventory.", adventure_text)
        item_name = self._item_display_name(session_input.item_id)
        if operation in {"buy", "sell"}:
            service = HubVendorService(save_port=save_port)
            result = (
                service.purchase(
                    game_state,
                    vendor_id=vendor_id,
                    item_id=session_input.item_id,
                    quantity=session_input.quantity,
                    expected_transaction_sequence=session_input.expected_transaction_sequence,
                )
                if operation == "buy"
                else service.sell(
                    game_state,
                    vendor_id=vendor_id,
                    item_id=session_input.item_id,
                    quantity=session_input.quantity,
                    expected_transaction_sequence=session_input.expected_transaction_sequence,
                )
            )
            if not result.success:
                notice = {
                    "stale_transaction": "That vendor view is out of date. Reopen it and try again.",
                    "out_of_stock": "That offer is out of stock.",
                    "insufficient_gold": "You do not have enough gold.",
                    "insufficient_items": "That quantity is no longer available.",
                    "not_sellable": "That item cannot be sold to this vendor.",
                    "unavailable_offer": "That offer is not available from this vendor.",
                    "save_failed": "The transaction could not be saved; nothing changed.",
                }.get(result.status.value, "That vendor transaction was rejected.")
                return self._result(game_state, screen, notice, adventure_text)
            notice = (
                f"Bought {session_input.quantity} {item_name}."
                if operation == "buy"
                else f"Sold {session_input.quantity} {item_name} for {result.gold_delta} gold."
            )
            return self._result(result.game_state, screen, notice, adventure_text)

        service = HubEconomyService(game_state)
        result = getattr(service, operation)(
            item_id=session_input.item_id,
            quantity=session_input.quantity,
        )
        if not result.success:
            notice = {
                "insufficient_gold": "You do not have enough gold.",
                "insufficient_items": "That quantity is no longer available.",
                "pack_full": "The carried pack is full.",
                "not_carryable": "That item cannot be carried as a supply.",
                "not_sellable": "That item cannot be sold.",
            }.get(result.reason, "That Hub supply action was rejected.")
        else:
            notice = {
                "buy": f"Bought {session_input.quantity} {item_name} into Hub storage.",
                "sell": f"Sold {session_input.quantity} {item_name} for {result.gold_delta} gold.",
                "load": f"Loaded {session_input.quantity} {item_name} into the carried pack.",
                "unload": f"Returned {session_input.quantity} {item_name} to Hub storage.",
            }[operation]
        return self._result(game_state, screen, notice, adventure_text)

    def perform_blacksmith_action(
        self, game_state, view, session_input, *, save_port, adventure_text=None
    ):
        screen = view.screen
        if screen is not OverworldScreen.BLACKSMITH:
            return self._result(game_state, screen, "That Blacksmith action is not available.", adventure_text)
        target_id = session_input.target_drifter_id
        service = HubVendorService(save_port=save_port)
        if isinstance(session_input, ChooseBlacksmithInstallComponent):
            result = service.install_component(
                game_state,
                target_drifter_id=target_id,
                component_id=session_input.component_id,
                expected_transaction_sequence=session_input.expected_transaction_sequence,
            )
            if result.success:
                return self._result(result.game_state, screen, f"Installed {self._item_display_name(session_input.component_id)}; the displaced part returned to inventory.", adventure_text)
            return self._result(game_state, screen, self._vendor_weapon_failure(result), adventure_text)
        if isinstance(session_input, ChooseMerchantTierV):
            result = service.attempt_tier_v(
                game_state,
                target_drifter_id=target_id,
                expected_transaction_sequence=session_input.expected_transaction_sequence,
            )
            detail = result.detail
            if detail is not None and detail.success:
                return self._result(result.game_state, screen, "Tier V succeeded. Grade-IV materials were consumed.", adventure_text)
            if detail is not None and detail.attempted:
                return self._result(result.game_state, screen, "Tier V attempt failed. Grade-IV materials were consumed; weapon progress was preserved.", adventure_text)
            return self._result(game_state, screen, self._vendor_weapon_failure(result), adventure_text)
        if isinstance(session_input, ChooseMerchantCraftComponent):
            result = service.craft_component(
                game_state,
                target_drifter_id=target_id,
                component_id=session_input.component_id,
                expected_transaction_sequence=session_input.expected_transaction_sequence,
            )
            if not result.success:
                if (
                    result.detail is not None
                    and result.detail.reason == "tier_locked"
                ):
                    return self._result(
                        game_state,
                        screen,
                        "That component recipe is not available.",
                        adventure_text,
                    )
                return self._result(game_state, screen, self._vendor_weapon_failure(result), adventure_text)
            component, slot_label = self._component_display(
                result.game_state, target_id, session_input.component_id
            )
            notice = f"Crafted and installed {component} in {slot_label}. Crafting Level {result.detail.crafting_level}."
            return self._result(result.game_state, screen, notice, adventure_text)
        if isinstance(session_input, ChooseMerchantImprove):
            result = service.improve_slot(
                game_state,
                target_drifter_id=target_id,
                slot_id=session_input.slot_id,
                expected_transaction_sequence=session_input.expected_transaction_sequence,
            )
            if result.success:
                slot_label = self._weapon_slot_label(
                    result.game_state, target_id, session_input.slot_id
                )
                return self._result(result.game_state, screen, f"{slot_label} improved to {result.detail.slot_progress}/100. Crafting Level {result.detail.crafting_level}.", adventure_text)
            return self._result(game_state, screen, self._vendor_weapon_failure(result), adventure_text)
        result = service.dismantle_materials(
            game_state,
            target_drifter_id=target_id,
            item_id=session_input.item_id,
            quantity=session_input.quantity,
            expected_transaction_sequence=session_input.expected_transaction_sequence,
        )
        if not result.success:
            return self._result(game_state, screen, self._vendor_weapon_failure(result), adventure_text)
        outputs = ", ".join(
            f"{quantity} {get_material_spec(item_id).display_name}"
            for item_id, quantity in sorted(result.detail.materials.items())
        )
        return self._result(result.game_state, screen, f"Dismantled {self._item_display_name(session_input.item_id)}: {outputs}.", adventure_text)

    @staticmethod
    def _item_display_name(item_id):
        if not isinstance(item_id, str):
            return "item"
        supply = get_supply_item(item_id)
        if supply is not None:
            return supply.display_name
        merchandise = first_or_none(
            item for item in VENDOR_MERCHANDISE if item.item_id == item_id
        )
        if merchandise is not None:
            if merchandise.category in {"armor", "accessory"}:
                try:
                    return get_equipment_template(item_id).name
                except ValueError:
                    pass
            for weapon in WEAPON_SPECS:
                try:
                    return get_weapon_component_spec(
                        weapon.progression, item_id
                    ).display_name
                except (TypeError, ValueError):
                    continue
        try:
            return get_equipment_template(item_id).name
        except (TypeError, ValueError):
            return item_id.replace("_", " ").title()

    @staticmethod
    def _component_display(game_state, target_drifter_id, component_id):
        try:
            target = game_state.member_for_drifter_id(target_drifter_id)
            weapon = get_weapon_spec(target.signature_weapon_state.weapon_id)
            component = get_weapon_component_spec(
                weapon.progression, component_id
            )
            slot = next(
                slot
                for slot in weapon.progression.slots
                if slot.slot_id == component.slot_id
            )
            return component.display_name, slot.label
        except (StopIteration, TypeError, ValueError):
            return (
                HubWorkflow._item_display_name(component_id),
                component_id.replace("_", " ").title(),
            )

    @staticmethod
    def _weapon_slot_label(game_state, target_drifter_id, slot_id):
        try:
            target = game_state.member_for_drifter_id(target_drifter_id)
            weapon = get_weapon_spec(target.signature_weapon_state.weapon_id)
            return next(
                slot.label
                for slot in weapon.progression.slots
                if slot.slot_id == slot_id
            )
        except (StopIteration, TypeError, ValueError):
            return slot_id.replace("_", " ").title()

    @staticmethod
    def _vendor_weapon_failure(result):
        if result.status.value == "stale_transaction":
            return "That Blacksmith view is out of date. Reopen it and try again."
        if result.status.value == "save_failed":
            return "The Blacksmith action could not be saved; nothing changed."
        detail = result.detail
        reason = None if detail is None else detail.reason
        return HubWorkflow.merchant_failure_message(reason)

    @staticmethod
    def merchant_failure_message(reason):
        return {
            "tier_locked": "All weapon slots and Crafting must reach the current tier gate first.",
            "insufficient_materials": "You do not have enough of the required material.",
            "maximum_progress": "That weapon slot is fully improved.",
            "already_installed": "That component is already installed.",
        }.get(reason, "That weapon improvement is not available.")
