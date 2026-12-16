"""Pure translation from persistent session state to overworld views."""

from app.content.catalog import get_drifter_spec, get_permanent_discovery_source, get_route_node_spec, get_route_spec
from app.game.expedition_state import _now_utc
from app.game.game_state import GameState
from app.game.overworld_state import ContextualRoutePhase
from app.game.party_state import DungeonPhase
from app.game.recruitment import available_recruitment_event
from app.game.region_progression import portal_regions, visible_destinations
from app.iteration import first_or_none
from app.presentation.overworld_models import DestinationChoiceView, InventoryView, OutingItemRewardView, OutingRewardsView, OverworldScreen, OverworldView, RegionChoiceView
from app.presentation.visual_assets import destination_visual_asset_id
from app.presentation.overworld_view_support import (
    STAT_ORDER,
    _adjacent_run_counts,
    _shared_item_display_name,
)


_SURFACE_ROUTE = get_route_spec("surface")
_FIRST_SURFACE_NODE_ID = _SURFACE_ROUTE.nodes[0].node_id












class OverworldPresenter:
    def __init__(self):
        from app.presentation.overworld_character_views import CharacterViewBuilder
        from app.presentation.overworld_equipment_views import EquipmentViewBuilder
        from app.presentation.overworld_expedition_views import ExpeditionViewBuilder
        from app.presentation.overworld_inventory_views import InventoryViewBuilder
        from app.presentation.overworld_options import OverworldOptionBuilder
        from app.presentation.overworld_party_views import PartyChoiceBuilder
        from app.presentation.overworld_route_views import RouteViewBuilder

        self._character_views = CharacterViewBuilder()
        self._equipment_views = EquipmentViewBuilder()
        self._expedition_views = ExpeditionViewBuilder()
        self._hub_views = None
        self._inventory_views = InventoryViewBuilder()
        self._party_views = PartyChoiceBuilder()
        self._route_views = RouteViewBuilder()
        self._option_builder = OverworldOptionBuilder(self._party_views)

    def _hub_view_builder(self):
        if self._hub_views is None:
            from app.presentation.overworld_hub_views import HubViewBuilder

            self._hub_views = HubViewBuilder()
        return self._hub_views
    def build(
        self,
        game_state,
        *,
        screen=OverworldScreen.MAIN,
        selected_item_key=None,
        selected_character_target_id=None,
        selected_merchant_target_id=None,
        selected_weapon_target_id=None,
        adventure_text=None,
        notice=None,
        save_available=False,
        load_available=False,
        respec_available=False,
        respec_preview=None,
        discovery_source_id=None,
        discovery_target_id=None,
        selected_equipment_instance_id=None,
        equipment_confirmation=None,
        expedition_outing_floor_id=None,
        expedition_pending=None,
        selected_region_id=None,
        story_scene_id=None,
        now=None,
    ):
        if not isinstance(game_state, GameState):
            raise TypeError("game_state must be a GameState")
        screen = OverworldScreen(screen)
        recruitment_event = (
            available_recruitment_event(game_state)
            if screen is OverworldScreen.COMPANION_SELECTION
            else None
        )
        now = _now_utc() if now is None else now
        node = get_route_node_spec(game_state.overworld_state.current_route_node_id)
        if adventure_text is None:
            adventure_text = (
                self._hub_adventure_text(game_state, screen)
                if screen
                in {
                    OverworldScreen.HUB,
                    OverworldScreen.FLOOR_ONE_WARNING,
                    OverworldScreen.COMPANION_SELECTION,
                    OverworldScreen.PARTY_SELECTION,
                    OverworldScreen.PARTY_READY,
                    OverworldScreen.OUTING,
                    OverworldScreen.EXTRACTION,
                    OverworldScreen.VENDORS,
                    OverworldScreen.HUB_INVENTORY,
                    OverworldScreen.MERCHANT,
                    OverworldScreen.BLACKSMITH,
                    OverworldScreen.ENCHANTER,
                    OverworldScreen.ALCHEMIST,
                    OverworldScreen.EXPEDITIONS,
                    OverworldScreen.EXPEDITION_SETUP,
                    OverworldScreen.EXPEDITION_CONFIRMATION,
                    OverworldScreen.REGION_PORTAL,
                    OverworldScreen.REGION_DESTINATIONS,
                }
                else self._default_adventure_text(game_state)
            )
        items = self._inventory_views._inventory_items(game_state)
        selected_item = first_or_none(
            item
            for item in items
            if item.selection_key == selected_item_key
        )
        options = self._option_builder._options(
            game_state,
            screen,
            selected_item,
            save_available=save_available,
            load_available=load_available,
            respec_available=respec_available,
            story_scene_id=story_scene_id,
            now=now,
        )
        contextual_route_option = self._option_builder._contextual_route_option(
            game_state,
            screen,
        )

        return OverworldView(
            route_id=game_state.overworld_state.active_route_id,
            route_node_id=game_state.overworld_state.current_route_node_id,
            lead_drifter_id=game_state.player_state.drifter_id,
            screen=screen,
            location_label=(
                node.display_label
                if game_state.overworld_state.active_route_id
                in {
                    "floor_one",
                    "floor_two",
                    "floor_three",
                    "floor_four",
                    "floor_five_approach",
                }
                and game_state.party_state.phase
                in {DungeonPhase.OUTING, DungeonPhase.EXTRACTION}
                else (
                    "Floor 1 Hub"
                    if game_state.party_state.phase is not DungeonPhase.OUTSIDE
                    else node.display_label
                )
            ),
            adventure_text=adventure_text,
            notice=notice,
            options=options,
            respec_preview=respec_preview,
            equipment_confirmation=equipment_confirmation,
            expedition_energy=game_state.expedition_state.preview_energy(now),
            expedition_status=self._expedition_views._expedition_status(game_state, now),
            expedition_choices=(
                self._expedition_views._expedition_choices(game_state, now)
                if screen is OverworldScreen.EXPEDITION_SETUP
                else ()
            ),
            expedition_reports=(
                self._expedition_views._expedition_reports(game_state)
                if screen is OverworldScreen.EXPEDITIONS
                else ()
            ),
            expedition_confirmation=(
                self._expedition_views._expedition_confirmation(
                    game_state,
                    expedition_outing_floor_id,
                    expedition_pending,
                    now,
                )
                if screen is OverworldScreen.EXPEDITION_CONFIRMATION
                else None
            ),
            region_choices=(
                tuple(
                    RegionChoiceView(
                        region_id=choice.region_id,
                        display_name=choice.display_name,
                        unlocked=choice.unlocked,
                        selectable=choice.selectable,
                        message=choice.message,
                    )
                    for choice in portal_regions(game_state)
                )
                if screen is OverworldScreen.REGION_PORTAL
                else ()
            ),
            selected_region_id=(
                selected_region_id
                if screen is OverworldScreen.REGION_DESTINATIONS
                else None
            ),
            destination_choices=(
                tuple(
                    DestinationChoiceView(
                        destination_id=choice.destination_id,
                        display_name=choice.display_name,
                        enabled=choice.enabled,
                        disabled_reason=choice.reason,
                        knowledge_status=(
                            None
                            if choice.knowledge_status is None
                            else choice.knowledge_status.value
                        ),
                        visual_asset_id=destination_visual_asset_id(
                            choice.destination_id
                        ),
                    )
                    for choice in visible_destinations(
                        game_state,
                        selected_region_id,
                    )
                )
                if screen is OverworldScreen.REGION_DESTINATIONS
                else ()
            ),
            knowledge_facts=(
                self._party_views._knowledge_fact_views(game_state)
                if screen in {
                    OverworldScreen.REGION_PORTAL,
                    OverworldScreen.REGION_DESTINATIONS,
                }
                else ()
            ),
            contextual_route_option=contextual_route_option,
            character=(
                self._character_views._character_view(game_state, selected_character_target_id)
                if screen is OverworldScreen.CHARACTER
                else None
            ),
            skills=(
                self._character_views._skills_view(
                    game_state,
                    selected_character_target_id,
                    respec_available=respec_available,
                )
                if screen is OverworldScreen.SKILLS
                else None
            ),
            weapon=(
                self._character_views._weapon_view(game_state, selected_weapon_target_id)
                if screen is OverworldScreen.WEAPON
                else None
            ),
            merchant=(
                self._hub_view_builder()._merchant_view(
                    game_state, selected_merchant_target_id
                )
                if screen is OverworldScreen.BLACKSMITH
                else None
            ),
            hub_economy=(
                self._hub_view_builder()._hub_economy_view(
                    game_state,
                    screen,
                    selected_target_id=selected_merchant_target_id,
                )
                if screen in {
                    OverworldScreen.MERCHANT,
                    OverworldScreen.BLACKSMITH,
                    OverworldScreen.HUB_INVENTORY,
                    OverworldScreen.ALCHEMIST,
                }
                else None
            ),
            hub_transaction_sequence=(
                game_state.party_state.hub_economy_state.transaction_sequence
            ),
            equipment=(
                self._equipment_views._equipment_view(
                    game_state,
                    selected_character_target_id,
                    selected_equipment_instance_id,
                    action_scope=screen,
                )
                if screen in {
                    OverworldScreen.EQUIPMENT,
                    OverworldScreen.BLACKSMITH,
                    OverworldScreen.ENCHANTER,
                }
                else None
            ),
            inventory=(
                InventoryView(
                    items=items,
                    selected_item_key=(
                        selected_item.selection_key if selected_item else None
                    ),
                    inspected_item=(
                        selected_item
                        if screen is OverworldScreen.ITEM_INSPECT
                        else None
                    ),
                )
                if screen in {
                    OverworldScreen.ITEMS,
                    OverworldScreen.ITEM_INSPECT,
                    OverworldScreen.HEALING_TARGETS,
                }
                else None
            ),
            route_map=(
                self._route_views._map_view(game_state)
                if screen is OverworldScreen.MAP
                else None
            ),
            encounter_inspection=(
                self._route_views._map_encounter_inspection_view(game_state)
                if screen is OverworldScreen.MAP_INSPECT
                else None
            ),
            companion_choices=(
                self._party_views._companion_choices(game_state)
                if screen is OverworldScreen.COMPANION_SELECTION
                else ()
            ),
            temporary_helper_choices=(
                self._party_views._temporary_helper_choices(game_state)
                if screen is OverworldScreen.FLOOR_TWO_HELPER_SELECTION
                else ()
            ),
            active_party_choices=(
                self._party_views._active_party_choices(game_state)
                if screen is OverworldScreen.PARTY_SELECTION
                else ()
            ),
            active_drifter_ids=(
                game_state.party_state.active_drifter_ids
                if screen is OverworldScreen.PARTY_SELECTION
                else ()
            ),
            shared_gold=(
                game_state.party_state.shared_gold
                if screen
                in {
                    OverworldScreen.HUB,
                    OverworldScreen.COMPANION_SELECTION,
                    OverworldScreen.PARTY_READY,
                }
                else None
            ),
            recruitment_cost=(
                (recruitment_event.cost if recruitment_event is not None else None)
                if screen is OverworldScreen.COMPANION_SELECTION
                else None
            ),
            outing_rewards=(
                OutingRewardsView(
                    experience=game_state.party_state.outing_rewards.experience,
                    gold=game_state.party_state.outing_rewards.gold,
                    items=tuple(
                        OutingItemRewardView(
                            item_id=item_id,
                            quantity=quantity,
                            display_name=_shared_item_display_name(item_id),
                        )
                        for item_id, quantity in sorted(
                            game_state.party_state.outing_rewards.items.items()
                        )
                    ),
                )
                if screen is OverworldScreen.EXTRACTION
                else None
            ),
            healing_targets=(
                self._inventory_views._healing_targets(
                    game_state,
                    (
                        selected_item.selection_key.split(":", 1)[1]
                        if selected_item is not None
                        else "healing_potion"
                    ),
                )
                if screen is OverworldScreen.HEALING_TARGETS
                else ()
            ),
            discovery_choices=(
                self._party_views._discovery_choices(game_state)
                if screen in {
                    OverworldScreen.DISCOVERY_SEARCHERS,
                    OverworldScreen.DISCOVERY_TARGETS,
                }
                else ()
            ),
            discovery_source_id=(
                discovery_source_id
                if screen in {
                    OverworldScreen.DISCOVERY_SEARCHERS,
                    OverworldScreen.DISCOVERY_TARGETS,
                    OverworldScreen.DISCOVERY_CONFIRMATION,
                }
                else None
            ),
            discovery_reward_text=(
                self._discovery_reward_text(discovery_source_id)
                if screen in {
                    OverworldScreen.DISCOVERY_SEARCHERS,
                    OverworldScreen.DISCOVERY_TARGETS,
                    OverworldScreen.DISCOVERY_CONFIRMATION,
                }
                else None
            ),
            discovery_target_id=(
                discovery_target_id
                if screen is OverworldScreen.DISCOVERY_CONFIRMATION
                else None
            ),
        )







    @staticmethod
    def _hub_adventure_text(game_state, screen):
        if screen is OverworldScreen.REGION_PORTAL:
            return "Choose a region to view its currently known destinations."
        if screen is OverworldScreen.REGION_DESTINATIONS:
            return "Choose a destination. Locked or unfinished content cannot be entered."
        if screen is OverworldScreen.EXPEDITIONS:
            return (
                "Passive assignments run alongside compatible two-Drifter outings. "
                "Floor III and the four-Drifter reunion cannot run with an assignment."
            )
        if screen is OverworldScreen.EXPEDITION_SETUP:
            return "Choose an available assignment and completed-floor destination."
        if screen is OverworldScreen.EXPEDITION_CONFIRMATION:
            return "Confirming spends 10 energy. The 20-minute timer starts immediately."
        if screen is OverworldScreen.COMPANION_SELECTION:
            return "Choose one Drifter to join your party."
        if screen is OverworldScreen.PARTY_SELECTION:
            return "Choose the two Drifters for your next outing."
        if screen is OverworldScreen.FLOOR_ONE_WARNING:
            return (
                "Death means returning to the Hub. All unsecured XP, gold, "
                "and items are lost. No retry, rewind, or continue."
            )
        if screen is OverworldScreen.PARTY_READY:
            return "Your party is ready to set out."
        if screen is OverworldScreen.OUTING:
            return "Your party has set out from the Floor 1 Hub."
        if screen is OverworldScreen.EXTRACTION:
            return "The Goblin trio is defeated. Return to the hub to secure your rewards."
        if screen is OverworldScreen.VENDORS:
            return "Choose a specialist for the service you need."
        if screen is OverworldScreen.HUB_INVENTORY:
            return "Manage shared storage and prepare the carried supply pack."
        if screen is OverworldScreen.MERCHANT:
            return "Buy and sell eligible goods with the Merchant."
        if screen is OverworldScreen.BLACKSMITH:
            return "Improve weapons and manage physical equipment."
        if screen is OverworldScreen.ENCHANTER:
            return "Extract or apply armor modifiers."
        if screen is OverworldScreen.ALCHEMIST:
            return "Craft the alchemical recipes currently available to your party."
        if game_state.party_state.phase is DungeonPhase.PARTY_READY:
            return "Your party is assembled and ready to set out."
        if game_state.party_state.tutorial_complete:
            return "Your party has returned to the Floor 1 Hub. Prepare for the next outing."
        return "You have reached the Floor 1 Hub. Recruit one companion to continue."






    @staticmethod
    def _discovery_reward_text(source_id):
        source = get_permanent_discovery_source(source_id)
        if source.discovery_type.value == "ancient_well":
            return f"Ancient Well: +{source.amount} Max HP"
        if source.discovery_type.value == "forgotten_altar":
            return f"Forgotten Altar: +{source.amount} Max Mana"
        return f"Spirit Relic: +{source.amount} Growth Points"

    @staticmethod
    def _default_adventure_text(game_state):
        if game_state.floor_two_boss_settlement_pending:
            return (
                "The Goblin Lord's victory is saved. Finalize the Floor 2 clear "
                "to return to the Hub."
            )
        if game_state.floor_three_boss_settlement_pending:
            return (
                "The Floor III boss victory is saved. Finalize the Floor 3 clear "
                "to return to the Hub."
            )
        if game_state.floor_four_boss_settlement_pending:
            return (
                "The Tidebound Curator's victory is saved. Finalize the Floor IV "
                "clear to return to the Hub."
            )
        if game_state.floor_five_approach_settlement_pending:
            return (
                "The Ashen Vault approach victory is saved. Finalize the "
                "approach to reveal the arena and return to the Hub."
            )
        if game_state.floor_five_reunion_settlement_pending:
            return (
                "The Ashen Regent's victory is saved. Finalize the Floor V "
                "clear and Region 2 unlock to return to the Hub."
            )
        if (
            game_state.overworld_state.active_route_id == "floor_two"
            and game_state.overworld_state.current_route_node_id
            in {"floor_two_pre_boss_rest", "floor_two_battle_10"}
        ):
            helper_id = game_state.party_state.floor_two_boss_helper_id
            if helper_id is not None:
                helper = get_drifter_spec(helper_id)
                return (
                    f"{helper.display_name} will join the Floor II boss battle "
                    "only."
                )
            return (
                "At the Rest, D3 and D4 warn that a difficult battle lies ahead "
                "and offer to help. Choose one for the Floor II boss only."
            )
        current_label = get_route_node_spec(
            game_state.overworld_state.current_route_node_id
        ).display_label
        phase = game_state.overworld_state.current_contextual_route_phase
        if phase is ContextualRoutePhase.RETRY:
            return f"{current_label} still blocks the route. Regroup and try again."
        if phase is ContextualRoutePhase.NONE:
            return f"{current_label} is cleared. The route continues ahead."
        if (
            game_state.overworld_state.current_route_node_id
            == _FIRST_SURFACE_NODE_ID
        ):
            return "The road through Ketlyv begins at the edge of the Goblin horde."
        return f"{current_label} awaits along the surface route."
