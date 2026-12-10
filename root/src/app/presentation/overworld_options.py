"""Renderer-neutral overworldoption view projections."""

from app.content.catalog import get_inspectable_route_node_spec, get_permanent_discovery_search_source_at, get_route_node_spec, get_route_spec
from app.content.m8_story_scenes import get_story_scene
from app.content.route_spec import RouteNodeKind
from app.game.character_stories import available_m8_story_scene_ids
from app.game.expedition_state import EXPEDITION_LAUNCH_COST, FLOOR_FIVE_APPROACH_OUTING_ID, _now_utc, is_expeditions_unlocked
from app.game.floor_two_boss_helper import floor_two_replay_requires_available_helper
from app.game.overworld_state import ContextualRoutePhase
from app.game.party_state import DungeonPhase
from app.game.recruitment import available_recruitment_event
from app.game.region_progression import destination_availability, is_drowned_reliquary_briefing_available, is_reunion_boss_eligible
from app.presentation.overworld_models import OverworldAction, OverworldAvailabilityReason, OverworldOptionView, OverworldScreen


class OverworldOptionBuilder:
    def __init__(self, party_views):
        self._party_views = party_views

    def _options(
        self,
        game_state,
        screen,
        selected_item,
        *,
        save_available=False,
        load_available=False,
        respec_available=False,
        now=None,
        story_scene_id=None,
    ):
        enabled = self._enabled_option
        disabled = self._disabled_option
        if screen is OverworldScreen.MAIN:
            if game_state.floor_five_reunion_settlement_pending:
                return (
                    enabled(
                        OverworldAction.FINALIZE_FLOOR_FIVE_REUNION,
                        "Finalize Ashen Regent Victory",
                    ),
                )
            if game_state.floor_five_approach_settlement_pending:
                return (
                    enabled(
                        OverworldAction.FINALIZE_FLOOR_FIVE_APPROACH,
                        "Finalize Ashen Vault Approach",
                    ),
                )
            if game_state.floor_four_boss_settlement_pending:
                settlement_action = (
                    enabled(
                        OverworldAction.FINALIZE_FLOOR_FOUR_CLEAR,
                        "Finalize Floor IV Clear",
                    ),
                )
            elif game_state.floor_three_boss_settlement_pending:
                settlement_action = (
                    enabled(
                        OverworldAction.FINALIZE_FLOOR_THREE_CLEAR,
                        "Finalize Floor III Clear",
                    ),
                )
            elif game_state.floor_two_boss_settlement_pending:
                settlement_action = (
                    enabled(
                        OverworldAction.FINALIZE_FLOOR_TWO_CLEAR,
                        "Finalize Floor II Clear",
                    ),
                )
            else:
                settlement_action = ()
            if settlement_action:
                return settlement_action
            talisman_option = self._return_talisman_option(game_state)
            return settlement_action + talisman_option + (
                enabled(OverworldAction.CHARACTER, "Character"),
                enabled(OverworldAction.ITEMS, "Items"),
                enabled(OverworldAction.MAP, "Map"),
                enabled(OverworldAction.OPTIONS, "Options"),
            )
        if screen is OverworldScreen.HUB:
            party_state = game_state.party_state
            portal_action = (
                (enabled(OverworldAction.REGION_PORTAL, "Region Portal"),)
                if party_state.phase in {
                    DungeonPhase.HUB,
                    DungeonPhase.PARTY_READY,
                }
                else ()
            )
            briefing_action = (
                (
                    enabled(
                        OverworldAction.DROWNED_RELIQUARY_BRIEFING,
                        "Drowned Reliquary Briefing",
                    ),
                )
                if is_drowned_reliquary_briefing_available(game_state)
                else ()
            )
            story_actions = self._story_entry_options(game_state, screen)
            vendor_actions = ()
            inventory_action = ()
            if party_state.phase is DungeonPhase.HUB:
                vendor_actions = (enabled(OverworldAction.VENDORS, "Vendors"),)
                inventory_action = (
                    enabled(OverworldAction.HUB_INVENTORY, "Hub Inventory"),
                )
                if party_state.tutorial_complete:
                    recruitment_actions = (
                        (
                            enabled(
                                OverworldAction.RECRUIT_COMPANION,
                                "Recruit Companion",
                            ),
                        )
                        if available_recruitment_event(game_state) is not None
                        else ()
                    )
                    party_actions = (
                        (enabled(OverworldAction.SELECT_PARTY, "Choose Party"),)
                        if len(game_state.recruited_members) >= 2
                        else ()
                    ) + (
                        enabled(OverworldAction.START_FLOOR_ONE, "Start Floor 1"),
                    ) + (
                        (
                            self._disabled_option(
                                OverworldAction.START_FLOOR_TWO,
                                "Start Floor 2",
                                OverworldAvailabilityReason.FLOOR_TWO_REPLAY_REQUIRES_AVAILABLE_HELPER,
                            ),
                        )
                        if party_state.floor_two_cleared
                        and floor_two_replay_requires_available_helper(
                            party_state.active_drifter_ids
                        )
                        else (
                            (enabled(OverworldAction.START_FLOOR_TWO, "Start Floor 2"),)
                            if party_state.floor_one_cleared
                            else ()
                        )
                    ) + recruitment_actions
                    if party_state.floor_two_cleared:
                        party_actions += (
                            enabled(
                                OverworldAction.START_FLOOR_THREE,
                                "Start Floor 3",
                            )
                            if len(game_state.recruited_members) == 4
                            else disabled(
                                OverworldAction.START_FLOOR_THREE,
                                "Start Floor 3",
                                OverworldAvailabilityReason.FLOOR_THREE_REQUIRES_FULL_ROSTER,
                            ),
                        )
                    if is_expeditions_unlocked(game_state):
                        party_actions += (
                            enabled(OverworldAction.EXPEDITIONS, "Expeditions"),
                        )
                    if is_reunion_boss_eligible(game_state):
                        party_actions += (
                            enabled(
                                OverworldAction.CHALLENGE_ASHEN_REGENT,
                                "Challenge Ashen Regent",
                            ),
                        )
                elif (
                    available_recruitment_event(game_state) is not None
                ):
                    party_actions = (
                        enabled(
                            OverworldAction.RECRUIT_COMPANION,
                            "Recruit Companion",
                        ),
                    )
                else:
                    party_actions = ()
            elif party_state.phase is DungeonPhase.PARTY_READY:
                vendor_actions = (enabled(OverworldAction.VENDORS, "Vendors"),)
                inventory_action = (
                    enabled(OverworldAction.HUB_INVENTORY, "Hub Inventory"),
                )
                party_actions = (
                    enabled(OverworldAction.READY, "Ready / Set Out"),
                )
            else:
                party_actions = ()
            return (
                portal_action
                + briefing_action
                + story_actions
                + vendor_actions
                + inventory_action
                + party_actions
                + (
                    enabled(OverworldAction.CHARACTER, "Character"),
                    enabled(OverworldAction.ITEMS, "Items"),
                    enabled(OverworldAction.MAP, "Map"),
                    enabled(OverworldAction.OPTIONS, "Options"),
                )
            )
        if screen is OverworldScreen.VENDORS:
            if game_state.party_state.phase in {
                DungeonPhase.HUB,
                DungeonPhase.PARTY_READY,
            }:
                return (
                    enabled(OverworldAction.MERCHANT, "Merchant"),
                    enabled(OverworldAction.BLACKSMITH, "Blacksmith"),
                    enabled(OverworldAction.ENCHANTER, "Enchanter"),
                    enabled(OverworldAction.ALCHEMIST, "Alchemist"),
                    enabled(OverworldAction.BACK, "Back"),
                )
            return (enabled(OverworldAction.BACK, "Back"),)
        if screen is OverworldScreen.EXPEDITIONS:
            actions = ()
            if game_state.party_state.phase is DungeonPhase.HUB:
                actions = (
                    enabled(
                        OverworldAction.PREPARE_EXPEDITION_FLOOR_ONE,
                        "Prepare for Floor I",
                    ),
                )
                if game_state.party_state.floor_one_cleared:
                    if (
                        game_state.party_state.floor_two_cleared
                        and floor_two_replay_requires_available_helper(
                            game_state.party_state.active_drifter_ids
                        )
                    ):
                        actions += (
                            disabled(
                                OverworldAction.PREPARE_EXPEDITION_FLOOR_TWO,
                                "Prepare for Floor II",
                                OverworldAvailabilityReason.FLOOR_TWO_REPLAY_REQUIRES_AVAILABLE_HELPER,
                            ),
                        )
                    else:
                        actions += (
                            enabled(
                                OverworldAction.PREPARE_EXPEDITION_FLOOR_TWO,
                                "Prepare for Floor II",
                            ),
                        )
                if game_state.party_state.floor_three_cleared:
                    availability = destination_availability(
                        game_state,
                        "drowned_reliquary",
                    )
                    if availability.enabled:
                        actions += (
                            enabled(
                                OverworldAction.PREPARE_EXPEDITION_FLOOR_FOUR,
                                "Prepare for Floor IV",
                            ),
                        )
                if game_state.party_state.floor_four_cleared:
                    from app.content.catalog import get_route_spec

                    try:
                        get_route_spec(FLOOR_FIVE_APPROACH_OUTING_ID)
                        has_approach_starter = callable(
                            getattr(
                                game_state.party_state,
                                "start_floor_five_approach_run",
                                None,
                            )
                        )
                    except ValueError:
                        has_approach_starter = False
                    if has_approach_starter:
                        actions += (
                            enabled(
                                OverworldAction.PREPARE_EXPEDITION_FLOOR_FIVE_APPROACH,
                                "Prepare for Floor V Approach",
                            ),
                        )
            return actions + (enabled(OverworldAction.BACK, "Back"),)
        if screen is OverworldScreen.EXPEDITION_SETUP:
            return (enabled(OverworldAction.BACK, "Back"),)
        if screen in {
            OverworldScreen.REGION_PORTAL,
            OverworldScreen.REGION_DESTINATIONS,
        }:
            return (enabled(OverworldAction.BACK, "Back"),)
        if screen is OverworldScreen.EXPEDITION_CONFIRMATION:
            current_energy = game_state.expedition_state.preview_energy(
                _now_utc() if now is None else now
            )
            confirm = (
                enabled(OverworldAction.CONFIRM, "Confirm Launch")
                if current_energy >= EXPEDITION_LAUNCH_COST
                else disabled(
                    OverworldAction.CONFIRM,
                    "Confirm Launch",
                    OverworldAvailabilityReason.INSUFFICIENT_EXPEDITION_ENERGY,
                )
            )
            return (confirm, enabled(OverworldAction.CANCEL, "Cancel"))
        if screen is OverworldScreen.COMPANION_SELECTION:
            return (enabled(OverworldAction.BACK, "Back"),)
        if screen is OverworldScreen.FLOOR_TWO_HELPER_SELECTION:
            return (enabled(OverworldAction.BACK, "Back"),)
        if screen is OverworldScreen.PARTY_SELECTION:
            return (enabled(OverworldAction.BACK, "Back"),)
        if screen in {
            OverworldScreen.DISCOVERY_SEARCHERS,
            OverworldScreen.DISCOVERY_TARGETS,
        }:
            return (enabled(OverworldAction.BACK, "Back"),)
        if screen is OverworldScreen.DISCOVERY_CONFIRMATION:
            return (
                enabled(OverworldAction.CONFIRM, "Confirm"),
                enabled(OverworldAction.CANCEL, "Cancel"),
            )
        if screen is OverworldScreen.EQUIPMENT_CONFIRMATION:
            return (
                enabled(OverworldAction.CONFIRM, "Confirm"),
                enabled(OverworldAction.CANCEL, "Cancel"),
            )
        if screen is OverworldScreen.FLOOR_ONE_WARNING:
            return (
                enabled(OverworldAction.SET_OUT, "Set Out"),
                enabled(OverworldAction.BACK, "Back"),
            )
        if screen is OverworldScreen.PARTY_READY:
            return (
                enabled(OverworldAction.READY, "Ready / Set Out"),
                enabled(OverworldAction.BACK, "Back"),
            )
        if screen is OverworldScreen.OUTING:
            return ()
        if screen is OverworldScreen.EXTRACTION:
            return (enabled(OverworldAction.RETURN_TO_HUB, "Return to Hub"),)
        if screen is OverworldScreen.CHARACTER:
            return (
                enabled(OverworldAction.SKILLS, "Skills"),
                enabled(OverworldAction.WEAPON, "Weapon"),
                enabled(OverworldAction.EQUIPMENT, "Equipment"),
                enabled(OverworldAction.BACK, "Back"),
            )
        if screen is OverworldScreen.SKILLS:
            return (
                (enabled(OverworldAction.RESPEC, "Respec"),)
                if respec_available
                else ()
            ) + (enabled(OverworldAction.BACK, "Back"),)
        if screen in {
            OverworldScreen.WEAPON,
            OverworldScreen.EQUIPMENT,
            OverworldScreen.MERCHANT,
            OverworldScreen.HUB_INVENTORY,
            OverworldScreen.BLACKSMITH,
            OverworldScreen.ENCHANTER,
            OverworldScreen.ALCHEMIST,
            OverworldScreen.ITEM_INSPECT,
            OverworldScreen.VENDORS,
        }:
            return (enabled(OverworldAction.BACK, "Back"),)
        if screen is OverworldScreen.ITEMS:
            return (
                disabled(
                    OverworldAction.CRAFT,
                    "Craft",
                    OverworldAvailabilityReason.CRAFT_UNAVAILABLE,
                ),
                (
                    enabled(OverworldAction.INSPECT, "Inspect")
                    if selected_item
                    else disabled(
                        OverworldAction.INSPECT,
                        "Inspect",
                        OverworldAvailabilityReason.NO_ITEM_SELECTED,
                    )
                ),
                (
                    enabled(OverworldAction.USE, "Use")
                    if selected_item and selected_item.overworld_use_enabled
                    else disabled(
                        OverworldAction.USE,
                        "Use",
                        (
                            OverworldAvailabilityReason.NO_OVERWORLD_USE
                            if selected_item
                            else OverworldAvailabilityReason.NO_ITEM_SELECTED
                        ),
                    )
                ),
                enabled(OverworldAction.BACK, "Back"),
            )
        if screen is OverworldScreen.HEALING_TARGETS:
            return (enabled(OverworldAction.BACK, "Back"),)
        if screen is OverworldScreen.ALCHEMY_CONFIRMATION:
            return (
                enabled(OverworldAction.CONFIRM, "Confirm Craft"),
                enabled(OverworldAction.CANCEL, "Cancel"),
            )
        if screen is OverworldScreen.MAP:
            inspectable = get_inspectable_route_node_spec(
                game_state.overworld_state.current_route_node_id
            )
            inspect_option = (
                enabled(OverworldAction.INSPECT, "Inspect")
                if inspectable is not None
                else disabled(
                    OverworldAction.INSPECT,
                    "Inspect",
                    OverworldAvailabilityReason.ENCOUNTER_INSPECTION_UNAVAILABLE,
                )
            )
            return (inspect_option, enabled(OverworldAction.BACK, "Back"))
        if screen is OverworldScreen.MAP_INSPECT:
            return (enabled(OverworldAction.BACK, "Back"),)
        if screen is OverworldScreen.OPTIONS:
            return (
                (
                    enabled(OverworldAction.SAVE, "Save")
                    if save_available
                    else disabled(
                        OverworldAction.SAVE,
                        "Save",
                        OverworldAvailabilityReason.SAVE_UNAVAILABLE,
                    )
                ),
                enabled(OverworldAction.QUIT, "Quit"),
                (
                    enabled(OverworldAction.LOAD, "Load")
                    if load_available
                    else disabled(
                        OverworldAction.LOAD,
                        "Load",
                        OverworldAvailabilityReason.LOAD_UNAVAILABLE,
                    )
                ),
                enabled(OverworldAction.BACK, "Back"),
            )
        if screen in {
            OverworldScreen.QUIT_CONFIRMATION,
            OverworldScreen.LOAD_CONFIRMATION,
            OverworldScreen.RESPEC_CONFIRMATION,
        }:
            return (
                enabled(OverworldAction.CONFIRM, "Confirm"),
                enabled(OverworldAction.CANCEL, "Cancel"),
            )
        if screen is OverworldScreen.STORY_SCENE:
            if story_scene_id is None:
                return (enabled(OverworldAction.BACK, "Back"),)
            scene = get_story_scene(story_scene_id)
            if story_scene_id in game_state.story_state.completed_events:
                return (enabled(OverworldAction.BACK, "Back"),)
            if scene.choices:
                choice_actions = tuple(
                    enabled(
                        OverworldAction.STORY_CHOICE_ONE
                        if index == 0
                        else OverworldAction.STORY_CHOICE_TWO,
                        choice.label,
                    )
                    for index, choice in enumerate(scene.choices)
                )
            else:
                choice_actions = (
                    enabled(OverworldAction.STORY_CONTINUE, "Finish Scene"),
                )
            return choice_actions + (enabled(OverworldAction.CANCEL, "Leave Scene"),)
        if screen is OverworldScreen.REST:
            if game_state.overworld_state.active_route_id in {
                "floor_one",
                "floor_two",
                "floor_three",
                "floor_four",
                "floor_five_approach",
            }:
                discovery_actions = ()
                helper_action = ()
                story_actions = self._story_entry_options(game_state, screen)
                if (
                    game_state.overworld_state.active_route_id == "floor_two"
                    and game_state.overworld_state.current_route_node_id
                    == "floor_two_pre_boss_rest"
                    and game_state.party_state.phase is DungeonPhase.OUTING
                ):
                    if (
                        game_state.party_state.floor_two_boss_helper_id is None
                        and self._party_views._temporary_helper_choices(game_state)
                    ):
                        helper_action = (
                            enabled(
                                OverworldAction.CHOOSE_FLOOR_TWO_HELPER,
                                "Choose Boss Helper",
                            ),
                        )
                source = get_permanent_discovery_search_source_at(
                    game_state.overworld_state.active_route_id,
                    game_state.overworld_state.current_route_node_id,
                )
                if (
                    source is not None
                    and game_state.party_state.phase is DungeonPhase.OUTING
                ):
                    source_id = source.source_id
                    world = game_state.world_state
                    if (
                        source_id in world.discovered_permanent_discovery_sources
                        and source_id not in world.permanent_discovery_claims
                    ):
                        discovery_actions = (
                            enabled(OverworldAction.CLAIM_DISCOVERY, "Claim Discovery"),
                        )
                    elif source_id not in world.discovered_permanent_discovery_sources:
                        run_id = game_state.party_state.active_run_id
                        already_searched = any(
                            event["run_id"] == run_id
                            and event["node_id"]
                            == game_state.overworld_state.current_route_node_id
                            and event["kind"] == "discovery_search"
                            for event in game_state.party_state.resolved_run_events
                        )
                        if not already_searched:
                            discovery_actions = (
                                enabled(OverworldAction.SEARCH_SITE, "Search Site"),
                            )
                return self._return_talisman_option(game_state) + (
                    enabled(OverworldAction.REST, "Recover"),
                ) + helper_action + story_actions + discovery_actions + (
                    (
                        enabled(OverworldAction.SAVE, "Save")
                        if save_available
                        else disabled(
                            OverworldAction.SAVE,
                            "Save",
                            OverworldAvailabilityReason.SAVE_UNAVAILABLE,
                        )
                    ),
                    enabled(OverworldAction.CHARACTER, "Character"),
                    enabled(OverworldAction.ITEMS, "Items"),
                    enabled(OverworldAction.EXTRACT, "Extract"),
                )
            return (
                enabled(OverworldAction.REST, "Rest"),
                (
                    enabled(OverworldAction.SAVE, "Save")
                    if save_available
                    else disabled(
                        OverworldAction.SAVE,
                        "Save",
                        OverworldAvailabilityReason.SAVE_UNAVAILABLE,
                    )
                ),
                enabled(OverworldAction.QUIT, "Quit"),
                enabled(OverworldAction.MENU, "Menu"),
            )
        raise ValueError(f"unsupported overworld screen: {screen!r}")

    def _story_entry_options(self, game_state, screen):
        actions = []
        for scene_id in available_m8_story_scene_ids(game_state, screen):
            if scene_id.startswith("m8_pair_scene_"):
                action = OverworldAction.OPEN_PAIR_STORY
                label = "Talk Together"
            elif scene_id == "m8_azh_archive_memory":
                action = OverworldAction.OPEN_ARCHIVE_MEMORY
                label = "Azhvielle's Archive Memory"
            else:
                action = OverworldAction.OPEN_RELIQUARY_ECHO
                label = "Discuss the Reliquary Report"
            actions.append(self._enabled_option(action, label))
        return tuple(actions)

    def _return_talisman_option(self, game_state):
        party_state = game_state.party_state
        if (
            game_state.overworld_state.active_route_id
            in {
                "floor_one",
                "floor_two",
                "floor_three",
                "floor_four",
                "floor_five_approach",
            }
            and party_state.phase is DungeonPhase.OUTING
            and party_state.carried_items.get("return_talisman", 0) > 0
            and not game_state.floor_two_boss_settlement_pending
            and not game_state.floor_three_boss_settlement_pending
            and not game_state.floor_four_boss_settlement_pending
            and not game_state.floor_five_approach_settlement_pending
        ):
            return (
                self._enabled_option(
                    OverworldAction.RETURN_WITH_TALISMAN,
                    "Use Return Talisman",
                ),
            )
        return ()

    def _contextual_route_option(self, game_state, screen):
        overworld = game_state.overworld_state
        helper_selected = (
            game_state.party_state.floor_two_boss_helper_id is not None
        )
        current_node_id = overworld.current_route_node_id
        current_node = get_route_node_spec(current_node_id)
        unresolved_rest = current_node_id not in set(
            overworld.resolved_rest_node_ids
        )
        if screen is OverworldScreen.MAIN and (
            current_node.kind is RouteNodeKind.REST and unresolved_rest
        ):
            return self._enabled_option(OverworldAction.REST, "Rest")
        if screen is OverworldScreen.REST and (
            current_node.kind is RouteNodeKind.REST and unresolved_rest
        ):
            if (
                overworld.active_route_id == "floor_two"
                and current_node_id == "floor_two_pre_boss_rest"
                and not helper_selected
            ):
                return None
            return self._enabled_option(
                OverworldAction.SKIP_REST,
                "Continue Without Rest",
            )
        if screen is not OverworldScreen.MAIN:
            return None
        if (
            game_state.floor_two_boss_settlement_pending
            or game_state.floor_three_boss_settlement_pending
            or game_state.floor_four_boss_settlement_pending
            or game_state.floor_five_approach_settlement_pending
            or game_state.floor_five_reunion_settlement_pending
        ):
            return None
        phase = game_state.overworld_state.current_contextual_route_phase
        if phase is ContextualRoutePhase.ENTER_ENCOUNTER:
            return self._enabled_option(
                OverworldAction.ENTER_ENCOUNTER,
                "Enter Encounter",
            )
        if phase is ContextualRoutePhase.RETRY:
            return self._enabled_option(OverworldAction.RETRY, "Retry")
        return None

    @staticmethod
    def _enabled_option(action, label):
        return OverworldOptionView(action, label, True)

    @staticmethod
    def _disabled_option(action, label, reason):
        return OverworldOptionView(action, label, False, reason)
