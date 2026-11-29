"""Stateless terminal rendering and semantic input for the overworld."""

import builtins
import shutil
import sys
import textwrap

from app.iteration import first_or_none
from app.presentation.overworld_models import (
    MapNodeState,
    OverworldAvailabilityReason,
    OverworldScreen,
    OverworldView,
)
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


class TerminalOverworldUI:
    _REJECTED = object()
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

    def render(self, view):
        if not isinstance(view, OverworldView):
            raise TypeError("view must be an OverworldView")
        width = max(1, int(self._width_provider()))
        lines = (
            self._framed_lines(view, width)
            if width >= 60
            else self._linear_lines(view, width)
        )
        if self._interactive and self._ansi_enabled:
            lines = ("\033[2J\033[H" + lines[0],) + tuple(lines[1:])
        for line in lines:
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

    def _framed_lines(self, view, width):
        chars = self._frame_characters()
        inner_width = width - 4
        lines = [
            chars["top_left"]
            + chars["horizontal"] * (width - 2)
            + chars["top_right"]
        ]
        title = self._screen_title(view.screen)
        lines.append(self._boxed_line(f"{title}  |  {view.location_label}", width, chars))
        lines.append(self._divider(width, chars))
        for body_line in self._body_lines(view, inner_width):
            lines.append(self._boxed_line(body_line, width, chars))
        lines.append(self._divider(width, chars))
        for control_line in self._control_lines(view, inner_width):
            lines.append(self._boxed_line(control_line, width, chars))
        lines.append(
            chars["bottom_left"]
            + chars["horizontal"] * (width - 2)
            + chars["bottom_right"]
        )
        return tuple(lines)

    def _linear_lines(self, view, width):
        lines = [
            self._screen_title(view.screen),
            f"Location: {view.location_label}",
            "",
        ]
        lines.extend(self._body_lines(view, width))
        lines.append("")
        lines.extend(self._control_lines(view, width))
        return tuple(
            wrapped
            for line in lines
            for wrapped in self._wrap(line, width)
        )

    def _body_lines(self, view, width):
        if view.screen in {
            OverworldScreen.MAIN,
            OverworldScreen.OPTIONS,
            OverworldScreen.QUIT_CONFIRMATION,
            OverworldScreen.LOAD_CONFIRMATION,
        }:
            lines = ["ADVENTURE", ""]
            lines.extend(self._wrapped(view.adventure_text, width))
            if view.contextual_route_option is not None:
                lines.extend(
                    (
                        "",
                        self._option_label(view.contextual_route_option, view=view),
                    )
                )
            if view.screen is OverworldScreen.QUIT_CONFIRMATION:
                lines.extend(("", "Exit this session without saving?"))
            elif view.screen is OverworldScreen.LOAD_CONFIRMATION:
                load_prompt = (
                    "Load the saved session and replace the current session?"
                )
                if view.adventure_text != load_prompt:
                    lines.extend(("", load_prompt))
        elif view.screen is OverworldScreen.HUB:
            lines = ["ADVENTURE", ""]
            lines.extend(self._wrapped(view.adventure_text, width))
            lines.extend(("", f"Shared gold: {view.shared_gold}"))
        elif view.screen is OverworldScreen.VENDORS:
            lines = ["HUB SERVICES", "", "Choose a specialist for the service you need."]
        elif view.screen is OverworldScreen.REGION_PORTAL:
            lines = ["REGIONS", ""]
            for number, region in enumerate(view.region_choices, start=1):
                status = "" if region.selectable else " [Unavailable]"
                lines.append(f"{number}. {region.display_name}{status}")
                if region.message:
                    lines.extend(self._wrapped(region.message, width))
            if view.knowledge_facts:
                lines.extend(("", "KNOWN INTELLIGENCE"))
                lines.extend(
                    f"{fact.label}: {fact.status.title()}"
                    for fact in view.knowledge_facts
                )
        elif view.screen is OverworldScreen.REGION_DESTINATIONS:
            lines = ["DESTINATIONS", ""]
            for number, destination in enumerate(
                view.destination_choices,
                start=1,
            ):
                status = (
                    f" | {destination.knowledge_status.title()}"
                    if destination.knowledge_status is not None
                    else ""
                )
                availability = (
                    ""
                    if destination.enabled
                    else f" [Unavailable: {destination.disabled_reason}]"
                )
                lines.append(
                    f"{number}. {destination.display_name}{status}{availability}"
                )
            if view.knowledge_facts:
                lines.extend(("", "KNOWN INTELLIGENCE"))
                lines.extend(
                    f"{fact.label}: {fact.status.title()}"
                    for fact in view.knowledge_facts
                )
        elif view.screen in {
            OverworldScreen.MERCHANT,
            OverworldScreen.HUB_INVENTORY,
            OverworldScreen.ALCHEMIST,
        }:
            lines = list(self._hub_economy_lines(view))
        elif view.screen is OverworldScreen.EXPEDITIONS:
            lines = [
                "EXPEDITION ENERGY",
                f"{view.expedition_energy}/100 | Launch cost: 10",
                "",
                "Prepare an assignment for a compatible two-Drifter outing.",
            ]
            reports = view.expedition_reports
            if reports:
                lines.extend(("", "HUB REPORTS"))
                claim_number = 0
                for report in reports:
                    lines.append(
                        f"{report.destination_floor_label} | "
                        f"{report.category_label} | {report.reward_summary}"
                    )
                    if report.claimed:
                        lines.append("Claimed")
                    else:
                        claim_number += 1
                        lines.append(f"[C{claim_number}] Claim report")
            else:
                lines.extend(("", "No completed expedition reports."))
        elif view.screen is OverworldScreen.EXPEDITION_SETUP:
            lines = [
                "CHOOSE ASSIGNMENT",
                f"Energy: {view.expedition_energy}/100 | Launch cost: 10",
                "",
            ]
            lines.extend(
                f"{number}. {choice.destination_floor_label} | "
                f"{choice.category_label}"
                + (
                    ""
                    if choice.enabled
                    else f" [Unavailable: {choice.disabled_reason}]"
                )
                for number, choice in enumerate(view.expedition_choices, start=1)
            )
        elif view.screen is OverworldScreen.EXPEDITION_CONFIRMATION:
            confirmation = view.expedition_confirmation
            lines = [
                "CONFIRM EXPEDITION",
                f"Outing: {confirmation.outing_floor_label}",
                f"Destination: {confirmation.destination_floor_label}",
                f"Assignment: {confirmation.category_label}",
                "Expedition pair: " + " + ".join(
                    confirmation.expedition_member_names
                ),
                f"Energy: {confirmation.energy_cost} | "
                f"Available: {confirmation.current_energy}",
                "The 20-minute timer starts when confirmed.",
            ]
        elif view.screen is OverworldScreen.COMPANION_SELECTION:
            lines = [
                "RECRUIT A COMPANION",
                f"Shared gold: {view.shared_gold}",
                f"Recruitment cost: {view.recruitment_cost}",
                "",
            ]
            for number, candidate in enumerate(view.companion_choices, start=1):
                availability = "" if candidate.enabled else " [Unavailable]"
                lines.append(
                    f"{number}. {candidate.display_name} | "
                    f"{candidate.archetype_label} | {candidate.cost} gold"
                    f"{availability}"
                )
                lines.extend(self._wrapped(candidate.summary, width))
        elif view.screen is OverworldScreen.FLOOR_TWO_HELPER_SELECTION:
            lines = ["TEMPORARY FLOOR II BOSS HELPER", ""]
            lines.extend(
                f"{number}. {candidate.display_name} | "
                f"{candidate.archetype_label} | Level {candidate.level}"
                for number, candidate in enumerate(
                    view.temporary_helper_choices,
                    start=1,
                )
            )
        elif view.screen is OverworldScreen.PARTY_SELECTION:
            lines = ["CHOOSE YOUR PARTY", ""]
            for number, choice in enumerate(view.active_party_choices, start=1):
                selected = " [Selected]" if choice.selected else ""
                lines.append(
                    f"{number}. {choice.display_names[0]} + "
                    f"{choice.display_names[1]}{selected}"
                )
        elif view.screen in {
            OverworldScreen.DISCOVERY_SEARCHERS,
            OverworldScreen.DISCOVERY_TARGETS,
        }:
            lines = [
                "CHOOSE A DRIFTER",
                view.discovery_reward_text,
                "",
            ]
            lines.extend(
                f"{number}. {choice.display_name}"
                for number, choice in enumerate(view.discovery_choices, start=1)
            )
        elif view.screen is OverworldScreen.DISCOVERY_CONFIRMATION:
            lines = [
                "CONFIRM DISCOVERY",
                view.discovery_reward_text,
                f"Target: {view.discovery_target_id}",
                "Consume the source permanently for this Drifter?",
            ]
        elif view.screen is OverworldScreen.PARTY_READY:
            lines = ["PARTY READY", ""]
            lines.extend(self._wrapped(view.adventure_text, width))
            lines.extend(("", f"Shared gold: {view.shared_gold}"))
        elif view.screen is OverworldScreen.OUTING:
            lines = ["OUTING", ""] + list(
                self._wrapped(view.adventure_text, width)
            )
        elif view.screen is OverworldScreen.EXTRACTION:
            rewards = view.outing_rewards
            lines = ["EXTRACTION", ""]
            lines.extend(self._wrapped(view.adventure_text, width))
            lines.extend(
                (
                    "",
                    f"Pending rewards: {rewards.experience} EXP, {rewards.gold} gold",
                )
            )
            if rewards.items:
                lines.extend(
                    f"{item.quantity} x {item.display_name or item.item_id}"
                    for item in rewards.items
                )
            else:
                lines.append("Items: none")
        elif view.screen is OverworldScreen.CHARACTER:
            lines = list(self._character_lines(view, width))
        elif view.screen is OverworldScreen.SKILLS:
            lines = list(self._skills_lines(view, width))
        elif view.screen is OverworldScreen.RESPEC_CONFIRMATION:
            lines = list(self._respec_lines(view, width))
        elif view.screen is OverworldScreen.WEAPON:
            lines = list(self._weapon_lines(view, width))
        elif view.screen is OverworldScreen.BLACKSMITH:
            lines = list(self._hub_economy_lines(view))
            lines.extend(("", "BLACKSMITH SERVICES", ""))
            lines.extend(self._merchant_lines(view))
            if view.equipment is not None:
                lines.extend(("", "PHYSICAL EQUIPMENT SERVICES", ""))
                lines.extend(self._equipment_lines(view))
        elif view.screen in {
            OverworldScreen.EQUIPMENT,
            OverworldScreen.ENCHANTER,
        }:
            lines = list(self._equipment_lines(view))
        elif view.screen is OverworldScreen.EQUIPMENT_CONFIRMATION:
            lines = [view.equipment_confirmation.title, ""]
            lines.extend(view.equipment_confirmation.details)
        elif view.screen is OverworldScreen.ALCHEMY_CONFIRMATION:
            lines = ["CONFIRM ALCHEMY CRAFT", ""]
            lines.extend(self._wrapped(view.adventure_text, width))
        elif view.screen is OverworldScreen.HEALING_TARGETS:
            item_id = (
                view.inventory.selected_item_key.split(":", 1)[1]
                if view.inventory is not None
                and view.inventory.selected_item_key is not None
                else "healing_potion"
            )
            is_mana_potion = item_id == "mana_potion"
            resource_name = "Mana" if is_mana_potion else "HP"
            lines = [f"CHOOSE A DRIFTER FOR {resource_name.upper()}", ""]
            lines.extend(
                f"{index}. {target.display_name} | "
                f"{resource_name} "
                f"{target.mana_current if is_mana_potion else target.hp_current}/"
                f"{target.mana_maximum if is_mana_potion else target.hp_maximum}"
                for index, target in enumerate(view.healing_targets, start=1)
            )
        elif view.screen in {OverworldScreen.ITEMS, OverworldScreen.ITEM_INSPECT}:
            lines = list(self._inventory_lines(view, width))
        elif view.screen is OverworldScreen.MAP:
            lines = list(self._map_lines(view, width))
        elif view.screen is OverworldScreen.MAP_INSPECT:
            lines = list(self._map_inspection_lines(view))
        elif view.screen is OverworldScreen.REST:
            lines = [
                "REST",
                "",
                "Rest fully restores HP and Mana.",
                "Super and all other persistent state are preserved.",
            ]
            if view.contextual_route_option is not None:
                lines.extend(
                    (
                        "",
                        self._option_label(
                            view.contextual_route_option,
                            view=view,
                        ),
                    )
                )
        elif view.screen is OverworldScreen.STORY_SCENE:
            lines = ["STORY", ""]
            for line in view.adventure_text.splitlines():
                if line:
                    lines.extend(self._wrapped(line, width))
                else:
                    lines.append("")
        else:
            raise ValueError(f"unsupported overworld screen: {view.screen!r}")
        if view.notice:
            lines.extend(("", f"NOTICE: {view.notice}"))
        if view.expedition_status is not None:
            status = view.expedition_status
            remaining = status.remaining_seconds
            time_text = (
                "Complete; settles when the outing ends."
                if remaining == 0
                else f"{remaining // 60}:{remaining % 60:02d} remaining"
            )
            lines.extend(
                (
                    "",
                    "EXPEDITION",
                    f"{status.category_label} | {status.destination_floor_label} | {time_text}",
                    "Pair: " + " + ".join(status.expedition_member_names),
                )
            )
        return tuple(lines or ("",))

    def _character_lines(self, view, width):
        character = view.character
        lines = [
            f"[ {character.display_name} ]",
            character.archetype_label,
            "",
            "CHOOSE DRIFTER",
        ]
        lines.extend(
            f"T{index}. {'> ' if target.selected else ''}{target.display_name}"
            for index, target in enumerate(character.targets, start=1)
        )
        lines.extend(("", "STATS"))
        stat_pairs = [
            f"{row.label}: {row.value}"
            for row in character.stats
        ]
        lines.extend(
            stat_pairs
            if width < 60
            else self._two_column_values(stat_pairs, width)
        )
        progression_lines = [
            "",
            f"Level {character.level}",
            f"HP {character.hp_current}/{character.hp_maximum}",
            f"Mana {character.mana_current}/{character.mana_maximum}",
            f"Super {character.super_current}/{character.super_maximum}",
        ]
        if character.exp_threshold is None:
            progression_lines.append("XP MAX LEVEL")
        else:
            progression_lines.append(
                self._meter_line(
                    "XP",
                    character.exp_current,
                    character.exp_threshold,
                    character.exp_fill_bps,
                    width,
                )
            )
        lines.extend(progression_lines)
        return tuple(lines)

    def _skills_lines(self, view, width):
        skills = view.skills
        lines = [
            "LEVEL UP",
            f"Growth Points: {skills.growth_points_available}",
            skills.growth_message,
            "",
            "CHOOSE DRIFTER",
        ]
        lines.extend(
            f"T{index}. {'> ' if target.selected else ''}{target.display_name}"
            for index, target in enumerate(skills.targets, start=1)
        )
        lines.append("")
        for number, row in enumerate(skills.stats, start=1):
            if row.increase_enabled:
                control = "[+1]"
            elif row.disabled_reason is OverworldAvailabilityReason.NO_GROWTH_POINTS:
                control = "[No Growth Points]"
            elif row.disabled_reason is OverworldAvailabilityReason.STAT_AT_MAXIMUM:
                control = "[Maximum]"
            else:
                control = "[Unavailable]"
            lines.append(
                f"{number}. {row.label:<14} {row.value:>3}  {control}"
            )
        lines.extend(("", "ATTACKS"))
        for move in skills.moves:
            lines.append(
                f"{move.name} | Power {move.power} | Accuracy {move.accuracy}% | "
                f"{(move.resource_type or 'none').title()} {move.resource_cost} | "
                f"{(move.damage_type or 'none').title()}"
            )
            lines.extend(self._wrapped(move.description, width))
        lines.extend(("", "ADVANCEMENT SKILLS"))
        for number, skill in enumerate(skills.advancement_options, start=1):
            if skill.purchased:
                status = "Purchased"
            elif skill.can_purchase:
                status = "Ready"
            else:
                status = skill.blocked_reason or "Unavailable"
            lines.append(
                f"P{number}. {skill.name} | Tier {skill.tier} | "
                f"{skill.gp_cost} GP | {status}"
            )
            lines.extend(self._wrapped(skill.purpose, width))
        lines.extend(("", "NORMAL-MOVE LOADOUT"))
        equipped_ids = set()
        for slot in skills.loadout:
            equipped_ids.add(slot.move.move_id)
            lines.append(f"{slot.slot + 1}. {slot.move.name}")
        lines.extend(("", "AVAILABLE NORMAL MOVES"))
        for number, move in enumerate(skills.available_moves, start=1):
            equipped = " [Equipped]" if move.move_id in equipped_ids else ""
            lines.append(f"E {number}. {move.name}{equipped}")
        return tuple(lines)

    def _respec_lines(self, view, width):
        preview = view.respec_preview
        lines = [
            "RESPEC PREVIEW",
            preview.display_name,
            f"Growth Points: {preview.current_growth_points} -> "
            f"{preview.resulting_growth_points} "
            f"(refund {preview.growth_points_refunded})",
            "Revision Parchment: "
            + ("not required" if preview.first_respec else str(preview.revision_parchment_cost)),
            "",
            "REMOVED STAT PURCHASES",
        ]
        lines.extend(
            f"{name.title()} +{amount}"
            for name, amount in preview.removed_stat_points
        )
        if not preview.removed_stat_points:
            lines.append("None")
        lines.extend(("", "REMOVED SKILLS"))
        lines.extend(preview.removed_skills or ("None",))
        lines.extend(("", "RESULTING STATS"))
        lines.extend(
            f"{row.label}: {row.value}"
            for row in preview.resulting_stats
        )
        lines.extend(("", "Weapon, level, XP, and independent progression are preserved."))
        return tuple(
            line
            for value in lines
            for line in self._wrapped(value, width)
        )

    def _weapon_lines(self, view, width):
        weapon = view.weapon
        lines = [
            weapon.name,
            weapon.weapon_type,
            f"Wielder: {weapon.intended_wielder}",
            "",
            "CHOOSE DRIFTER",
        ]
        lines.extend(
            f"T{index}. {'> ' if target.selected else ''}{target.display_name}"
            for index, target in enumerate(weapon.targets, start=1)
        )
        lines.extend(
            (
                "",
                f"Physical identity: {weapon.physical_identity or 'None'}",
                f"Mystical identity: {weapon.mystical_identity or 'None'}",
                "",
                "COMPONENTS",
            )
        )
        for slot_index, slot in enumerate(weapon.components, start=1):
            lines.append(
                f"{slot_index}. {slot.label}: {slot.installed_component_name}"
            )
            lines.extend(
                f"   Effect: {effect}"
                for effect in slot.installed_effect_summary
            )
        lines.extend(
            (
                "",
                "BONUSES",
            )
        )
        lines.extend(f"{bonus.label} +{bonus.amount}" for bonus in weapon.bonuses)
        lines.extend(("", "DESCRIPTION"))
        lines.extend(self._wrapped(weapon.description, width))
        return tuple(lines)

    @staticmethod
    def _merchant_lines(view):
        merchant = view.merchant
        lines = [
            f"Crafting Level {merchant.crafting_level} | "
            f"Crafting XP {merchant.crafting_experience}",
            "",
            "CHOOSE DRIFTER",
        ]
        lines.extend(
            f"T{index}. {'> ' if target.selected else ''}{target.display_name}"
            for index, target in enumerate(merchant.targets, start=1)
        )
        lines.extend(("", merchant.weapon_name, "WEAPON SLOTS"))
        for index, slot in enumerate(merchant.slots, start=1):
            availability = (
                f"Grade material: {slot.material_quantity}/{slot.material_cost}"
                if slot.can_improve
                else TerminalOverworldUI._merchant_blocked_message(
                    slot.blocked_reason
                )
            )
            lines.append(
                f"I{index}. {slot.label} {slot.progress}/100 | "
                f"{slot.material_name} x{slot.material_cost} | {availability}"
            )
        lines.extend(("", "SHARED MATERIALS"))
        lines.extend(
            f"{material.display_name}: {material.quantity}"
            for material in merchant.materials
        )
        lines.extend(("", "DISMANTLE"))
        if merchant.dismantle_items:
            lines.extend(
                f"D{index}. {item.display_name} x{item.quantity}"
                for index, item in enumerate(merchant.dismantle_items, start=1)
            )
        else:
            lines.append("No dismantlable items.")
        lines.extend(("", "COMPONENT RECIPES"))
        if merchant.component_recipes:
            lines.extend(
                f"C{index}. Craft & install {recipe.display_name} ({recipe.slot_label}) | "
                f"{recipe.material_name} x{recipe.material_cost} | "
                f"Crafting +{recipe.crafting_award}"
                f"{' [Unavailable: ' + recipe.blocked_reason.replace('_', ' ') + ']' if recipe.blocked_reason else ''}"
                + (f" | {'; '.join(recipe.effect_summary)}" if recipe.effect_summary else "")
                for index, recipe in enumerate(merchant.component_recipes, start=1)
            )
        else:
            lines.append("No component recipes for this weapon.")
        tier_v = merchant.tier_v
        tier_v_status = (
            "Complete"
            if tier_v.completed
            else "Available"
            if tier_v.can_attempt
            else f"Unavailable: {tier_v.blocked_reason}"
        )
        lines.extend(("", f"TIER V | {tier_v_status}"))
        lines.extend(
            f"{material.display_name}: {material.available}/{material.required}"
            for material in tier_v.materials
        )
        if tier_v.can_attempt:
            lines.append(
                f"V. Attempt Tier V ({tier_v.success_chance_percent}% chance)"
            )
        return tuple(lines)

    @staticmethod
    def _hub_economy_lines(view):
        economy = view.hub_economy
        lines = [
            "HUB STORAGE",
            f"Shared gold: {economy.shared_gold}",
            f"CARRIED SUPPLIES {economy.carried_units}/{economy.carried_capacity}",
        ]
        if economy.items:
            for index, item in enumerate(economy.items, start=1):
                controls = []
                if item.shop_stocked:
                    controls.append(
                        f"B{index} Buy {item.base_price}g (stock {item.stock_quantity})"
                    )
                if item.sellable:
                    controls.append(f"S{index} Sell {item.resale_price}g")
                if item.can_install_component:
                    controls.append(f"N{index} Install on selected Drifter")
                if item.carryable:
                    controls.extend((f"L{index} Load", f"U{index} Unload"))
                lines.append(
                    f"{item.display_name}: stored {item.stored_quantity}, "
                    f"carried {item.carried_quantity}"
                    + (" | " + " | ".join(controls) if controls else "")
                )
        else:
            lines.append("No merchandise is available here.")
        if economy.buybacks:
            lines.extend(("", "BUYBACK"))
            lines.extend(
                f"R{index}. {offer.display_name} x{offer.remaining_quantity} "
                f"at {offer.unit_price}g each"
                for index, offer in enumerate(economy.buybacks, start=1)
            )
        if economy.recipes:
            lines.extend(
                (
                    "",
                    "ALCHEMY",
                    f"Level {economy.alchemy_level} | {economy.alchemy_experience} XP",
                )
            )
            lines.extend(
                f"A{index}. {recipe.display_name}: "
                f"{' + '.join(recipe.ingredient_summary)} -> "
                f"{' + '.join(recipe.output_summary)}"
                f" | +{recipe.experience_award} XP"
                f"{' | confirmation required' if recipe.requires_confirmation else ''}"
                f"{' [Unavailable]' if not recipe.can_craft else ''}"
                for index, recipe in enumerate(economy.recipes, start=1)
            )
        return tuple(lines)

    @staticmethod
    def _merchant_blocked_message(reason):
        return {
            "tier_locked": "Tier gate locked",
            "insufficient_materials": "Not enough material",
            "maximum_progress": "Maximum progress",
        }.get(reason, "Unavailable")

    @staticmethod
    def _equipment_lines(view):
        equipment = view.equipment
        lines = [
            "CHOOSE DRIFTER",
        ]
        if view.screen is OverworldScreen.ENCHANTER:
            lines.extend(
                (
                    "",
                    f"ENCHANTING LEVEL {equipment.enchanting_level} | "
                    f"{equipment.enchanting_experience} XP",
                    "KNOWN AFFIXES",
                )
            )
            lines.extend(equipment.known_affixes or ("None",))
        lines.extend(
            f"T{index}. {'> ' if target.selected else ''}{target.display_name}"
            for index, target in enumerate(equipment.targets, start=1)
        )
        lines.extend(
            (
                "",
                "OWNED EQUIPMENT",
            )
        )
        if equipment.instances:
            for index, item in enumerate(equipment.instances, start=1):
                marker = ">" if item.instance_id == equipment.selected_instance_id else " "
                security = "Secured" if item.secured else "Unsecured"
                detail = [item.slot_id.title(), security]
                if item.rarity is not None:
                    detail.append(f"{item.rarity.title()} +{item.upgrade_rank}")
                if item.equipped_by_name is not None:
                    detail.append(f"Equipped by {item.equipped_by_name}")
                lines.append(
                    f"E{index}. {marker} {item.display_name} | "
                    + " | ".join(detail)
                )
            selected = first_or_none(
                (
                    item
                    for item in equipment.instances
                    if item.instance_id == equipment.selected_instance_id
                )
            )
            if selected is not None:
                lines.extend(("", f"INSPECTING: {selected.display_name}"))
                lines.extend(selected.stat_summary or ("No stat bonuses.",))
                lines.extend(
                    selected.modifier_summary or ("No installed modifiers.",)
                )
        else:
            lines.append("No owned equipment.")
        lines.extend(
            (
                "",
                "AVAILABLE MODIFIERS",
            )
        )
        if equipment.modifiers:
            lines.extend(
                f"M{index}. {modifier.display_name} | Grade {modifier.grade} | "
                f"{'Secured' if modifier.secured else 'Unsecured'}"
                for index, modifier in enumerate(equipment.modifiers, start=1)
            )
        else:
            lines.append("No available modifiers.")
        lines.extend(
            (
                "",
                "STATIC ACCESSORIES",
                f"Pendant: {equipment.pendant.item_name}",
                f"Ring: {equipment.ring.item_name}",
                "",
                "BENEFITS",
            )
        )
        lines.extend(equipment.benefits)
        if equipment.actions:
            lines.extend(("", "ACTIONS"))
            lines.extend(
                f"A{index}. {action.label}"
                f"{' [Unavailable: ' + action.disabled_reason + ']' if not action.enabled else ''}"
                f"{' | ' + action.summary if action.summary else ''}"
                for index, action in enumerate(equipment.actions, start=1)
            )
        return tuple(lines)

    def _inventory_lines(self, view, width):
        inventory = view.inventory
        if view.screen is OverworldScreen.ITEM_INSPECT:
            item = inventory.inspected_item
            lines = [
                item.display_name,
                f"Quantity: {item.quantity} | {item.location_label}",
                "",
            ]
            lines.extend(self._wrapped(item.description, width))
            return tuple(lines)
        lines = ["ITEMS", ""]
        if not inventory.items:
            lines.append("No items are currently available.")
            return tuple(lines)
        for number, item in enumerate(inventory.items, start=1):
            marker = ">" if item.selection_key == inventory.selected_item_key else " "
            lines.append(
                f"{marker} {number}. {item.display_name} x{item.quantity} "
                f"[{item.location_label}]"
            )
        return tuple(lines)

    def _map_lines(self, view, width):
        lines = ["SURFACE ROUTE", ""]
        markers = {
            MapNodeState.CURRENT: ">>",
            MapNodeState.COMPLETED: "OK",
            MapNodeState.REMAINING: "..",
        }
        for index, node in enumerate(view.route_map.nodes):
            lines.append(
                f"{markers[node.state]} [{node.kind_label}] {node.display_label}"
            )
            if index < len(view.route_map.nodes) - 1:
                lines.append("   |")
        lines.extend(("", "Travel is fixed; the map is inspection-only."))
        return tuple(lines)

    @staticmethod
    def _map_inspection_lines(view):
        inspection = view.encounter_inspection
        if inspection is None:
            return ("No later M10 encounter is available.",)
        lines = [
            inspection.encounter_label,
            "Boss Encounter" if inspection.boss else "Encounter",
            "",
            "COMPOSITION",
        ]
        lines.extend(inspection.composition)
        return tuple(lines)

    def _control_lines(self, view, width):
        labels = [self._option_label(option, view=view) for option in view.options]
        if not labels:
            return ("",)
        if width < 60:
            return tuple(labels)
        return self._two_column_values(labels, width)

    @staticmethod
    def _input_options(view):
        if view.contextual_route_option is None:
            return view.options
        return tuple(view.options) + (view.contextual_route_option,)

    def _option_label(self, option, *, view=None):
        key = self._option_key(option, view)
        suffix = " [Unavailable]" if not option.enabled else ""
        return f"[{key}] {option.label}{suffix}"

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
            and any(
                candidate.action is OverworldAction.EXTRACT
                for candidate in view.options
            )
        ):
            return "N"
        if (
            view is not None
            and view.screen is OverworldScreen.VENDORS
            and option.action is OverworldAction.BACK
        ):
            return "X"
        return self._ACTION_KEYS[option.action]

    @staticmethod
    def _two_column_values(values, width):
        column_width = max(1, (width - 3) // 2)
        rows = []
        for index in range(0, len(values), 2):
            left = values[index][:column_width]
            right = values[index + 1] if index + 1 < len(values) else ""
            rows.append(left.ljust(column_width) + " | " + right[:column_width])
        return tuple(rows)

    def _meter_line(self, label, current, maximum, fill_bps, width):
        suffix = f" {current}/{maximum}"
        if width < 30:
            return f"{label}{suffix}"
        bar_width = max(8, width - len(label) - len(suffix) - 4)
        filled = bar_width * fill_bps // 10_000
        if self._unicode_enabled:
            bar = "█" * filled + "░" * (bar_width - filled)
        else:
            bar = "#" * filled + "-" * (bar_width - filled)
        return self._fit(f"{label} [{bar}]{suffix}", width)

    def _frame_characters(self):
        if self._unicode_enabled:
            return {
                "top_left": "┌",
                "top_right": "┐",
                "bottom_left": "└",
                "bottom_right": "┘",
                "middle_left": "├",
                "middle_right": "┤",
                "horizontal": "─",
                "vertical": "│",
            }
        return {
            "top_left": "+",
            "top_right": "+",
            "bottom_left": "+",
            "bottom_right": "+",
            "middle_left": "+",
            "middle_right": "+",
            "horizontal": "-",
            "vertical": "|",
        }

    @staticmethod
    def _divider(width, chars):
        return (
            chars["middle_left"]
            + chars["horizontal"] * (width - 2)
            + chars["middle_right"]
        )

    @staticmethod
    def _boxed_line(content, width, chars):
        inner_width = width - 4
        return (
            f"{chars['vertical']} "
            f"{content[:inner_width].ljust(inner_width)} "
            f"{chars['vertical']}"
        )

    @staticmethod
    def _fit(value, width):
        if len(value) <= width:
            return value
        if width <= 3:
            return value[:width]
        return value[: width - 3] + "..."

    @staticmethod
    def _wrap(value, width):
        return tuple(
            textwrap.wrap(
                value,
                width=max(1, width),
                break_long_words=True,
                break_on_hyphens=False,
            )
            or ("",)
        )

    def _wrapped(self, value, width):
        return self._wrap(value, width)

    @staticmethod
    def _screen_title(screen):
        return {
            OverworldScreen.MAIN: "OVERWORLD",
            OverworldScreen.HUB: "HUB",
            OverworldScreen.COMPANION_SELECTION: "RECRUITMENT",
            OverworldScreen.FLOOR_TWO_HELPER_SELECTION: "BOSS HELPER",
            OverworldScreen.PARTY_SELECTION: "PARTY SELECTION",
            OverworldScreen.PARTY_READY: "PARTY READY",
            OverworldScreen.OUTING: "OUTING",
            OverworldScreen.EXTRACTION: "EXTRACTION",
            OverworldScreen.CHARACTER: "CHARACTER",
            OverworldScreen.SKILLS: "SKILLS",
            OverworldScreen.WEAPON: "WEAPON",
            OverworldScreen.EQUIPMENT: "EQUIPMENT",
            OverworldScreen.EQUIPMENT_CONFIRMATION: "CONFIRM EQUIPMENT ACTION",
            OverworldScreen.VENDORS: "VENDORS",
            OverworldScreen.HUB_INVENTORY: "HUB INVENTORY",
            OverworldScreen.MERCHANT: "MERCHANT",
            OverworldScreen.BLACKSMITH: "BLACKSMITH",
            OverworldScreen.ENCHANTER: "ENCHANTER",
            OverworldScreen.ALCHEMIST: "ALCHEMIST",
            OverworldScreen.ALCHEMY_CONFIRMATION: "ALCHEMY CONFIRMATION",
            OverworldScreen.ITEMS: "ITEMS",
            OverworldScreen.ITEM_INSPECT: "ITEM INSPECTION",
            OverworldScreen.HEALING_TARGETS: "USE POTION",
            OverworldScreen.DISCOVERY_SEARCHERS: "SEARCH SITE",
            OverworldScreen.DISCOVERY_TARGETS: "CLAIM DISCOVERY",
            OverworldScreen.DISCOVERY_CONFIRMATION: "CONFIRM DISCOVERY",
            OverworldScreen.EXPEDITIONS: "EXPEDITIONS",
            OverworldScreen.EXPEDITION_SETUP: "EXPEDITION SETUP",
            OverworldScreen.EXPEDITION_CONFIRMATION: "CONFIRM EXPEDITION",
            OverworldScreen.REGION_PORTAL: "REGION PORTAL",
            OverworldScreen.REGION_DESTINATIONS: "DESTINATIONS",
            OverworldScreen.MAP: "MAP",
            OverworldScreen.MAP_INSPECT: "ENCOUNTER INSPECTION",
            OverworldScreen.OPTIONS: "OPTIONS",
            OverworldScreen.QUIT_CONFIRMATION: "QUIT",
            OverworldScreen.LOAD_CONFIRMATION: "LOAD",
            OverworldScreen.RESPEC_CONFIRMATION: "RESPEC",
            OverworldScreen.REST: "REST",
            OverworldScreen.STORY_SCENE: "STORY",
        }[screen]

    @staticmethod
    def _disabled_message(reason):
        return {
            OverworldAvailabilityReason.GROWTH_UNAVAILABLE: (
                "Growth Point spending is not yet available."
            ),
            OverworldAvailabilityReason.NO_GROWTH_POINTS: (
                "Earn Growth Points by leveling up."
            ),
            OverworldAvailabilityReason.STAT_AT_MAXIMUM: (
                "That stat is already at its maximum."
            ),
            OverworldAvailabilityReason.CRAFT_UNAVAILABLE: (
                "Crafting is not yet available."
            ),
            OverworldAvailabilityReason.NO_ITEM_SELECTED: (
                "Select an item first."
            ),
            OverworldAvailabilityReason.NO_OVERWORLD_USE: (
                "That item cannot be used from the overworld."
            ),
            OverworldAvailabilityReason.ENCOUNTER_INSPECTION_UNAVAILABLE: (
                "No later M10 encounter is available."
            ),
            OverworldAvailabilityReason.SAVE_UNAVAILABLE: (
                "Saving is not yet available."
            ),
            OverworldAvailabilityReason.LOAD_UNAVAILABLE: (
                "Loading is not yet available."
            ),
            OverworldAvailabilityReason.INSUFFICIENT_SHARED_GOLD: (
                "You need 65 shared gold to recruit a Drifter."
            ),
            OverworldAvailabilityReason.FLOOR_TWO_REPLAY_REQUIRES_AVAILABLE_HELPER: (
                "Choose an active pair that leaves D3 or D4 available for the Floor II boss."
            ),
            OverworldAvailabilityReason.INSUFFICIENT_EXPEDITION_ENERGY: (
                "You need 10 energy to launch an assignment."
            ),
        }[reason]
