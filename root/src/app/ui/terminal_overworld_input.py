"""Semantic translation of terminal choices into shared overworld commands."""

from app.commands.overworld import (
    OverworldAction,
    ChooseAdvancementEquip,
    ChooseAdvancementPurchase,
    ChooseActivePair,
    ChooseDestination,
    ChooseRegion,
    ChooseDiscoverySearcher,
    ChooseDiscoveryTarget,
    ChooseExpeditionPlan,
    ChooseExpeditionReport,
    ChooseFloorTwoBossHelper,
    ChooseAlchemyRecipe,
    ChooseCompanion,
    ChooseCharacterTarget,
    ChooseEquipmentAction,
    ChooseEquipmentConfirmation,
    ChooseEquipmentInstance,
    EquipmentOperation,
    ChooseMerchantCraftComponent,
    ChooseMerchantDismantle,
    ChooseMerchantImprove,
    ChooseMerchantTarget,
    ChooseMerchantTierV,
    ChooseBlacksmithInstallComponent,
    ChooseHubBuyback,
    ChooseHubSupplyAction,
    HubSupplyOperation,
    ChooseOverworldAction,
    ChooseOverworldItem,
    ChooseOverworldHealingTarget,
    ChoosePermanentStatIncrease,
    ChooseWeaponTarget,
)
from app.presentation.overworld_models import (
    OverworldAvailabilityReason,
    OverworldScreen,
)
from app.ui.terminal_overworld_messages import merchant_blocked_message


class TerminalOverworldInputTranslator:
    _ACTION_KEYS = {
        OverworldAction.CHARACTER: "C",
        OverworldAction.ITEMS: "I",
        OverworldAction.MAP: "M",
        OverworldAction.OPTIONS: "O",
        OverworldAction.SKILLS: "S",
        OverworldAction.RESPEC: "R",
        OverworldAction.WEAPON: "W",
        OverworldAction.EQUIPMENT: "E",
        OverworldAction.VENDORS: "V",
        OverworldAction.HUB_INVENTORY: "I",
        OverworldAction.MERCHANT: "M",
        OverworldAction.BLACKSMITH: "B",
        OverworldAction.ENCHANTER: "E",
        OverworldAction.ALCHEMIST: "A",
        OverworldAction.CRAFT: "C",
        OverworldAction.INSPECT: "I",
        OverworldAction.USE: "U",
        OverworldAction.SAVE: "S",
        OverworldAction.LOAD: "L",
        OverworldAction.QUIT: "Q",
        OverworldAction.BACK: "B",
        OverworldAction.CONFIRM: "Y",
        OverworldAction.CANCEL: "N",
        OverworldAction.ENTER_ENCOUNTER: "E",
        OverworldAction.START_FLOOR_ONE: "F",
        OverworldAction.START_FLOOR_TWO: "2",
        OverworldAction.FINALIZE_FLOOR_TWO_CLEAR: "F",
        OverworldAction.START_FLOOR_THREE: "3",
        OverworldAction.FINALIZE_FLOOR_THREE_CLEAR: "F",
        OverworldAction.FINALIZE_FLOOR_FOUR_CLEAR: "F",
        OverworldAction.FINALIZE_FLOOR_FIVE_APPROACH: "F",
        OverworldAction.CHALLENGE_ASHEN_REGENT: "5",
        OverworldAction.FINALIZE_FLOOR_FIVE_REUNION: "F",
        OverworldAction.SET_OUT: "Y",
        OverworldAction.RETRY: "R",
        OverworldAction.REST: "R",
        OverworldAction.SKIP_REST: "C",
        OverworldAction.MENU: "M",
        OverworldAction.RECRUIT_COMPANION: "R",
        OverworldAction.CHOOSE_FLOOR_TWO_HELPER: "B",
        OverworldAction.SELECT_PARTY: "P",
        OverworldAction.READY: "Y",
        OverworldAction.RETURN_TO_HUB: "H",
        OverworldAction.EXTRACT: "X",
        OverworldAction.SEARCH_SITE: "S",
        OverworldAction.CLAIM_DISCOVERY: "C",
        OverworldAction.EXPEDITIONS: "X",
        OverworldAction.PREPARE_EXPEDITION_FLOOR_ONE: "1",
        OverworldAction.PREPARE_EXPEDITION_FLOOR_TWO: "2",
        OverworldAction.PREPARE_EXPEDITION_FLOOR_FOUR: "4",
        OverworldAction.PREPARE_EXPEDITION_FLOOR_FIVE_APPROACH: "5",
        OverworldAction.REGION_PORTAL: "G",
        OverworldAction.DROWNED_RELIQUARY_BRIEFING: "B",
        OverworldAction.OPEN_PAIR_STORY: "T",
        OverworldAction.OPEN_ARCHIVE_MEMORY: "A",
        OverworldAction.OPEN_RELIQUARY_ECHO: "E",
        OverworldAction.STORY_CHOICE_ONE: "1",
        OverworldAction.STORY_CHOICE_TWO: "2",
        OverworldAction.STORY_CONTINUE: "C",
    }
    _REJECTED = object()

    def __init__(self, output_func=None):
        self._output = output_func or (lambda message: None)

    @staticmethod
    def _input_options(view):
        if view.contextual_route_option is None:
            return view.options
        return tuple(view.options) + (view.contextual_route_option,)

    def _option_key(self, option, view):
        if (
            view is not None
            and view.screen is OverworldScreen.REST
            and option.action is OverworldAction.RECRUIT_COMPANION
        ):
            return "J"
        if (
            view is not None
            and view.screen is OverworldScreen.REST
            and option.action is OverworldAction.SKIP_REST
            and any(candidate.action is OverworldAction.EXTRACT for candidate in view.options)
        ):
            return "N"
        if (
            view is not None
            and view.screen is OverworldScreen.VENDORS
            and option.action is OverworldAction.BACK
        ):
            return "X"
        return self._ACTION_KEYS[option.action]

    def option_key(self, option, view):
        return self._option_key(option, view)

    @staticmethod
    def _disabled_message(reason):
        return {
            OverworldAvailabilityReason.GROWTH_UNAVAILABLE: "Growth Point spending is not yet available.",
            OverworldAvailabilityReason.NO_GROWTH_POINTS: "Earn Growth Points by leveling up.",
            OverworldAvailabilityReason.STAT_AT_MAXIMUM: "That stat is already at its maximum.",
            OverworldAvailabilityReason.CRAFT_UNAVAILABLE: "Crafting is not yet available.",
            OverworldAvailabilityReason.NO_ITEM_SELECTED: "Select an item first.",
            OverworldAvailabilityReason.NO_OVERWORLD_USE: "That item cannot be used from the overworld.",
            OverworldAvailabilityReason.ENCOUNTER_INSPECTION_UNAVAILABLE: "No later M10 encounter is available.",
            OverworldAvailabilityReason.SAVE_UNAVAILABLE: "Saving is not yet available.",
            OverworldAvailabilityReason.LOAD_UNAVAILABLE: "Loading is not yet available.",
            OverworldAvailabilityReason.INSUFFICIENT_SHARED_GOLD: "You need 65 shared gold to recruit a Drifter.",
            OverworldAvailabilityReason.FLOOR_TWO_REPLAY_REQUIRES_AVAILABLE_HELPER: "Choose an active pair that leaves D3 or D4 available for the Floor II boss.",
            OverworldAvailabilityReason.INSUFFICIENT_EXPEDITION_ENERGY: "You need 10 energy to launch an assignment.",
        }[reason]

    @staticmethod
    def _merchant_blocked_message(reason):
        return merchant_blocked_message(reason)

    def translate_choice(self, view, choice):
        if view.screen is OverworldScreen.REGION_PORTAL:
            for number, region in enumerate(view.region_choices, start=1):
                if choice != str(number):
                    continue
                if not region.selectable:
                    self._output(region.message or "That region is unavailable.")
                    return self._REJECTED
                return ChooseRegion(region.region_id)
        if view.screen is OverworldScreen.REGION_DESTINATIONS:
            for number, destination in enumerate(
                view.destination_choices,
                start=1,
            ):
                if choice != str(number):
                    continue
                if not destination.enabled:
                    self._output(
                        destination.disabled_reason
                        or "That destination is unavailable."
                    )
                    return self._REJECTED
                return ChooseDestination(destination.destination_id)
        if view.screen is OverworldScreen.EXPEDITION_SETUP:
            for number, candidate in enumerate(view.expedition_choices, start=1):
                if choice != str(number):
                    continue
                if not candidate.enabled:
                    self._output(candidate.disabled_reason)
                    return self._REJECTED
                return ChooseExpeditionPlan(
                    candidate.destination_floor_id,
                    candidate.category,
                )
        if view.screen is OverworldScreen.EXPEDITIONS and choice.startswith("c"):
            index_text = choice[1:]
            if index_text.isdigit():
                index = int(index_text) - 1
                unclaimed = tuple(
                    report for report in view.expedition_reports
                    if not report.claimed
                )
                if 0 <= index < len(unclaimed):
                    return ChooseExpeditionReport(unclaimed[index].report_id)
        party_targets = None
        if view.screen is OverworldScreen.CHARACTER and view.character is not None:
            party_targets = view.character.targets
        elif view.screen is OverworldScreen.SKILLS and view.skills is not None:
            party_targets = view.skills.targets
        elif view.screen in {
            OverworldScreen.EQUIPMENT,
            OverworldScreen.BLACKSMITH,
            OverworldScreen.ENCHANTER,
        } and view.equipment is not None:
            party_targets = view.equipment.targets
            equipment = view.equipment
            if choice.startswith("e") and choice[1:].isdigit():
                index = int(choice[1:]) - 1
                if 0 <= index < len(equipment.instances):
                    return ChooseEquipmentInstance(
                        equipment.instances[index].instance_id
                    )
            if choice.startswith("a") and choice[1:].isdigit():
                index = int(choice[1:]) - 1
                if 0 <= index < len(equipment.actions):
                    action = equipment.actions[index]
                    if not action.enabled:
                        self._output(action.disabled_reason or "That action is unavailable.")
                        return self._REJECTED
                    if equipment.selected_instance_id is None:
                        self._output("Select equipment first.")
                        return self._REJECTED
                    return ChooseEquipmentAction(
                        target_drifter_id=equipment.selected_target_id,
                        equipment_instance_id=equipment.selected_instance_id,
                        operation=EquipmentOperation(action.operation),
                        modifier_instance_id=action.modifier_instance_id,
                        affix_id=action.affix_id,
                        expected_transaction_sequence=view.hub_transaction_sequence,
                    )

        if (
            view.screen is OverworldScreen.BLACKSMITH
            and view.merchant is not None
            and choice.startswith("t")
            and choice[1:].isdigit()
        ):
            index = int(choice[1:]) - 1
            if 0 <= index < len(view.merchant.targets):
                return ChooseMerchantTarget(
                    view.merchant.targets[index].drifter_id
                )

        if view.screen is OverworldScreen.EQUIPMENT_CONFIRMATION:
            if choice == "y":
                return ChooseEquipmentConfirmation(True)
            if choice == "n":
                return ChooseEquipmentConfirmation(False)
        if party_targets is not None and choice.startswith("t") and choice[1:].isdigit():
            index = int(choice[1:]) - 1
            if 0 <= index < len(party_targets):
                return ChooseCharacterTarget(party_targets[index].drifter_id)

        if view.screen is OverworldScreen.WEAPON and view.weapon is not None:
            weapon = view.weapon
            if choice.startswith("t") and choice[1:].isdigit():
                index = int(choice[1:]) - 1
                if 0 <= index < len(weapon.targets):
                    return ChooseWeaponTarget(weapon.targets[index].drifter_id)
        if view.screen in {
            OverworldScreen.MERCHANT,
            OverworldScreen.BLACKSMITH,
            OverworldScreen.HUB_INVENTORY,
            OverworldScreen.ALCHEMIST,
        } and view.hub_economy is not None:
            economy = view.hub_economy
            if choice.startswith("r"):
                parts = choice.split()
                token = parts[0]
                if token[1:].isdigit() and len(parts) <= 2:
                    index = int(token[1:]) - 1
                    quantity = (
                        int(parts[1])
                        if len(parts) == 2 and parts[1].isdigit()
                        else 1
                    )
                    if 0 <= index < len(economy.buybacks):
                        offer = economy.buybacks[index]
                        if (
                            quantity >= 1
                            and quantity <= offer.remaining_quantity
                            and offer.can_recover
                        ):
                            return ChooseHubBuyback(
                                offer.sale_id,
                                quantity,
                                view.hub_transaction_sequence,
                            )
                    self._output("That buyback is unavailable.")
                    return self._REJECTED
            parts = choice.split()
            token = parts[0]
            if len(parts) > 2 or (
                len(parts) == 2 and not parts[1].isdigit()
            ):
                return self._REJECTED
            quantity = int(parts[1]) if len(parts) == 2 else 1
            for prefix, operation, enabled_name in (
                ("b", HubSupplyOperation.BUY, "can_buy"),
                ("s", HubSupplyOperation.SELL, "can_sell"),
                ("l", HubSupplyOperation.LOAD, "can_load"),
                ("u", HubSupplyOperation.UNLOAD, "can_unload"),
            ):
                if token.startswith(prefix) and token[len(prefix):].isdigit():
                    index = int(token[len(prefix):]) - 1
                    if 0 <= index < len(economy.items):
                        item = economy.items[index]
                        maximum = (
                            item.max_buy_quantity
                            if operation is HubSupplyOperation.BUY
                            else item.max_sell_quantity
                            if operation is HubSupplyOperation.SELL
                            else None
                        )
                        if (
                            getattr(item, enabled_name)
                            and quantity >= 1
                            and (maximum is None or quantity <= maximum)
                        ):
                            return ChooseHubSupplyAction(
                                operation,
                                item.item_id,
                                view.hub_transaction_sequence,
                                quantity,
                            )
                        self._output("That Hub supply action is unavailable.")
                        return self._REJECTED
            if view.screen is OverworldScreen.ALCHEMIST and choice.startswith("a") and choice[1:].isdigit():
                index = int(choice[1:]) - 1
                if 0 <= index < len(economy.recipes):
                    recipe = economy.recipes[index]
                    if recipe.can_craft:
                        return ChooseAlchemyRecipe(
                            recipe.recipe_id,
                            view.hub_transaction_sequence,
                        )
                    self._output("That Alchemy recipe is unavailable.")
                    return self._REJECTED

        if view.screen is OverworldScreen.BLACKSMITH and view.merchant is not None:
            merchant = view.merchant
            if choice.startswith("n") and choice[1:].isdigit():
                index = int(choice[1:]) - 1
                if (
                    view.hub_economy is not None
                    and 0 <= index < len(view.hub_economy.items)
                ):
                    component = view.hub_economy.items[index]
                    if component.can_install_component:
                        return ChooseBlacksmithInstallComponent(
                            merchant.selected_target_id,
                            component.item_id,
                            view.hub_transaction_sequence,
                        )
                self._output("That component cannot be installed.")
                return self._REJECTED
            if choice.startswith("t") and choice[1:].isdigit():
                index = int(choice[1:]) - 1
                if 0 <= index < len(merchant.targets):
                    return ChooseMerchantTarget(
                        merchant.targets[index].drifter_id
                    )
            if choice.startswith("c") and choice[1:].isdigit():
                index = int(choice[1:]) - 1
                if 0 <= index < len(merchant.component_recipes):
                    recipe = merchant.component_recipes[index]
                    if recipe.can_craft:
                        return ChooseMerchantCraftComponent(
                            merchant.selected_target_id,
                            recipe.component_id,
                            view.hub_transaction_sequence,
                        )
                    self._output("Not enough material to craft that component.")
                    return self._REJECTED
            if choice.startswith("i") and choice[1:].isdigit():
                index = int(choice[1:]) - 1
                if 0 <= index < len(merchant.slots):
                    slot = merchant.slots[index]
                    if slot.can_improve:
                        return ChooseMerchantImprove(
                            merchant.selected_target_id,
                            slot.slot_id,
                            view.hub_transaction_sequence,
                        )
                    self._output(self._merchant_blocked_message(slot.blocked_reason))
                    return self._REJECTED
            if choice.startswith("d") and choice[1:].isdigit():
                index = int(choice[1:]) - 1
                if 0 <= index < len(merchant.dismantle_items):
                    item = merchant.dismantle_items[index]
                    return ChooseMerchantDismantle(
                        merchant.selected_target_id,
                        item.item_id,
                        expected_transaction_sequence=view.hub_transaction_sequence,
                    )
            if choice.lower() == "v":
                if merchant.tier_v.can_attempt:
                    return ChooseMerchantTierV(
                        merchant.selected_target_id,
                        view.hub_transaction_sequence,
                    )
                self._output("Tier V attempt is unavailable.")
                return self._REJECTED

        if view.screen is OverworldScreen.ITEMS and view.inventory is not None:
            for number, item in enumerate(view.inventory.items, start=1):
                if choice == str(number):
                    return ChooseOverworldItem(item.selection_key)

        if view.screen is OverworldScreen.HEALING_TARGETS:
            for number, target in enumerate(view.healing_targets, start=1):
                if choice in {str(number), f"t{number}"}:
                    return ChooseOverworldHealingTarget(target.drifter_id)

        if view.screen is OverworldScreen.SKILLS and view.skills is not None:
            if choice.startswith("p") and choice[1:].isdigit():
                index = int(choice[1:]) - 1
                if 0 <= index < len(view.skills.advancement_options):
                    skill = view.skills.advancement_options[index]
                    if skill.can_purchase:
                        return ChooseAdvancementPurchase(
                            view.skills.selected_target_id,
                            skill.skill_id,
                        )
                    self._output(skill.blocked_reason or "That skill is unavailable.")
                    return self._REJECTED
            parts = choice.split()
            if (
                len(parts) == 3
                and parts[0] == "e"
                and parts[1].isdigit()
                and parts[2].isdigit()
            ):
                move_index = int(parts[1]) - 1
                slot = int(parts[2]) - 1
                if (
                    0 <= move_index < len(view.skills.available_moves)
                    and 0 <= slot < 4
                ):
                    move = view.skills.available_moves[move_index]
                    return ChooseAdvancementEquip(
                        view.skills.selected_target_id,
                        move.move_id,
                        slot,
                    )
                self._output("That move or loadout slot is unavailable.")
                return self._REJECTED
            for number, row in enumerate(view.skills.stats, start=1):
                if choice != str(number):
                    continue
                if row.increase_enabled:
                    return ChoosePermanentStatIncrease(row.stat_name)
                self._output(self._disabled_message(row.disabled_reason))
                return self._REJECTED

        if (
            view.screen is OverworldScreen.COMPANION_SELECTION
            and view.companion_choices
        ):
            for number, candidate in enumerate(view.companion_choices, start=1):
                if choice != str(number):
                    continue
                if candidate.enabled:
                    return ChooseCompanion(candidate.drifter_id, candidate.event_id)
                self._output(self._disabled_message(candidate.disabled_reason))
                return self._REJECTED

        if (
            view.screen is OverworldScreen.FLOOR_TWO_HELPER_SELECTION
            and view.temporary_helper_choices
        ):
            for number, candidate in enumerate(view.temporary_helper_choices, start=1):
                if choice == str(number):
                    return ChooseFloorTwoBossHelper(candidate.drifter_id)

        if view.screen is OverworldScreen.PARTY_SELECTION:
            for number, choice_view in enumerate(view.active_party_choices, start=1):
                if choice != str(number):
                    continue
                return ChooseActivePair(choice_view.drifter_ids)

        if view.screen in {
            OverworldScreen.DISCOVERY_SEARCHERS,
            OverworldScreen.DISCOVERY_TARGETS,
        }:
            for number, target in enumerate(view.discovery_choices, start=1):
                if choice != str(number):
                    continue
                input_type = (
                    ChooseDiscoverySearcher
                    if view.screen is OverworldScreen.DISCOVERY_SEARCHERS
                    else ChooseDiscoveryTarget
                )
                return input_type(target.drifter_id)

        for option in self._input_options(view):
            key = self._option_key(option, view).lower()
            if choice != key:
                continue
            if option.enabled:
                return ChooseOverworldAction(option.action)
            self._output(self._disabled_message(option.disabled_reason))
            return self._REJECTED
        return None
