"""Hub commerce and specialist-service interaction workflows."""

from dataclasses import dataclass

from app.content.hub_economy import get_supply_item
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
        economy = view.hub_economy
        if isinstance(session_input, ChooseHubBuyback):
            if screen not in {
                OverworldScreen.MERCHANT,
                OverworldScreen.BLACKSMITH,
                OverworldScreen.ALCHEMIST,
            } or economy is None:
                notice = "Buyback is only available from the originating vendor."
                return self._result(game_state, screen, notice, adventure_text)
            offer = first_or_none(
                value for value in economy.buybacks
                if value.sale_id == session_input.sale_id
            )
            if offer is None or session_input.quantity > offer.remaining_quantity:
                return self._result(
                    game_state, screen, "That buyback is no longer available.", adventure_text
                )
            vendor_id = {
                OverworldScreen.MERCHANT: "merchant",
                OverworldScreen.BLACKSMITH: "blacksmith",
                OverworldScreen.ALCHEMIST: "alchemist",
            }[screen]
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
                f"Recovered {session_input.quantity} {offer.display_name}.",
                adventure_text,
            )

        if isinstance(session_input, ChooseAlchemyRecipe):
            if screen is not OverworldScreen.ALCHEMIST or economy is None:
                return self._result(
                    game_state, screen,
                    "Alchemy recipes are only available from the Alchemist.",
                    adventure_text,
                )
            recipe = first_or_none(
                value for value in economy.recipes
                if value.recipe_id == session_input.recipe_id
            )
            if recipe is None:
                return self._result(
                    game_state, screen, "That Alchemy recipe is not available.", adventure_text
                )
            result = AlchemyService(save_port=save_port).craft(
                game_state,
                recipe_id=recipe.recipe_id,
                expected_transaction_sequence=session_input.expected_transaction_sequence,
            )
            if result.status is AlchemyStatus.CONFIRMATION_REQUIRED:
                self.alchemy_preview = result.preview
                self.alchemy_return_screen = screen
                costs = " + ".join(
                    f"{quantity} {get_supply_item(item_id).display_name}"
                    for item_id, quantity in result.preview.ingredient_costs
                )
                text = (
                    f"Confirm crafting {recipe.display_name}? This consumes {costs}. "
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
            return self._result(
                game_state,
                screen,
                {
                    AlchemyStatus.STALE_TRANSACTION: "That Alchemist view is out of date. Reopen it and try again.",
                    AlchemyStatus.INSUFFICIENT_INGREDIENTS: "The recipe ingredients are no longer available.",
                    AlchemyStatus.SAVE_FAILED: "The craft could not be saved; nothing changed.",
                    AlchemyStatus.NOT_AVAILABLE: "Alchemy is only available at the Hub.",
                }.get(result.status, "The Alchemy recipe could not be completed."),
                adventure_text,
            )

        operation = session_input.operation.value
        commerce_screen = screen in {
            OverworldScreen.MERCHANT,
            OverworldScreen.BLACKSMITH,
            OverworldScreen.ALCHEMIST,
        }
        expected_screen = (
            commerce_screen
            if operation in {"buy", "sell"}
            else screen is OverworldScreen.HUB_INVENTORY
        )
        if not expected_screen or economy is None:
            notice = (
                "That vendor transaction is not available here."
                if operation in {"buy", "sell"}
                else "Supply packing belongs to Hub Inventory."
            )
            return self._result(game_state, screen, notice, adventure_text)
        item = first_or_none(
            value for value in economy.items
            if value.item_id == session_input.item_id
        )
        if item is None:
            return self._result(game_state, screen, "That Hub item is not available.", adventure_text)
        if operation in {"buy", "sell"}:
            vendor_id = (
                "alchemist" if screen is OverworldScreen.ALCHEMIST else
                "blacksmith" if screen is OverworldScreen.BLACKSMITH else "merchant"
            )
            service = HubVendorService(save_port=save_port)
            result = (
                service.purchase(
                    game_state,
                    vendor_id=vendor_id,
                    item_id=item.item_id,
                    quantity=session_input.quantity,
                    expected_transaction_sequence=session_input.expected_transaction_sequence,
                )
                if operation == "buy"
                else service.sell(
                    game_state,
                    vendor_id=vendor_id,
                    item_id=item.item_id,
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
                f"Bought {session_input.quantity} {item.display_name}."
                if operation == "buy"
                else f"Sold {session_input.quantity} {item.display_name} for {result.gold_delta} gold."
            )
            return self._result(result.game_state, screen, notice, adventure_text)

        service = HubEconomyService(game_state)
        if not getattr(item, {"buy": "can_buy", "sell": "can_sell", "load": "can_load", "unload": "can_unload"}[operation]):
            return self._result(
                game_state,
                screen,
                {
                    "buy": "That item is unavailable or you do not have enough gold.",
                    "sell": "That item is not sellable or is not in Hub storage.",
                    "load": "That item is not in storage or the carried pack is full.",
                    "unload": "That item is not in the carried pack.",
                }[operation],
                adventure_text,
            )
        result = getattr(service, operation)(
            item_id=item.item_id,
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
                "buy": f"Bought {session_input.quantity} {item.display_name} into Hub storage.",
                "sell": f"Sold {session_input.quantity} {item.display_name} for {result.gold_delta} gold.",
                "load": f"Loaded {session_input.quantity} {item.display_name} into the carried pack.",
                "unload": f"Returned {session_input.quantity} {item.display_name} to Hub storage.",
            }[operation]
        return self._result(game_state, screen, notice, adventure_text)

    def perform_blacksmith_action(
        self, game_state, view, session_input, *, save_port, adventure_text=None
    ):
        merchant = view.merchant
        screen = view.screen
        if screen is not OverworldScreen.BLACKSMITH or merchant is None:
            return self._result(game_state, screen, "That Blacksmith action is not available.", adventure_text)
        target_id = session_input.target_drifter_id
        if target_id != merchant.selected_target_id or not any(
            target.drifter_id == target_id for target in merchant.targets
        ):
            return self._result(game_state, screen, "Choose that Drifter before using the Blacksmith.", adventure_text)
        service = HubVendorService(save_port=save_port)
        if isinstance(session_input, ChooseBlacksmithInstallComponent):
            component = first_or_none(
                item for item in (view.hub_economy.items if view.hub_economy else ())
                if item.item_id == session_input.component_id
            )
            if component is None or not component.can_install_component:
                return self._result(game_state, screen, "That component cannot be installed on the selected Drifter.", adventure_text)
            result = service.install_component(
                game_state,
                target_drifter_id=target_id,
                component_id=component.item_id,
                expected_transaction_sequence=session_input.expected_transaction_sequence,
            )
            if result.success:
                return self._result(result.game_state, screen, f"Installed {component.display_name}; the displaced part returned to inventory.", adventure_text)
            return self._result(game_state, screen, self._vendor_weapon_failure(result), adventure_text)
        if isinstance(session_input, ChooseMerchantTierV):
            if merchant.tier_v.completed or not merchant.tier_v.can_attempt:
                return self._result(game_state, screen, "The Tier V attempt is not available: " + f"{merchant.tier_v.blocked_reason or 'already complete'}.", adventure_text)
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
            recipe = first_or_none(candidate for candidate in merchant.component_recipes if candidate.component_id == session_input.component_id)
            if recipe is None or not recipe.can_craft:
                return self._result(game_state, screen, "That component recipe is not available.", adventure_text)
            result = service.craft_component(
                game_state,
                target_drifter_id=target_id,
                component_id=recipe.component_id,
                expected_transaction_sequence=session_input.expected_transaction_sequence,
            )
            if not result.success:
                return self._result(game_state, screen, self._vendor_weapon_failure(result), adventure_text)
            notice = (
                f"Crafted and installed {recipe.display_name} in {recipe.slot_label}. "
                f"Crafting Level {result.detail.crafting_level}."
            )
            if recipe.effect_summary:
                notice += " Effects: " + "; ".join(recipe.effect_summary) + "."
            return self._result(result.game_state, screen, notice, adventure_text)
        if isinstance(session_input, ChooseMerchantImprove):
            slot = first_or_none(candidate for candidate in merchant.slots if candidate.slot_id == session_input.slot_id)
            if slot is None or not slot.can_improve:
                return self._result(game_state, screen, "That weapon improvement is not available.", adventure_text)
            result = service.improve_slot(
                game_state,
                target_drifter_id=target_id,
                slot_id=slot.slot_id,
                expected_transaction_sequence=session_input.expected_transaction_sequence,
            )
            if result.success:
                return self._result(result.game_state, screen, f"{slot.label} improved to {result.detail.slot_progress}/100. Crafting Level {result.detail.crafting_level}.", adventure_text)
            return self._result(game_state, screen, self._vendor_weapon_failure(result), adventure_text)
        dismantle = first_or_none(candidate for candidate in merchant.dismantle_items if candidate.item_id == session_input.item_id)
        if dismantle is None or session_input.quantity > dismantle.quantity:
            return self._result(game_state, screen, "That dismantling action is not available.", adventure_text)
        result = service.dismantle_materials(
            game_state,
            target_drifter_id=target_id,
            item_id=dismantle.item_id,
            quantity=session_input.quantity,
            expected_transaction_sequence=session_input.expected_transaction_sequence,
        )
        if not result.success:
            return self._result(game_state, screen, self._vendor_weapon_failure(result), adventure_text)
        outputs = ", ".join(f"{quantity} {item_id.replace('_', ' ')}" for item_id, quantity in sorted(result.detail.materials.items()))
        return self._result(result.game_state, screen, f"Dismantled {dismantle.display_name}: {outputs}.", adventure_text)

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
