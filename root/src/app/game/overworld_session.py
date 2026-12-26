"""Overworld session orchestration around the existing Battle boundary."""

from enum import StrEnum
from typing import TypeAlias, Union

from app.content.catalog import (
    get_encounter_spec,
    get_encounter_item_rewards,
    get_encounter_item_drop_tables,
    get_encounter_rewards,
    get_drifter_spec,
    get_route_spec,
    get_route_node_spec,
    get_route_successor_id,
    get_permanent_discovery_source,
    get_permanent_discovery_search_source_at,
)
from app.content.region_progression_spec import (
    M8_ASHEN_ARENA_REVEALED_EVENT_ID,
    M8_DROWNED_BRIEFING_EVENT_ID,
)
from app.content.m8_story_scenes import format_story_scene, get_story_scene
from app.content.hub_economy import get_supply_item
from app.content.route_spec import RouteNodeKind
from app.content.armor_spec import get_armor_modifier
from app.content.equipment_spec import get_equipment_template
from app.content.weapon_progression_spec import get_material_spec
from app.game.game_state import GameState
from app.game.expedition_state import _now_utc
from app.game.hub_economy import HubEconomyService
from app.game.alchemy import AlchemyService, AlchemyStatus
from app.game.overworld_state import ContextualRoutePhase, OverworldState
from app.game.party_state import DungeonPhase, PartyState
from app.game.recruitment import available_recruitment_event
from app.game.party_operations import (
    recruit_drifter,
    recruitment_offer,
    select_active_party,
)
from app.game.permanent_discovery import (
    DiscoveryClaimStatus,
    PermanentDiscoveryService,
)
from app.game.run_events import RunEventService, RunEventStatus
from app.game.respec import RespecStatus
from app.game.equipment import (
    EquipmentActionStatus,
    EquipmentService,
    can_manage_equipment_target,
)
from app.game.armor_progression import ArmorProgressionService, ArmorProgressionStatus
from app.game.alchemist import AlchemistService, AlchemistStatus
from app.game.floor_two_boss_helper import (
    available_floor_two_boss_helper_ids,
    create_floor_two_boss_helper,
    floor_two_replay_requires_available_helper,
)
from app.game.region_progression import (
    destination_availability,
    is_drowned_reliquary_briefing_available,
    is_reunion_boss_eligible,
    reunion_boss_unavailable_reason,
)
from app.game.route_launch import (
    prepare_route_candidate,
    route_floor_label,
    route_launch_availability,
)
from app.game.overworld_route_settlement import RouteSettlementWorkflow
from app.game.route_run_policy import (
    FLOOR_FOUR_RUN,
    FLOOR_THREE_RUN,
    FLOOR_TWO_RUN,
    route_run_policy_for,
    standard_encounter_policy,
)
from app.runtime_contracts import is_overworld_ui
from app.game.overworld_story_discovery_workflow import (
    StoryDiscoveryWorkflow,
    UNHANDLED as _UNHANDLED_STORY_DISCOVERY,
)
from app.game.story_state import KnowledgeStatus
from app.game.character_stories import (
    M8_AZH_ARCHIVE_MEMORY_ID,
    M8_RELIQUARY_ECHO_SCENE_ID,
    available_m8_story_scene_ids,
)
from app.persistence.save_port_contract import (
    SaveLoadStatus,
    SavePortError,
    is_save_port,
)
from app.iteration import first_or_none
from app.player.player_state import PlayerState
from app.commands.battle import (
    BattleInput,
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
from app.commands.overworld import (
    OverworldAction,
    OverworldInput,
    ChooseAdvancementEquip,
    ChooseAdvancementPurchase,
    ChooseActivePair,
    ChooseDestination,
    ChooseRegion,
    ChooseDiscoverySearcher,
    ChooseDiscoveryTarget,
    ChooseExpeditionPlan,
    ChooseExpeditionReport,
    ChooseCompanion,
    ChooseFloorTwoBossHelper,
    ChooseCharacterTarget,
    ChooseMerchantCraftComponent,
    ChooseMerchantDismantle,
    ChooseMerchantImprove,
    ChooseMerchantTarget,
    ChooseMerchantTierV,
    ChooseEquipmentAction,
    ChooseEquipmentConfirmation,
    ChooseEquipmentInstance,
    ChooseBlacksmithInstallComponent,
    ChooseHubBuyback,
    ChooseHubSupplyAction,
    ChooseAlchemyRecipe,
    ChooseWeaponTarget,
    ChooseOverworldAction,
    ChooseOverworldHealingTarget,
    ChooseOverworldItem,
    ChoosePermanentStatIncrease,
)
from app.presentation.overworld_models import (
    EquipmentConfirmationView,
    OverworldAvailabilityReason,
    OverworldScreen,
    OverworldView,
    RespecPreviewView,
    StatRowView,
)
from app.presentation.battle_models import BattleView, InteractionPhase


class OverworldSessionResult(StrEnum):
    QUIT = "quit"
    SELECT_DRIFTER = "select_drifter"


SessionView: TypeAlias = Union[OverworldView, BattleView, OverworldSessionResult]
SessionInput: TypeAlias = Union[OverworldInput, BattleInput]

_next_presentation_session = 0


_BATTLE_INPUT_TYPES = (
    ChooseAction,
    ChooseMove,
    ChooseTarget,
    ChooseInventoryItem,
    ChooseInventoryCommand,
    ChooseInventoryCompanion,
    ChooseHealingTarget,
    ConfirmInventoryUse,
    GoBack,
)
_OVERWORLD_INPUT_TYPES = (
    ChooseOverworldAction, ChooseOverworldItem, ChooseOverworldHealingTarget,
    ChoosePermanentStatIncrease, ChooseAdvancementPurchase, ChooseAdvancementEquip,
    ChooseCompanion, ChooseFloorTwoBossHelper, ChooseActivePair, ChooseRegion,
    ChooseDestination, ChooseDiscoverySearcher, ChooseDiscoveryTarget,
    ChooseExpeditionPlan, ChooseExpeditionReport, ChooseCharacterTarget,
    ChooseMerchantTarget, ChooseHubSupplyAction, ChooseHubBuyback,
    ChooseBlacksmithInstallComponent, ChooseAlchemyRecipe, ChooseMerchantImprove,
    ChooseMerchantDismantle, ChooseMerchantCraftComponent, ChooseMerchantTierV,
    ChooseWeaponTarget, ChooseEquipmentInstance, ChooseEquipmentAction,
    ChooseEquipmentConfirmation,
)
_UNHANDLED_ACTION = object()
_PENDING_ROUTE_SETTLEMENT_NOTICE = (
    "Finalize the pending route settlement before continuing."
)


def _replace_instance_attributes(existing, updated):
    if type(existing) is not type(updated):
        raise TypeError("cannot replace state across different types")
    updated_attributes = updated.__dict__
    for name in tuple(existing.__dict__):
        if name not in updated_attributes:
            delattr(existing, name)
    for name, value in updated_attributes.items():
        setattr(existing, name, value)


def _is_weapon_material(item_id):
    try:
        get_material_spec(item_id)
    except ValueError:
        return False
    return True


class OverworldSession:
    FLOOR_ONE_WARNING = (
        "Death means returning to the Hub. All unsecured XP, gold, and items "
        "are lost. No retry, rewind, or continue."
    )
    DEFEAT_ADVENTURE_TEXT = (
        "The encounter drove you back. Your footing is restored; retry when ready."
    )

    def __init__(
        self,
        game_state,
        *,
        battle_factory,
        enemy_factory,
        ui=None,
        battle_ui_factory=None,
        presenter=None,
        save_port=None,
        run_event_rng=None,
        now_factory=None,
        capture_opening_results=False,
    ):
        if not isinstance(game_state, GameState):
            raise TypeError("game_state must be a GameState")
        if ui is not None and not is_overworld_ui(ui):
            raise TypeError("ui must satisfy OverworldUI")
        for name, value in (
            ("battle_factory", battle_factory),
            ("enemy_factory", enemy_factory),
        ):
            if not callable(value):
                raise TypeError(f"{name} must be callable")
        if battle_ui_factory is not None and not callable(battle_ui_factory):
            raise TypeError("battle_ui_factory must be callable")
        from app.presentation.overworld_presenter import OverworldPresenter

        if presenter is None:
            presenter = OverworldPresenter()
        if not isinstance(presenter, OverworldPresenter):
            raise TypeError("presenter must be an OverworldPresenter")
        if save_port is not None and not is_save_port(save_port):
            raise TypeError("save_port must satisfy SavePort")
        if run_event_rng is not None and not callable(
            getattr(run_event_rng, "randint", None)
        ):
            raise TypeError("run_event_rng must provide randint")
        if now_factory is not None and not callable(now_factory):
            raise TypeError("now_factory must be callable")
        if not isinstance(capture_opening_results, bool):
            raise TypeError("capture_opening_results must be a boolean")

        global _next_presentation_session
        _next_presentation_session += 1
        self._presentation_session = _next_presentation_session
        self._presentation_revision = 0
        self._game_state = game_state
        self._ui = ui
        self._battle_factory = battle_factory
        self._enemy_factory = enemy_factory
        self._battle_ui_factory = battle_ui_factory
        self._presenter = presenter
        self._save_port = save_port
        self._run_event_rng = run_event_rng
        self._now_factory = now_factory
        if capture_opening_results:
            self._capture_opening_results = True
        self._screen = self._initial_screen(game_state)
        self._selected_item_key = None
        self._selected_character_target_id = None
        self._selected_merchant_target_id = None
        self._selected_weapon_target_id = None
        self._respec_preview = None
        self._respec_target_id = None
        self._equipment_workflow = None
        self._hub_workflow = None
        self._adventure_text = None
        self._notice = None
        self._quit_return_screen = None
        self._rest_return_screen = None
        self._story_discovery_workflow = StoryDiscoveryWorkflow()
        self._expedition_outing_floor_id = None
        self._expedition_pending = None
        self._selected_region_id = None
        self._active_battle = None
        self._active_battle_context = None
        self._battle_settlement_pending = False
        self._last_presented_view = None

    @property
    def game_state(self):
        return self._game_state

    @property
    def active_battle(self):
        return self._active_battle

    @property
    def presentation_state_token(self):
        return "{}:{}".format(self._presentation_session, self._presentation_revision)

    def _publish_game_state(self, state):
        self._game_state = state
        self._presentation_revision += 1

    def _get_equipment_workflow(self):
        if self._equipment_workflow is None:
            from app.game.overworld_equipment_workflow import EquipmentWorkflow

            self._equipment_workflow = EquipmentWorkflow()
            if self._selected_character_target_id is not None:
                self._equipment_workflow.select_target(
                    self._selected_character_target_id
                )
        return self._equipment_workflow

    def _get_hub_workflow(self):
        if self._hub_workflow is None:
            from app.game.overworld_hub_workflow import HubWorkflow

            self._hub_workflow = HubWorkflow()
        return self._hub_workflow

    def current_view(self) -> SessionView:
        if self._active_battle is not None:
            view = self._active_battle.current_view()
            if self._battle_settlement_pending:
                view = view.with_settlement_pending()
            return self._with_expedition_status(view)
        return self._build_view()

    def route_availability(self, route_id, *, destination_id=None):
        """Query route eligibility independently of the active screen."""
        if self._active_battle is not None:
            return "An encounter is already active."
        if self._battle_settlement_pending:
            return "Finalize the completed encounter before continuing."
        pending = self._pending_route_settlement()
        if pending is not None:
            return _PENDING_ROUTE_SETTLEMENT_NOTICE
        return route_launch_availability(
            self.game_state,
            route_id,
            destination_id=destination_id,
        )

    def encounter_availability(self, *, expected_phase=None):
        """Query whether the current authored encounter may be entered or retried."""
        game_state = self.game_state
        party_state = game_state.party_state
        overworld = game_state.overworld_state
        if self._active_battle is not None:
            return "An encounter is already active."
        node = get_route_node_spec(overworld.current_route_node_id)
        if node.kind not in {RouteNodeKind.COMBAT, RouteNodeKind.BOSS} or node.encounter_id is None:
            return "No encounter is available here."
        if (
            game_state.floor_two_boss_settlement_pending
            or game_state.floor_three_boss_settlement_pending
            or game_state.floor_four_boss_settlement_pending
            or game_state.floor_five_approach_settlement_pending
            or game_state.floor_five_reunion_settlement_pending
        ):
            return "Finalize the pending route settlement before entering another encounter."
        if self._battle_settlement_pending:
            return "Finalize the completed encounter before entering another encounter."
        if (
            overworld.active_route_id == "floor_two"
            and node.kind is RouteNodeKind.BOSS
            and party_state.floor_two_boss_helper_id is None
        ):
            return "Choose D3 or D4 at the Pre-Boss Rest before entering this boss."
        phase = overworld.current_contextual_route_phase
        if expected_phase is not None:
            expected_phase = ContextualRoutePhase(expected_phase)
            if phase is not expected_phase:
                return "The encounter is not available in the current route phase."
        if (
            phase is not ContextualRoutePhase.ENTER_ENCOUNTER
            and phase is not ContextualRoutePhase.RETRY
        ):
            return "The encounter is not available in the current route phase."
        return None

    def rest_availability(self, *, operation):
        """Query a Rest operation from route state, not presentation navigation."""
        game_state = self.game_state
        party_state = game_state.party_state
        policy = route_run_policy_for(game_state.overworld_state.active_route_id)
        if operation not in ("recover", "continue", "extract"):
            raise ValueError("unsupported Rest operation")
        overworld = game_state.overworld_state
        node = get_route_node_spec(overworld.current_route_node_id)
        if (
            node.kind is not RouteNodeKind.REST
            or not any(
                route_node.node_id == node.node_id
                for route_node in get_route_spec(overworld.active_route_id).nodes
            )
            or node.node_id in overworld._resolved_rest_node_ids
        ):
            return "That Rest is not available."
        if (
            self._active_battle is not None
            or self._battle_settlement_pending
            or game_state.floor_two_boss_settlement_pending
            or game_state.floor_three_boss_settlement_pending
            or game_state.floor_four_boss_settlement_pending
            or game_state.floor_five_approach_settlement_pending
            or game_state.floor_five_reunion_settlement_pending
        ):
            return "That Rest is not available."
        surface_rest = (
            overworld.active_route_id == "surface"
            and party_state.phase is DungeonPhase.OUTSIDE
        )
        legacy_floor_one_run = (
            overworld.active_route_id == "floor_one"
            and party_state.phase is DungeonPhase.OUTING
            and party_state.active_run_route_id is None
        )
        active_route_run = (
            party_state.active_run_route_id == overworld.active_route_id
            or legacy_floor_one_run
        )
        if (
            operation in ("recover", "continue")
            and not (
                surface_rest
                or (
                    party_state.phase is DungeonPhase.OUTING
                    and active_route_run
                )
            )
        ):
            return "That Rest is not available."
        if (
            operation == "continue"
            and overworld.active_route_id == "floor_two"
            and node.node_id == "floor_two_pre_boss_rest"
            and party_state.floor_two_boss_helper_id is None
        ):
            return "Choose D3 or D4 at the Pre-Boss Rest before continuing."
        if operation == "extract" and (
            policy is None
            or not policy.supports_extraction
            or party_state.phase is not DungeonPhase.OUTING
            or not active_route_run
        ):
            return "Extraction is not available here."
        return None

    def enter_encounter(self):
        return self._enter_current_encounter(
            expected_phase=ContextualRoutePhase.ENTER_ENCOUNTER
        )

    def retry_encounter(self):
        return self._enter_current_encounter(
            expected_phase=ContextualRoutePhase.RETRY
        )

    def _enter_current_encounter(self, *, expected_phase):
        reason = self.encounter_availability(
            expected_phase=expected_phase
        )
        if reason is not None:
            self._notice = reason
            return self.current_view()
        self._presentation_revision += 1
        battle = self._create_active_battle(ui=None)
        if battle is None:
            return self.current_view()
        return self._initialize_active_battle_view(battle)

    def finalize_route_completion(self, route_id):
        """Explicitly retry the route-specific pending clear transaction."""
        if route_id == "floor_two":
            pending_field, finalize_name = (
                "floor_two_boss_settlement_pending",
                "_finalize_floor_two_boss_clear",
            )
            finalize_action = OverworldAction.FINALIZE_FLOOR_TWO_CLEAR
        elif route_id == "floor_three":
            pending_field, finalize_name = (
                "floor_three_boss_settlement_pending",
                "_finalize_floor_three_boss_clear",
            )
            finalize_action = OverworldAction.FINALIZE_FLOOR_THREE_CLEAR
        elif route_id == "floor_four":
            pending_field, finalize_name = (
                "floor_four_boss_settlement_pending",
                "_finalize_floor_four_boss_clear",
            )
            finalize_action = OverworldAction.FINALIZE_FLOOR_FOUR_CLEAR
        elif route_id == "floor_five_approach":
            pending_field, finalize_name = (
                "floor_five_approach_settlement_pending",
                "_finalize_floor_five_approach",
            )
            finalize_action = OverworldAction.FINALIZE_FLOOR_FIVE_APPROACH
        elif route_id == "floor_five_reunion":
            pending_field, finalize_name = (
                "floor_five_reunion_settlement_pending",
                "_finalize_floor_five_reunion",
            )
            finalize_action = OverworldAction.FINALIZE_FLOOR_FIVE_REUNION
        else:
            raise ValueError(f"route completion is unsupported: {route_id!r}")
        if self._active_battle is not None:
            self._notice = "An encounter is already active."
            return False
        if self._battle_settlement_pending:
            self._notice = "Finalize the completed encounter before continuing."
            return False
        pending = self._pending_route_settlement()
        if pending is not None and pending is not finalize_action:
            self._notice = _PENDING_ROUTE_SETTLEMENT_NOTICE
            return False
        if not getattr(self.game_state, pending_field):
            self._notice = "That option is not available."
            return False
        self._presentation_revision += 1
        return getattr(self, finalize_name)()

    def extract_from_rest(self):
        """Begin the existing partial-extraction flow from the current Rest."""
        reason = self.rest_availability(operation="extract")
        if reason is not None:
            self._notice = reason
            return False
        self._presentation_revision += 1
        if not self._persist_route_rest_fallback(extraction=True):
            return False
        policy = route_run_policy_for(self.game_state.overworld_state.active_route_id)
        if policy is None or not self.game_state.party_state.begin_route_extraction(
            policy,
            partial=True,
        ):
            self._notice = "Extraction is not available here."
            return False
        self._screen = OverworldScreen.EXTRACTION
        floor_number = route_floor_label(policy.route_id)
        self._adventure_text = (
            f"You extract from Floor {floor_number} early. Half of adjusted XP and gold "
            "are secured, and all run items are kept."
        )
        return True

    def settle_completed_battle(self):
        """Settle one resolved battle through its existing route transaction."""
        battle = self._active_battle
        if battle is None or not battle.is_complete:
            raise RuntimeError("there is no completed battle to settle")
        if self._battle_settlement_pending:
            raise RuntimeError("pending settlement requires explicit recovery")
        return self._attempt_battle_settlement(battle)

    def recover_battle_settlement(self):
        """Explicitly retry a retained completed battle after a save failure."""
        battle = self._active_battle
        if (
            battle is None
            or not battle.is_complete
            or not self._battle_settlement_pending
        ):
            raise RuntimeError("there is no pending battle settlement to recover")
        return self._attempt_battle_settlement(battle)

    def _attempt_battle_settlement(self, battle):
        self._presentation_revision += 1
        self._battle_settlement_pending = True
        self._finalize_active_battle()
        if self._active_battle is battle:
            return self._with_expedition_status(
                battle.current_view().with_settlement_pending()
            )
        self._battle_settlement_pending = False
        return self._build_view()

    def current_expedition_status_text(self):
        assignment = self.game_state.expedition_state.active_assignment
        if assignment is None:
            return None
        clock = self.current_expedition_clock_text()
        labels = {
            "floor_one": "Floor I",
            "floor_two": "Floor II",
            "floor_three": "Floor III",
            "floor_four": "Floor IV",
            "floor_five": "Floor V",
        }
        names = tuple(
            self.game_state.member_for_drifter_id(drifter_id).character.full_display_name
            for drifter_id in assignment["expedition_drifter_ids"]
        )
        return (
            f"Expedition: {assignment['category'].title()} at "
            f"{labels[assignment['destination_floor_id']]} | {clock} | "
            + " + ".join(names)
        )

    def current_expedition_clock_text(self):
        assignment = self.game_state.expedition_state.active_assignment
        if assignment is None:
            return None
        now = (
            self._now_factory()
            if self._now_factory is not None
            else _now_utc()
        )
        remaining = self.game_state.expedition_state.assignment_remaining_seconds(now)
        clock = (
            "complete; settles when the outing ends"
            if remaining == 0
            else f"{remaining // 60}:{remaining % 60:02d} remaining"
        )
        return clock

    def _with_expedition_status(self, view):
        if not isinstance(view, BattleView):
            return view
        status = self.current_expedition_status_text()
        if status is None:
            return view
        return view.with_expedition_status(status)

    def submit_overworld_action(self, session_input, expected_state):
        """Report admission of an offered action, not success of its transaction."""
        if not isinstance(session_input, ChooseOverworldAction):
            raise TypeError("expected an overworld action")
        if expected_state != self.presentation_state_token:
            return False, "stale_state", self.current_view()
        if self._active_battle is not None:
            return False, "battle_active", self.current_view()
        pending = self._pending_route_settlement()
        if pending is not None and session_input.action is not pending:
            return False, "settlement_pending", self.current_view()
        self._normalize_navigation_state()
        if expected_state != self.presentation_state_token:
            return False, "stale_state", self.current_view()
        view = self._build_view()
        if not self._overworld_action_available(view, session_input.action):
            return False, "not_offered", view
        return True, None, self.submit(session_input)

    def submit_overworld_command(self, session_input, expected_state):
        """Admit a revision-bound overworld input; domain handlers validate its operation."""
        if isinstance(session_input, ChooseOverworldAction):
            return self.submit_overworld_action(session_input, expected_state)
        if not isinstance(session_input, _OVERWORLD_INPUT_TYPES):
            raise TypeError("expected an overworld command")
        if expected_state != self.presentation_state_token:
            return False, "stale_state", self.current_view()
        if self._active_battle is not None:
            return False, "battle_active", self.current_view()
        if self._pending_route_settlement() is not None:
            return False, "settlement_pending", self.current_view()
        self._normalize_navigation_state()
        if expected_state != self.presentation_state_token:
            return False, "stale_state", self.current_view()
        return True, None, self.submit(session_input)

    def submit(self, session_input: SessionInput):
        self._presentation_revision += 1
        if self._active_battle is not None:
            battle = self._active_battle
            current_view = battle.current_view()
            if battle.is_complete:
                if self._battle_settlement_pending:
                    return self._with_expedition_status(
                        current_view.with_settlement_pending()
                    )
                self.settle_completed_battle()
                return self._completed_battle_view(battle)
            if not isinstance(session_input, _BATTLE_INPUT_TYPES):
                return self._with_expedition_status(current_view)
            view = battle.submit(session_input)
            if battle.is_complete:
                if not self._battle_settlement_pending:
                    self.settle_completed_battle()
                return self._completed_battle_view(battle)
            return self._with_expedition_status(view)

        pending = self._pending_route_settlement()
        if pending is not None and not (
            isinstance(session_input, ChooseOverworldAction)
            and session_input.action is pending
        ):
            self._notice = _PENDING_ROUTE_SETTLEMENT_NOTICE
            return self._build_view()

        self._normalize_navigation_state()
        view = self._build_view()
        if isinstance(session_input, _BATTLE_INPUT_TYPES):
            return view
        if isinstance(
            session_input,
            (ChooseHubSupplyAction, ChooseHubBuyback, ChooseAlchemyRecipe),
        ):
            self._perform_hub_economy_action(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChoosePermanentStatIncrease):
            self._increase_permanent_stat(view, session_input)
            if self._stale_enabled_stat_input(view, session_input):
                self._notice = "That stat is not available."
            return self._build_view()
        if isinstance(
            session_input,
            (ChooseAdvancementPurchase, ChooseAdvancementEquip),
        ):
            self._perform_advancement_action(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseOverworldItem):
            self._select_item(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseOverworldHealingTarget):
            self._use_overworld_healing_potion(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseCompanion):
            self._select_companion(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseFloorTwoBossHelper):
            self._select_floor_two_boss_helper(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseActivePair):
            self._select_active_pair(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseRegion):
            self._select_region(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseDestination):
            self._select_destination(view, session_input)
            return self.current_view()
        if isinstance(session_input, ChooseDiscoverySearcher):
            self._select_discovery_searcher(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseDiscoveryTarget):
            self._select_discovery_target(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseExpeditionPlan):
            self._select_expedition_plan(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseExpeditionReport):
            self._claim_expedition_report(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseCharacterTarget):
            self._select_character_target(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseMerchantTarget):
            self._select_merchant_target(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseWeaponTarget):
            self._select_weapon_target(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseEquipmentInstance):
            self._select_equipment_instance(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseEquipmentAction):
            self._perform_equipment_action(view, session_input)
            return self._build_view()
        if isinstance(session_input, ChooseEquipmentConfirmation):
            self._confirm_equipment_action(view, session_input)
            return self._build_view()
        if isinstance(
            session_input,
            (
                ChooseMerchantImprove,
                ChooseMerchantDismantle,
                ChooseMerchantCraftComponent,
                ChooseMerchantTierV,
                ChooseBlacksmithInstallComponent,
            ),
        ):
            self._perform_merchant_action(view, session_input)
            return self._build_view()
        if not isinstance(session_input, ChooseOverworldAction):
            self._notice = "That option is not available."
            return self._build_view()
        if not self._overworld_action_available(view, session_input.action):
            disabled_option = first_or_none(
                option
                for option in view.options
                if option.action is session_input.action and not option.enabled
            )
            if (
                disabled_option is not None
                and disabled_option.disabled_reason
                is OverworldAvailabilityReason.FLOOR_TWO_REPLAY_REQUIRES_AVAILABLE_HELPER
            ):
                self._notice = (
                    "Choose an active pair that leaves D3 or D4 available "
                    "for the Floor II boss."
                )
            elif (
                disabled_option is not None
                and disabled_option.disabled_reason
                is OverworldAvailabilityReason.FLOOR_THREE_REQUIRES_FULL_ROSTER
            ):
                self._notice = (
                    "Recruit D3 and D4 before starting Floor 3."
                )
            else:
                self._notice = (
                    "That Rest is not available."
                    if session_input.action
                    in {OverworldAction.REST, OverworldAction.SKIP_REST}
                    and (
                        view.screen is OverworldScreen.REST
                        or getattr(self._last_presented_view, "screen", None)
                        is OverworldScreen.REST
                    )
                    else "That option is not available."
                )
            return self._build_view()
        if session_input.action in {
            OverworldAction.ENTER_ENCOUNTER,
            OverworldAction.RETRY,
        }:
            operation = (
                self.retry_encounter
                if session_input.action is OverworldAction.RETRY
                else self.enter_encounter
            )
            return operation()
        if session_input.action is OverworldAction.READY:
            party_state = self.game_state.party_state
            party_members = self.game_state.active_party_members
            self._select_party_target(party_members[0])
            checkpoints = tuple(
                member.create_battle_checkpoint() for member in party_members
            )
            if not party_state.begin_outing():
                self._notice = "Your party is not ready to set out."
                return self._build_view()
            try:
                battle = self._create_active_battle(ui=None, tutorial=True)
            except Exception:
                for member, checkpoint in zip(party_members, checkpoints):
                    member.restore_battle_checkpoint(checkpoint)
                party_state.cancel_outing_start()
                raise
            if battle is None:
                for member, checkpoint in zip(party_members, checkpoints):
                    member.restore_battle_checkpoint(checkpoint)
                self._active_battle_context = None
                party_state.cancel_outing_start()
                return self._build_view()
            return self._initialize_active_battle_view(battle)
        result = self._dispatch(session_input.action)
        if result is OverworldSessionResult.QUIT:
            return result
        if isinstance(result, BattleView):
            return self._with_expedition_status(result)
        return self._build_view()

    def run(self):
        if self._ui is None:
            raise RuntimeError("run() requires an overworld UI")
        if self._battle_ui_factory is None:
            raise RuntimeError("run() requires a battle UI factory")

        view = self.current_view()
        battle_ui = None
        while True:
            if isinstance(view, BattleView):
                if battle_ui is None:
                    battle_ui = self._battle_ui_factory()
                battle_ui.render(view)
                if view.interaction_phase is InteractionPhase.COMPLETE:
                    if self._active_battle is None:
                        view = self.current_view()
                    elif view.settlement_pending:
                        if not battle_ui.read_settlement_recovery(view):
                            return OverworldSessionResult.QUIT
                        view = self.recover_battle_settlement()
                    else:
                        self.settle_completed_battle()
                        view = self.current_view()
                    battle_ui = None
                    continue
                battle_input = battle_ui.read_input(view)
                view = self.submit(battle_input)
                if view is OverworldSessionResult.SELECT_DRIFTER:
                    return view
                continue

            battle_ui = None
            self._last_presented_view = view
            self._ui.render(view)
            overworld_input = self._ui.read_input(view)
            result = self.submit(overworld_input)
            if result in {
                OverworldSessionResult.QUIT,
                OverworldSessionResult.SELECT_DRIFTER,
            }:
                return result
            if isinstance(result, (OverworldView, BattleView)):
                view = result
            else:
                view = self.current_view()

    def _stale_enabled_stat_input(self, current_view, session_input):
        previous_view = self._last_presented_view
        if (
            previous_view is None
            or previous_view.screen is not OverworldScreen.SKILLS
            or previous_view.skills is None
            or current_view.skills is None
        ):
            return False
        previous_row = first_or_none(
            row
            for row in previous_view.skills.stats
            if row.stat_name == session_input.stat_name
        )
        current_row = first_or_none(
            row
            for row in current_view.skills.stats
            if row.stat_name == session_input.stat_name
        )
        return bool(
            previous_row
            and previous_row.increase_enabled
            and current_row
            and not current_row.increase_enabled
        )

    def _stale_load_was_offered(self, action):
        if action is not OverworldAction.LOAD:
            return False
        previous_view = self._last_presented_view
        return bool(
            previous_view
            and previous_view.screen is OverworldScreen.OPTIONS
            and self._action_is_offered(previous_view, action)
        )

    def _overworld_action_available(self, view, action):
        return self._action_is_offered(view, action) or self._stale_load_was_offered(action)

    def _build_view(self):
        return self._presenter.build(
            self.game_state,
            screen=self._screen,
            selected_item_key=self._selected_item_key,
            selected_character_target_id=(
                self._equipment_workflow.selected_target_id
                if self._equipment_workflow is not None
                and self._screen in {
                    OverworldScreen.EQUIPMENT,
                    OverworldScreen.BLACKSMITH,
                    OverworldScreen.ENCHANTER,
                }
                else self._selected_character_target_id
            ),
            selected_merchant_target_id=(
                self._selected_merchant_target_id
                or self._selected_character_target_id
            ),
            selected_weapon_target_id=(
                self._selected_weapon_target_id
                or self._selected_character_target_id
            ),
            adventure_text=self._adventure_text,
            notice=self._notice,
            save_available=self._save_available(),
            load_available=self._load_available(),
            respec_available=(
                self._screen is OverworldScreen.SKILLS
                and self.game_state.party_state.phase is DungeonPhase.HUB
            ),
            respec_preview=self._respec_preview,
            selected_equipment_instance_id=(
                None
                if self._equipment_workflow is None
                else self._equipment_workflow.selected_instance_id
            ),
            equipment_confirmation=self._equipment_confirmation_view(),
            discovery_source_id=self._story_discovery_workflow.discovery_source_id,
            discovery_target_id=self._story_discovery_workflow.discovery_target_id,
            expedition_outing_floor_id=self._expedition_outing_floor_id,
            expedition_pending=self._expedition_pending,
            selected_region_id=self._selected_region_id,
            story_scene_id=self._story_discovery_workflow.story_scene_id,
            now=(self._now_factory() if self._now_factory is not None else None),
        )

    def _initialize_active_battle_view(self, battle):
        view = battle.initialize()
        if battle.is_complete:
            if not self._battle_settlement_pending:
                self.settle_completed_battle()
            return self._completed_battle_view(battle)
        return self._with_expedition_status(view)

    def _completed_battle_view(self, battle):
        view = battle.current_view()
        if self._active_battle is battle and self._battle_settlement_pending:
            view = view.with_settlement_pending()
        return self._with_expedition_status(view)

    def _normalize_navigation_state(self):
        if (
            self._screen is OverworldScreen.COMPANION_SELECTION
            and available_recruitment_event(self.game_state) is None
        ):
            self._presentation_revision += 1
            self._screen = OverworldScreen.HUB
            self._adventure_text = None
            return True
        return False

    def _select_expedition_plan(self, view, session_input):
        if view.screen is not OverworldScreen.EXPEDITION_SETUP:
            self._notice = "That expedition choice is not available."
            return
        choice = first_or_none(
            item
            for item in view.expedition_choices
            if item.destination_floor_id == session_input.destination_floor_id
            and item.category == session_input.category
        )
        if choice is None or not choice.enabled:
            self._notice = (
                choice.disabled_reason
                if choice is not None
                else "That expedition choice is not available."
            )
            return
        self._expedition_pending = {
            "destination_floor_id": choice.destination_floor_id,
            "category": choice.category,
        }
        self._screen = OverworldScreen.EXPEDITION_CONFIRMATION
        self._notice = None

    def _claim_expedition_report(self, view, session_input):
        if view.screen is not OverworldScreen.EXPEDITIONS:
            self._notice = "That expedition report is not available."
            return
        report = first_or_none(
            item
            for item in view.expedition_reports
            if item.report_id == session_input.report_id
        )
        if report is None:
            self._notice = "That expedition report is not available."
            return
        if report.claimed:
            self._notice = "That expedition report was already claimed."
            return
        from app.game.expeditions import ExpeditionClaimStatus, ExpeditionService

        options = (
            {}
            if self._now_factory is None
            else {"now_factory": self._now_factory}
        )
        result = ExpeditionService(
            self._save_port_instance(),
            **options,
        ).claim_report(
            self.game_state,
            session_input.report_id,
            confirmed=True,
        )
        if result.status is ExpeditionClaimStatus.CLAIMED:
            self._publish_game_state(result.game_state)
            self._notice = "Expedition report claimed."
        elif result.status is ExpeditionClaimStatus.SAVE_FAILED:
            self._notice = "The report could not be saved. Nothing changed."
        elif result.status is ExpeditionClaimStatus.ALREADY_CLAIMED:
            self._notice = "That expedition report was already claimed."
        else:
            self._notice = "That expedition report is no longer available."

    def _confirm_expedition_launch(self):
        from app.game.expeditions import ExpeditionLaunchStatus, ExpeditionService

        if self._expedition_pending is None or self._expedition_outing_floor_id is None:
            self._notice = "That expedition launch is not available."
            return None
        options = (
            {}
            if self._now_factory is None
            else {"now_factory": self._now_factory}
        )
        result = ExpeditionService(
            self._save_port_instance(),
            **options,
        ).launch(
            self.game_state,
            outing_floor_id=self._expedition_outing_floor_id,
            destination_floor_id=self._expedition_pending["destination_floor_id"],
            category=self._expedition_pending["category"],
            confirmed=True,
        )
        if result.status is not ExpeditionLaunchStatus.LAUNCHED:
            self._notice = (
                result.reason
                or {
                    ExpeditionLaunchStatus.INSUFFICIENT_ENERGY:
                    "You need 10 energy to launch an assignment.",
                    ExpeditionLaunchStatus.SAVE_FAILED:
                    "The assignment could not be saved. Nothing changed.",
                    ExpeditionLaunchStatus.FLOOR_THREE_BLOCKED:
                    "An assignment cannot accompany a Floor III outing.",
                }.get(result.status, "That expedition launch is not available.")
            )
            return None
        self._publish_game_state(result.game_state)
        self._expedition_pending = None
        self._expedition_outing_floor_id = None
        self._screen = OverworldScreen.MAIN
        self._adventure_text = "Your party sets out; the expedition runs passively."
        battle = self._create_active_battle(ui=None)
        if battle is None:
            self._notice = "Your assignment is active. Enter the encounter when ready."
            return None
        return self._initialize_active_battle_view(battle)

    def _equipment_confirmation_view(self):
        if self._equipment_workflow is None:
            return None
        return self._equipment_workflow.confirmation_view(self._screen)

    def _save_available(self):
        if self.game_state.overworld_state.active_route_id == "floor_one":
            overworld = self.game_state.overworld_state
            return bool(
                self._screen is OverworldScreen.REST
                and self.game_state.party_state.phase is DungeonPhase.OUTING
                and get_route_node_spec(
                    overworld.current_route_node_id
                ).kind
                is RouteNodeKind.REST
                and overworld.current_route_node_id
                not in overworld.resolved_rest_node_ids
            )
        return self._screen in {
            OverworldScreen.OPTIONS,
            OverworldScreen.REST,
        }

    def _load_available(self):
        if self._screen is not OverworldScreen.OPTIONS:
            return False
        try:
            return self._save_port_instance().inspect().status is SaveLoadStatus.VALID
        except SavePortError:
            return False

    def _save_port_instance(self):
        if self._save_port is None:
            from app.persistence.bootstrap import build_default_save_port

            self._save_port = build_default_save_port()
        return self._save_port

    def _select_item(self, view, overworld_input):
        if view.screen is not OverworldScreen.ITEMS or view.inventory is None:
            self._notice = "That item is not available."
            return
        if not any(
            item.selection_key == overworld_input.selection_key
            for item in view.inventory.items
        ):
            self._notice = "That item is not available."
            return
        self._selected_item_key = overworld_input.selection_key
        self._notice = None

    def _perform_advancement_action(self, view, session_input):
        skills = view.skills
        if (
            view.screen is not OverworldScreen.SKILLS
            or skills is None
            or skills.selected_target_id != session_input.drifter_id
        ):
            self._notice = "That skill is not available for the selected Drifter."
            return
        if isinstance(session_input, ChooseAdvancementPurchase):
            from app.game.character_operations import purchase_character_skill

            try:
                purchased = purchase_character_skill(
                    self.game_state,
                    session_input.drifter_id,
                    session_input.skill_id,
                )
            except (TypeError, ValueError):
                self._notice = "That skill is not available."
                return
            self._notice = (
                f"{purchased.name} learned for {purchased.gp_cost} Growth Points."
            )
            return

        from app.game.character_operations import equip_character_move

        try:
            equip_character_move(
                self.game_state,
                session_input.drifter_id,
                session_input.move_id,
                slot=session_input.slot,
            )
        except (TypeError, ValueError):
            self._notice = "That move cannot be equipped in this slot."
            return
        self._notice = f"Loadout slot {session_input.slot + 1} updated."

    def _use_overworld_healing_potion(self, view, session_input):
        item_id = (
            self._selected_item_key.split(":", 1)[1]
            if isinstance(self._selected_item_key, str)
            and self._selected_item_key.startswith("carried-item:")
            else None
        )
        if (
            view.screen is not OverworldScreen.HEALING_TARGETS
            or item_id not in {"healing_potion", "mana_potion"}
        ):
            self._notice = "That supply target is not available."
            return
        from app.game.inventory_operations import use_carried_consumable

        result = use_carried_consumable(
            self.game_state,
            item_id,
            session_input.drifter_id,
        )
        if not result[0]:
            self._notice = "That potion is no longer available."
            return
        target = self.game_state.member_for_drifter_id(session_input.drifter_id)
        restored = result[3]
        self._screen = OverworldScreen.ITEMS
        if self.game_state.party_state.carried_items.get(item_id, 0):
            self._selected_item_key = f"carried-item:{item_id}"
        else:
            self._selected_item_key = None
        resource_name = "HP" if item_id == "healing_potion" else "Mana"
        item_name = "Healing Potion" if item_id == "healing_potion" else "Mana Potion"
        self._notice = f"{item_name} restored {restored} {resource_name} to {target.character.full_display_name}."

    def _select_companion(self, view, session_input):
        if view.screen is not OverworldScreen.COMPANION_SELECTION:
            self._notice = "That Drifter is not available."
            return
        offer = recruitment_offer(self.game_state)
        if offer is None:
            self._screen = OverworldScreen.HUB
            self._adventure_text = None
            self._notice = "That Drifter is not available."
            return
        save_port = (
            self._save_port_instance()
            if offer[0] == "floor_two_hub_recruitment"
            or offer[0] == "floor_two_d3_recruitment"
            else None
        )
        status, result_state, event, result_drifter_id = recruit_drifter(
            self.game_state,
            session_input.event_id,
            session_input.drifter_id,
            save_port=save_port,
        )
        if status == "unavailable":
            self._notice = "That Drifter is not available."
            return
        if status == "insufficient_gold":
            self._notice = (
                f"You need {event.cost} shared gold to recruit a Drifter."
            )
            return
        if status == "save_failed":
            self._notice = "The recruitment could not be saved. Nothing changed."
            return

        profile = get_drifter_spec(result_drifter_id)
        self._publish_game_state(result_state)
        if event.event_id == "floor_two_hub_recruitment":
            self._screen = OverworldScreen.HUB
            self._adventure_text = (
                f"{profile.display_name} joins the roster at Level 1. "
                "Your active party remains unchanged."
            )
        elif event.route_id == "floor_two":
            self._screen = OverworldScreen.REST
            self._rest_return_screen = None
            self._adventure_text = (
                f"{profile.display_name} joins the roster at Midway Rest. "
                "Your active party remains unchanged."
            )
        else:
            self._screen = OverworldScreen.PARTY_READY
            lead_name = self.game_state.player_state.character.full_display_name
            self._adventure_text = (
                f"{profile.display_name} joins {lead_name}. "
                "Your party is ready to set out."
            )
        self._notice = None

    def _select_floor_two_boss_helper(self, view, session_input):
        if (
            view.screen is not OverworldScreen.FLOOR_TWO_HELPER_SELECTION
            or not any(
                choice.drifter_id == session_input.drifter_id
                for choice in view.temporary_helper_choices
            )
        ):
            self._notice = "That temporary helper is not available."
            return
        candidate = self.game_state.clone()
        node_id = candidate.overworld_state.current_route_node_id
        try:
            if not candidate.party_state.select_floor_two_boss_helper(
                session_input.drifter_id,
                node_id=node_id,
            ):
                self._notice = "A Floor II boss helper has already been selected."
                return
            result = self._save_port_instance().save(candidate)
        except (OSError, SavePortError, TypeError, ValueError):
            result = None
        if result is None or result.status is not SaveLoadStatus.SAVED:
            self._notice = "The helper choice could not be saved. Nothing changed."
            return
        self._publish_game_state(candidate)
        self._screen = (
            OverworldScreen.REST
            if node_id == "floor_two_pre_boss_rest"
            else OverworldScreen.MAIN
        )
        self._adventure_text = None
        self._notice = None

    def _select_active_pair(self, view, session_input):
        if view.screen is not OverworldScreen.PARTY_SELECTION:
            self._notice = "That party is not available."
            return
        try:
            select_active_party(self.game_state, session_input.drifter_ids)
        except (TypeError, ValueError):
            self._notice = "That party is not available."
            return
        self._select_party_target(
            self.game_state.member_for_drifter_id(session_input.drifter_ids[0])
        )
        self._screen = OverworldScreen.HUB
        self._adventure_text = None
        self._notice = None

    def _select_region(self, view, session_input):
        if view.screen is not OverworldScreen.REGION_PORTAL:
            self._notice = "That region is not available."
            return
        choice = first_or_none(
            region
            for region in view.region_choices
            if region.region_id == session_input.region_id
        )
        if choice is None:
            self._notice = "That region is not available."
            return
        if not choice.selectable:
            self._notice = choice.message or "That region is not available yet."
            return
        if self.game_state.party_state.phase not in {
            DungeonPhase.HUB,
            DungeonPhase.PARTY_READY,
        }:
            self._notice = "Choose a region from the Hub."
            return
        self._selected_region_id = choice.region_id
        self._screen = OverworldScreen.REGION_DESTINATIONS
        self._adventure_text = None
        self._notice = None

    def _select_destination(self, view, session_input):
        if (
            view.screen is not OverworldScreen.REGION_DESTINATIONS
            or self.game_state.party_state.phase
            not in {DungeonPhase.HUB, DungeonPhase.PARTY_READY}
        ):
            self._notice = "That destination is not available."
            return
        choice = first_or_none(
            destination
            for destination in view.destination_choices
            if destination.destination_id == session_input.destination_id
        )
        if choice is None:
            self._notice = "That destination is not available."
            return
        if not choice.enabled:
            self._notice = choice.disabled_reason or "That destination is not available yet."
            return
        if choice.destination_id == "floor_one":
            self._selected_region_id = None
            self._screen = OverworldScreen.FLOOR_ONE_WARNING
            self._adventure_text = self.FLOOR_ONE_WARNING
            self._notice = None
            return
        route_selection = {
            "floor_two": ("floor_two", None),
            "floor_three": ("floor_three", None),
            "drowned_reliquary": ("floor_four", "drowned_reliquary"),
            "ashen_vault": ("floor_five_approach", "ashen_vault"),
        }.get(choice.destination_id)
        if route_selection is None:
            self._notice = "This destination is not available yet."
            return
        self._selected_region_id = None
        self.launch_route(
            route_selection[0],
            destination_id=route_selection[1],
        )

    def _resolve_drowned_reliquary_briefing(self):
        if not is_drowned_reliquary_briefing_available(self.game_state):
            self._notice = "The Drowned Reliquary briefing is not available."
            return
        candidate = self.game_state.clone()
        candidate.story_state.complete_event(M8_DROWNED_BRIEFING_EVENT_ID)
        candidate.story_state.reveal_knowledge_fact(
            "m8_fact_drowned_reliquary",
            KnowledgeStatus.RUMORED,
        )
        try:
            result = self._save_port_instance().save(candidate)
        except (OSError, SavePortError, TypeError, ValueError):
            result = None
        if result is None or result.status is not SaveLoadStatus.SAVED:
            self._notice = "The briefing could not be saved. Nothing changed."
            return
        self._publish_saved_candidate(self.game_state, candidate)
        self._selected_region_id = None
        self._screen = OverworldScreen.HUB
        self._adventure_text = (
            "D3 and D4 share a warning about the Drowned Reliquary. "
            "Its location is now rumored."
        )
        self._notice = None

    def _select_party_target(self, member):
        drifter_id = member.character.profile.drifter_id
        self._selected_character_target_id = drifter_id
        self._selected_merchant_target_id = drifter_id
        self._selected_weapon_target_id = drifter_id

    def _select_merchant_target(self, view, session_input):
        if (
            view.screen is not OverworldScreen.BLACKSMITH
            or not can_manage_equipment_target(
                self.game_state, session_input.drifter_id
            )
        ):
            self._notice = "That Drifter is not available."
            return
        self._selected_merchant_target_id = session_input.drifter_id
        self._selected_character_target_id = session_input.drifter_id
        self._selected_weapon_target_id = session_input.drifter_id
        self._get_equipment_workflow().select_target(session_input.drifter_id)
        self._notice = None

    def _select_weapon_target(self, view, session_input):
        weapon = view.weapon
        if view.screen is not OverworldScreen.WEAPON or weapon is None:
            self._notice = "That Drifter is not available."
            return
        if not any(
            target.drifter_id == session_input.drifter_id
            for target in weapon.targets
        ):
            self._notice = "That Drifter is not available."
            return
        self._selected_weapon_target_id = session_input.drifter_id
        self._selected_character_target_id = session_input.drifter_id
        self._selected_merchant_target_id = session_input.drifter_id
        self._notice = None

    def _select_character_target(self, view, session_input):
        targets = None
        if view.screen is OverworldScreen.CHARACTER and view.character is not None:
            targets = view.character.targets
        elif view.screen is OverworldScreen.SKILLS and view.skills is not None:
            targets = view.skills.targets
        elif view.screen in {
            OverworldScreen.EQUIPMENT,
            OverworldScreen.BLACKSMITH,
            OverworldScreen.ENCHANTER,
        }:
            if not can_manage_equipment_target(
                self.game_state, session_input.drifter_id
            ):
                self._notice = "That Drifter is not available."
                return
            targets = ()
        if targets is None or (
            view.screen not in {
                OverworldScreen.EQUIPMENT,
                OverworldScreen.BLACKSMITH,
                OverworldScreen.ENCHANTER,
            }
            and not any(
                target.drifter_id == session_input.drifter_id
                for target in targets
            )
        ):
            self._notice = "That Drifter is not available."
            return
        if view.screen in {
            OverworldScreen.EQUIPMENT,
            OverworldScreen.BLACKSMITH,
            OverworldScreen.ENCHANTER,
        }:
            self._get_equipment_workflow().select_target(session_input.drifter_id)
        else:
            self._selected_character_target_id = session_input.drifter_id
            self._selected_weapon_target_id = session_input.drifter_id
            self._selected_merchant_target_id = session_input.drifter_id
        self._notice = None

    def _select_equipment_instance(self, view, session_input):
        self._notice = self._get_equipment_workflow().select_instance(
            self.game_state, view.screen, session_input
        )

    def _perform_equipment_action(self, view, session_input):
        result = self._get_equipment_workflow().perform_action(
            self.game_state,
            view,
            session_input,
            save_port=self._save_port_instance(),
            adventure_text=self._adventure_text,
        )
        self._publish_game_state(result.game_state)
        self._screen = result.screen
        self._notice = result.notice
        self._adventure_text = result.adventure_text

    def _confirm_equipment_action(self, view, session_input):
        result = self._get_equipment_workflow().confirm_action(
            self.game_state,
            view,
            session_input,
            save_port=self._save_port_instance(),
            adventure_text=self._adventure_text,
        )
        self._publish_game_state(result.game_state)
        self._screen = result.screen
        self._notice = result.notice
        self._adventure_text = result.adventure_text

    @staticmethod
    def _alchemy_craft_notice(preview):
        from app.game.overworld_hub_workflow import HubWorkflow

        return HubWorkflow.alchemy_craft_notice(preview)

    def _confirm_alchemy_craft(self):
        result = self._get_hub_workflow().confirm_alchemy_craft(
            self.game_state,
            screen=self._screen,
            notice=self._notice,
            adventure_text=self._adventure_text,
            save_port=self._save_port_instance(),
        )
        self._publish_game_state(result.game_state)
        self._screen = result.screen
        self._notice = result.notice
        self._adventure_text = result.adventure_text

    def _perform_hub_economy_action(self, view, session_input):
        result = self._get_hub_workflow().perform_economy_action(
            self.game_state,
            view,
            session_input,
            save_port=self._save_port_instance(),
            adventure_text=self._adventure_text,
        )
        self._publish_game_state(result.game_state)
        self._screen = result.screen
        self._notice = result.notice
        self._adventure_text = result.adventure_text

    def _perform_merchant_action(self, view, session_input):
        result = self._get_hub_workflow().perform_blacksmith_action(
            self.game_state,
            view,
            session_input,
            save_port=self._save_port_instance(),
            adventure_text=self._adventure_text,
        )
        self._publish_game_state(result.game_state)
        self._screen = result.screen
        self._notice = result.notice
        self._adventure_text = result.adventure_text

    @staticmethod
    def _vendor_weapon_failure(result):
        from app.game.overworld_hub_workflow import HubWorkflow

        return HubWorkflow._vendor_weapon_failure(result)

    @staticmethod
    def _merchant_failure_message(reason):
        from app.game.overworld_hub_workflow import HubWorkflow

        return HubWorkflow.merchant_failure_message(reason)

    def _increase_permanent_stat(self, view, overworld_input):
        if view.screen is not OverworldScreen.SKILLS or view.skills is None:
            self._notice = "That stat is not available."
            return
        row = first_or_none(
            value
            for value in view.skills.stats
            if value.stat_name == overworld_input.stat_name
        )
        from app.game.character_operations import increase_character_stat

        try:
            selected_id = view.skills.selected_target_id
            member = self.game_state.member_for_drifter_id(selected_id)
            new_value = increase_character_stat(
                self.game_state,
                selected_id,
                overworld_input.stat_name,
            )
        except (TypeError, ValueError) as error:
            message = str(error)
            if message == "no Growth Points available":
                self._notice = "Earn Growth Points by leveling up."
            elif message == "stat is already at its maximum":
                self._notice = "That stat is already at its maximum."
            else:
                self._notice = self._stat_unavailable_message(
                    row.disabled_reason if row is not None else None
                )
            return

        stat_label = (
            row.label
            if row is not None
            else overworld_input.stat_name.capitalize()
        )
        self._notice = (
            f"{stat_label} increased to {new_value}. "
            f"Growth Points remaining: "
            f"{member.growth_points}."
        )

    @staticmethod
    def _stat_unavailable_message(reason):
        if reason is OverworldAvailabilityReason.NO_GROWTH_POINTS:
            return "Earn Growth Points by leveling up."
        if reason is OverworldAvailabilityReason.STAT_AT_MAXIMUM:
            return "That stat is already at its maximum."
        return "That stat is not available."

    @staticmethod
    def _action_is_offered(view, action):
        contextual = view.contextual_route_option
        if (
            contextual is not None
            and contextual.action is action
            and contextual.enabled
        ):
            return True
        return any(
            option.action is action and option.enabled
            for option in view.options
        )

    def _dispatch(self, action):
        self._notice = None
        result = self._dispatch_overworld_navigation(action)
        if result is not _UNHANDLED_ACTION:
            return result
        result = self._dispatch_party_action(action)
        if result is not _UNHANDLED_ACTION:
            return result
        result = self._dispatch_floor_one_action(action)
        if result is not _UNHANDLED_ACTION:
            return result
        result = self._dispatch_discovery_action(action)
        if result is not _UNHANDLED_ACTION:
            return result
        result = self._dispatch_story_action(action)
        if result is not _UNHANDLED_ACTION:
            return result
        if action is OverworldAction.RETURN_TO_HUB:
            self.settle_extraction()
            return None
        result = self._dispatch_menu_action(action)
        if result is not _UNHANDLED_ACTION:
            return result
        result = self._dispatch_rest_action(action)
        if result is not _UNHANDLED_ACTION:
            return result
        if action in (OverworldAction.ENTER_ENCOUNTER, OverworldAction.RETRY):
            self._run_current_encounter(
                retry=action is OverworldAction.RETRY
            )
            return None
        self._notice = self._unavailable_action_message(action)
        return None

    def _dispatch_overworld_navigation(self, action):
        if action is OverworldAction.BACK:
            self._navigate_back()
            return None
        if action is OverworldAction.REGION_PORTAL:
            if (
                self._screen is not OverworldScreen.HUB
                or self.game_state.party_state.phase
                not in {DungeonPhase.HUB, DungeonPhase.PARTY_READY}
            ):
                self._notice = "The Region Portal is only available at the Hub."
                return None
            self._selected_region_id = None
            self._screen = OverworldScreen.REGION_PORTAL
            self._adventure_text = None
            self._notice = None
            return None
        navigation = {
            OverworldAction.CHARACTER: OverworldScreen.CHARACTER,
            OverworldAction.ITEMS: OverworldScreen.ITEMS,
            OverworldAction.MAP: OverworldScreen.MAP,
            OverworldAction.OPTIONS: OverworldScreen.OPTIONS,
            OverworldAction.SKILLS: OverworldScreen.SKILLS,
            OverworldAction.WEAPON: OverworldScreen.WEAPON,
            OverworldAction.EQUIPMENT: OverworldScreen.EQUIPMENT,
            OverworldAction.VENDORS: OverworldScreen.VENDORS,
            OverworldAction.HUB_INVENTORY: OverworldScreen.HUB_INVENTORY,
            OverworldAction.MERCHANT: OverworldScreen.MERCHANT,
            OverworldAction.BLACKSMITH: OverworldScreen.BLACKSMITH,
            OverworldAction.ENCHANTER: OverworldScreen.ENCHANTER,
            OverworldAction.ALCHEMIST: OverworldScreen.ALCHEMIST,
            OverworldAction.SELECT_PARTY: OverworldScreen.PARTY_SELECTION,
        }
        if action in navigation:
            if action in {
                OverworldAction.VENDORS,
                OverworldAction.HUB_INVENTORY,
                OverworldAction.MERCHANT,
                OverworldAction.BLACKSMITH,
                OverworldAction.ENCHANTER,
                OverworldAction.ALCHEMIST,
            } and self.game_state.party_state.phase not in {
                DungeonPhase.HUB,
                DungeonPhase.PARTY_READY,
            }:
                self._notice = "Vendor services are only available at the Hub."
                return None
            if (
                self._screen is OverworldScreen.REST
                and self.game_state.overworld_state.active_route_id
                in {
                    "floor_one",
                    "floor_two",
                    "floor_three",
                    "floor_four",
                    "floor_five_approach",
                }
                and navigation[action]
                in {OverworldScreen.CHARACTER, OverworldScreen.ITEMS}
            ):
                self._rest_return_screen = OverworldScreen.REST
            self._screen = navigation[action]
            if self._screen is not OverworldScreen.ITEMS:
                self._selected_item_key = None
            return None
        return _UNHANDLED_ACTION

    def _dispatch_party_action(self, action):
        if action is OverworldAction.DROWNED_RELIQUARY_BRIEFING:
            self._resolve_drowned_reliquary_briefing()
            return None
        if action is OverworldAction.EXPEDITIONS:
            from app.game.expedition_state import is_expeditions_unlocked

            if (
                self._screen is not OverworldScreen.HUB
                or self.game_state.party_state.phase is not DungeonPhase.HUB
                or not is_expeditions_unlocked(self.game_state)
            ):
                self._notice = "Expeditions are not available here."
                return None
            self._screen = OverworldScreen.EXPEDITIONS
            self._adventure_text = None
            return None
        if action in {
            OverworldAction.PREPARE_EXPEDITION_FLOOR_ONE,
            OverworldAction.PREPARE_EXPEDITION_FLOOR_TWO,
            OverworldAction.PREPARE_EXPEDITION_FLOOR_FOUR,
            OverworldAction.PREPARE_EXPEDITION_FLOOR_FIVE_APPROACH,
        }:
            if (
                self._screen is not OverworldScreen.EXPEDITIONS
                or self.game_state.party_state.phase is not DungeonPhase.HUB
            ):
                self._notice = "Choose an outing from the Hub first."
                return None
            outing_floor_id = {
                OverworldAction.PREPARE_EXPEDITION_FLOOR_ONE: "floor_one",
                OverworldAction.PREPARE_EXPEDITION_FLOOR_TWO: "floor_two",
                OverworldAction.PREPARE_EXPEDITION_FLOOR_FOUR: "floor_four",
                OverworldAction.PREPARE_EXPEDITION_FLOOR_FIVE_APPROACH:
                    "floor_five_approach",
            }[action]
            if outing_floor_id == "floor_two" and (
                not self.game_state.party_state.floor_one_cleared
                or (
                    self.game_state.party_state.floor_two_cleared
                    and floor_two_replay_requires_available_helper(
                        self.game_state.party_state.active_drifter_ids
                    )
                )
            ):
                self._notice = (
                    "Choose an active pair that leaves D3 or D4 available "
                    "for the Floor II boss."
                )
                return None
            if outing_floor_id == "floor_one" and not self.game_state.party_state.tutorial_complete:
                self._notice = "Your party is not ready to set out."
                return None
            if outing_floor_id == "floor_four":
                availability = destination_availability(
                    self.game_state,
                    "drowned_reliquary",
                )
                if not availability.enabled:
                    self._notice = availability.reason or "The Drowned Reliquary is not available."
                    return None
            if outing_floor_id == "floor_five_approach":
                availability = destination_availability(
                    self.game_state,
                    "ashen_vault",
                )
                if not availability.enabled:
                    self._notice = availability.reason or "The Ashen Vault is not available."
                    return None
            self._expedition_outing_floor_id = outing_floor_id
            self._screen = OverworldScreen.EXPEDITION_SETUP
            self._notice = None
            return None
        if action is OverworldAction.CHOOSE_FLOOR_TWO_HELPER:
            overworld = self.game_state.overworld_state
            party = self.game_state.party_state
            if (
                self._screen is not OverworldScreen.REST
                or overworld.active_route_id != "floor_two"
                or overworld.current_route_node_id != "floor_two_pre_boss_rest"
                or party.phase is not DungeonPhase.OUTING
                or party.floor_two_boss_helper_id is not None
                or not available_floor_two_boss_helper_ids(
                    party.active_drifter_ids
                )
            ):
                self._notice = "Temporary help is not available here."
                return None
            self._screen = OverworldScreen.FLOOR_TWO_HELPER_SELECTION
            self._adventure_text = (
                "At the Rest, D3 and D4 warn that a difficult battle lies ahead "
                "and offer to help. Choose one for the Floor II boss only."
            )
            self._notice = None
            return None
        if action is OverworldAction.RECRUIT_COMPANION:
            if available_recruitment_event(self.game_state) is None:
                self._notice = "Recruitment is not available here."
                return None
            if self._screen is OverworldScreen.REST:
                self._rest_return_screen = OverworldScreen.REST
            self._screen = OverworldScreen.COMPANION_SELECTION
            self._adventure_text = "Choose one Drifter to join your party."
            return None
        if action is OverworldAction.SELECT_PARTY:
            self._screen = OverworldScreen.PARTY_SELECTION
            self._adventure_text = "Choose the two Drifters for your next outing."
            return None
        if action is OverworldAction.READY:
            self._notice = "That option is not available."
            return None
        return _UNHANDLED_ACTION

    def _dispatch_floor_one_action(self, action):
        if action is OverworldAction.START_FLOOR_ONE:
            self._screen = OverworldScreen.FLOOR_ONE_WARNING
            self._adventure_text = self.FLOOR_ONE_WARNING
            return None
        if action is OverworldAction.START_FLOOR_TWO:
            return self.launch_route("floor_two")
        if action is OverworldAction.START_FLOOR_THREE:
            return self.launch_route("floor_three")
        if action is OverworldAction.CHALLENGE_ASHEN_REGENT:
            return self.launch_route("floor_five_reunion")
        if action is OverworldAction.FINALIZE_FLOOR_TWO_CLEAR:
            return self.finalize_route_completion("floor_two")
        if action is OverworldAction.FINALIZE_FLOOR_THREE_CLEAR:
            return self.finalize_route_completion("floor_three")
        if action is OverworldAction.FINALIZE_FLOOR_FOUR_CLEAR:
            return self.finalize_route_completion("floor_four")
        if action is OverworldAction.FINALIZE_FLOOR_FIVE_APPROACH:
            return self.finalize_route_completion("floor_five_approach")
        if action is OverworldAction.FINALIZE_FLOOR_FIVE_REUNION:
            return self.finalize_route_completion("floor_five_reunion")
        if action is OverworldAction.SET_OUT:
            return self.launch_route("floor_one")
        if action is OverworldAction.RETURN_WITH_TALISMAN:
            self._return_with_talisman()
            return None
        if action is not OverworldAction.EXTRACT:
            return _UNHANDLED_ACTION
        return self.extract_from_rest()

    def _apply_story_discovery_update(self, result):
        if result.publish_candidate:
            self._publish_saved_candidate(self.game_state, result.game_state)
        else:
            self._publish_game_state(result.game_state)
        self._screen = result.screen
        self._adventure_text = result.adventure_text
        self._notice = result.notice

    def _dispatch_discovery_action(self, action):
        result = self._story_discovery_workflow.dispatch_discovery_action(
            self.game_state, self._screen, action, self._adventure_text
        )
        if result is _UNHANDLED_STORY_DISCOVERY:
            return _UNHANDLED_ACTION
        self._apply_story_discovery_update(result)
        return None

    def _dispatch_story_action(self, action):
        result = self._story_discovery_workflow.dispatch_story_action(
            self.game_state,
            self._screen,
            action,
            save_port=self._save_port_instance(),
        )
        if result is _UNHANDLED_STORY_DISCOVERY:
            return _UNHANDLED_ACTION
        self._apply_story_discovery_update(result)
        return None

    def _complete_story_scene(self, action):
        result = self._story_discovery_workflow.complete_story(
            self.game_state,
            self._screen,
            action,
            save_port=self._save_port_instance(),
        )
        self._apply_story_discovery_update(result)

    def _close_story_scene(self):
        self._screen = self._story_discovery_workflow.close_story(self._screen)
        self._adventure_text = None
        self._notice = None

    def _select_discovery_searcher(self, view, session_input):
        result = self._story_discovery_workflow.select_searcher(
            self.game_state,
            view,
            session_input,
            save_port=self._save_port_instance(),
            rng=self._run_event_rng,
        )
        self._apply_story_discovery_update(result)

    def _select_discovery_target(self, view, session_input):
        result = self._story_discovery_workflow.select_target(
            self.game_state, view, session_input
        )
        self._apply_story_discovery_update(result)

    def _confirm_discovery_claim(self):
        result = self._story_discovery_workflow.confirm_claim(
            self.game_state,
            self._screen,
            save_port=self._save_port_instance(),
            adventure_text=self._adventure_text,
        )
        self._apply_story_discovery_update(result)

    @staticmethod
    def _discovery_name(source):
        return StoryDiscoveryWorkflow.discovery_name(source)

    @staticmethod
    def _discovery_reward(source):
        return StoryDiscoveryWorkflow.discovery_reward(source)

    @staticmethod
    def _floor_display(floor_id):
        return StoryDiscoveryWorkflow.floor_display(floor_id)

    def settle_extraction(self):
        """Settle an extraction through its route-specific candidate transaction."""
        if self._active_battle is not None:
            self._notice = "An encounter is already active."
            return False
        if self._battle_settlement_pending:
            self._notice = "Finalize the completed encounter before continuing."
            return False
        pending = self._pending_route_settlement()
        if pending is not None:
            self._notice = _PENDING_ROUTE_SETTLEMENT_NOTICE
            return False
        route_id = self.game_state.overworld_state.active_route_id
        if route_id == "floor_five_reunion":
            self._notice = "The Ashen Regent must be resolved before returning to the Hub."
            return False
        dungeon_extraction = route_id in {
            "floor_one",
            "floor_two",
            "floor_three",
            "floor_four",
            "floor_five_approach",
        }
        prepared = RouteSettlementWorkflow.prepare_hub_return_candidate(
            self.game_state
        )
        if prepared is None:
            self._notice = "Those rewards are no longer available."
            return False
        self._presentation_revision += 1
        candidate, secured_base_xp, secured_items, _has_active_assignment = prepared
        settled = self._persist_outing_terminal_state(
            candidate,
            secured_base_xp=secured_base_xp,
        )
        if settled is None:
            return False
        self._publish_saved_candidate(self.game_state, settled)
        self._screen = OverworldScreen.HUB
        secured_items = dict(secured_items)
        if dungeon_extraction:
            floor_number = route_floor_label(route_id)
            self._adventure_text = (
                f"You extract from Floor {floor_number} to the Hub. "
                "Your run rewards are secured and your recruited Drifters are "
                "fully restored. "
                + _item_reward_text(secured_items, prefix="Items secured:")
            )
        else:
            self._adventure_text = (
                "You return to the Floor 1 Hub. The tutorial rewards are secured. "
                + _item_reward_text(secured_items, prefix="Items secured:")
            )
        self._notice = None
        return True

    def _return_with_talisman(self):
        candidate = self.game_state.clone()
        party_state = candidate.party_state
        if (
            candidate.floor_two_boss_settlement_pending
            or (
                candidate.overworld_state.active_route_id
                not in {
                    "floor_one",
                    "floor_two",
                    "floor_three",
                    "floor_four",
                    "floor_five_approach",
                }
            )
            or candidate.floor_three_boss_settlement_pending
            or candidate.floor_four_boss_settlement_pending
            or candidate.floor_five_approach_settlement_pending
            or party_state.phase is not DungeonPhase.OUTING
        ):
            self._notice = "The Return Talisman cannot be used here."
            return
        route_id = candidate.overworld_state.active_route_id
        secured_base_xp = party_state.secured_outing_payout().experience
        if not party_state.return_with_talisman(
            candidate.active_party_members,
            recruited_members=candidate.recruited_members,
        ):
            self._notice = "The Return Talisman is no longer available."
            return
        self._restore_members(candidate.recruited_members)
        candidate.refresh_equipment_projection()
        candidate.overworld_state.return_to_surface_entrance()
        settled = self._persist_outing_terminal_state(
            candidate,
            secured_base_xp=secured_base_xp,
        )
        if settled is None:
            return
        self._publish_saved_candidate(self.game_state, settled)
        self._screen = OverworldScreen.HUB
        self._adventure_text = (
            "The Return Talisman brings your party back to the Hub. "
            "Adjusted XP is secured; run gold and items are lost."
        )
        self._selected_item_key = None
        self._notice = None

    def _restore_recruited_party(self):
        self._restore_members(self.game_state.recruited_members)

    @staticmethod
    def _restore_members(members):
        for member in members:
            member.health.heal(member.health.maximum)
            member.mana_resource.restore(member.mana_resource.maximum)

    def _open_respec_confirmation(self, view):
        skills = view.skills
        if (
            view.screen is not OverworldScreen.SKILLS
            or skills is None
            or not skills.respec_available
            or skills.selected_target_id is None
        ):
            self._notice = "Respec is only available for a selected Drifter at the Hub."
            return
        from app.game.character_operations import preview_character_respec

        try:
            preview = preview_character_respec(
                self.game_state,
                skills.selected_target_id,
                save_port=self._save_port_instance(),
            )
            player = self.game_state.member_for_drifter_id(
                skills.selected_target_id
            )
        except (OSError, SavePortError, TypeError, ValueError):
            self._notice = "A respec preview is not available for that Drifter."
            return
        self._respec_target_id = skills.selected_target_id
        self._respec_preview = RespecPreviewView(
            drifter_id=preview.drifter_id,
            display_name=player.character.full_display_name,
            first_respec=preview.first_respec,
            revision_parchment_cost=preview.revision_parchment_cost,
            growth_points_refunded=preview.growth_points_refunded,
            current_growth_points=preview.current_growth_points,
            resulting_growth_points=preview.resulting_growth_points,
            removed_stat_points=preview.purchased_stat_points,
            removed_skills=(
                preview.purchased_passive_skill_ids
                + preview.purchased_active_skill_ids
            ),
            resulting_stats=tuple(
                StatRowView(
                    stat_name=name,
                    label=name.capitalize(),
                    value=value,
                )
                for name, value in preview.resulting_stats
            ),
        )
        self._screen = OverworldScreen.RESPEC_CONFIRMATION
        self._adventure_text = (
            f"Review the full respec for {player.character.full_display_name}. "
            "Confirm to refund tracked M3 purchases and remove their effects."
        )
        self._notice = None

    def _confirm_respec(self):
        if (
            self._screen is not OverworldScreen.RESPEC_CONFIRMATION
            or self._respec_target_id is None
        ):
            self._notice = "That respec is not available."
            return
        from app.game.character_operations import respec_character

        result = respec_character(
            self.game_state,
            self._respec_target_id,
            save_port=self._save_port_instance(),
            confirmed=True,
        )
        target_id = self._respec_target_id
        self._respec_preview = None
        self._respec_target_id = None
        self._screen = OverworldScreen.SKILLS
        self._adventure_text = None
        if result.status is RespecStatus.RESPECCED:
            self._publish_game_state(result.game_state)
            self._selected_character_target_id = target_id
            self._notice = (
                f"Respec complete. {result.preview.growth_points_refunded} "
                "Growth Points refunded; independent weapon progression preserved."
            )
        elif result.status is RespecStatus.INSUFFICIENT_PARCHMENT:
            self._notice = "A Revision Parchment is required for another respec."
        elif result.status is RespecStatus.SAVE_FAILED:
            self._notice = "The respec could not be saved. Nothing changed."
        else:
            self._notice = "That respec is no longer available. Nothing changed."

    def _dispatch_menu_action(self, action):
        if action is OverworldAction.RESPEC:
            self._open_respec_confirmation(self._build_view())
            return None
        if action is OverworldAction.USE:
            item_id = (
                self._selected_item_key.split(":", 1)[1]
                if isinstance(self._selected_item_key, str)
                and self._selected_item_key.startswith("carried-item:")
                else None
            )
            if (
                self._screen is not OverworldScreen.ITEMS
                or item_id not in {"healing_potion", "mana_potion"}
                or self.game_state.party_state.carried_items.get(item_id, 0) < 1
            ):
                self._notice = "That item cannot be used right now."
                return None
            self._screen = OverworldScreen.HEALING_TARGETS
            self._notice = None
            return None
        if action is OverworldAction.INSPECT:
            if self._screen is OverworldScreen.ITEMS:
                self._screen = OverworldScreen.ITEM_INSPECT
            elif self._screen is OverworldScreen.MAP:
                self._screen = OverworldScreen.MAP_INSPECT
            return None
        if action is OverworldAction.QUIT:
            self._quit_return_screen = self._screen
            self._screen = OverworldScreen.QUIT_CONFIRMATION
            return None
        if action is OverworldAction.SAVE:
            self._save_current_session()
            return None
        if action is OverworldAction.LOAD:
            self._screen = OverworldScreen.LOAD_CONFIRMATION
            self._adventure_text = (
                "Load the saved session and replace the current session?"
            )
            return None
        if action is OverworldAction.CANCEL:
            if self._screen is OverworldScreen.STORY_SCENE:
                self._close_story_scene()
                return None
            if self._screen is OverworldScreen.ALCHEMY_CONFIRMATION:
                self._screen = self._get_hub_workflow().cancel_alchemy_craft(
                    screen=self._screen
                )
                self._adventure_text = None
                self._notice = "Cancelled. Nothing changed."
                return None
            if self._screen is OverworldScreen.EXPEDITION_CONFIRMATION:
                self._screen = OverworldScreen.EXPEDITION_SETUP
                self._notice = "Cancelled. No energy was spent."
                return None
            if self._screen is OverworldScreen.DISCOVERY_CONFIRMATION:
                self._navigate_back()
                return None
            if self._screen is OverworldScreen.RESPEC_CONFIRMATION:
                self._screen = OverworldScreen.SKILLS
                self._respec_preview = None
                self._respec_target_id = None
                self._adventure_text = None
                self._notice = None
                return None
            if self._screen is OverworldScreen.EQUIPMENT_CONFIRMATION:
                self._confirm_equipment_action(
                    self._build_view(),
                    ChooseEquipmentConfirmation(False),
                )
                return None
            if self._screen is OverworldScreen.LOAD_CONFIRMATION:
                self._screen = OverworldScreen.OPTIONS
                self._adventure_text = None
                self._notice = None
                return None
            self._screen = self._quit_return_screen or OverworldScreen.OPTIONS
            self._quit_return_screen = None
            return None
        if action is OverworldAction.CONFIRM:
            if self._screen is OverworldScreen.ALCHEMY_CONFIRMATION:
                self._confirm_alchemy_craft()
                return None
            if self._screen is OverworldScreen.EXPEDITION_CONFIRMATION:
                return self._confirm_expedition_launch()
            if self._screen is OverworldScreen.DISCOVERY_CONFIRMATION:
                self._confirm_discovery_claim()
                return None
            if self._screen is OverworldScreen.LOAD_CONFIRMATION:
                self._load_saved_session()
                return None
            if self._screen is OverworldScreen.RESPEC_CONFIRMATION:
                self._confirm_respec()
                return None
            if self._screen is OverworldScreen.EQUIPMENT_CONFIRMATION:
                self._confirm_equipment_action(
                    self._build_view(),
                    ChooseEquipmentConfirmation(True),
                )
                return None
            return OverworldSessionResult.QUIT
        return _UNHANDLED_ACTION

    def _dispatch_rest_action(self, action):
        if action is OverworldAction.REST:
            if self._screen is OverworldScreen.REST:
                self.resolve_rest(recover=True)
            else:
                self._open_current_rest()
            return
        if action is OverworldAction.SKIP_REST:
            self.resolve_rest(recover=False)
            return
        if action is OverworldAction.MENU:
            if self._screen is OverworldScreen.REST:
                self._screen = OverworldScreen.MAIN
                return
            self._notice = "That option is not available."
            return
        return _UNHANDLED_ACTION

    def launch_route(self, route_id, *, destination_id=None):
        """Launch an eligible route without depending on a presented screen."""
        if self._active_battle is not None:
            self._notice = "An encounter is already active."
            return None
        reason = self.route_availability(
            route_id,
            destination_id=destination_id,
        )
        if reason is not None:
            self._notice = reason
            return self._build_view()
        floor_id = route_id
        original_game = self.game_state
        candidate = original_game.clone()
        party_members = (
            original_game.recruited_members
            if floor_id == "floor_five_reunion"
            else original_game.active_party_members
        )
        checkpoints = tuple(member.create_battle_checkpoint() for member in party_members)
        previous_target = self._selected_character_target_id
        floor_number = route_floor_label(floor_id)
        self._publish_game_state(candidate)
        try:
            prepare_route_candidate(
                original_game,
                candidate,
                floor_id,
                destination_id=destination_id,
                eligibility_checked=True,
            )
            self._select_party_target(candidate.active_party_members[0])
            self._screen = OverworldScreen.MAIN
            self._adventure_text = f"Your party sets out into Floor {floor_number}."
            battle = self._create_active_battle(
                ui=None,
                defer_start=floor_id in {
                    "floor_four",
                    "floor_five_approach",
                    "floor_five_reunion",
                },
            )
            if battle is None:
                raise RuntimeError("the first floor encounter is unavailable")
            saved = self._save_port_instance().save(candidate)
            if saved.status is not SaveLoadStatus.SAVED:
                raise SavePortError("the outing start could not be saved")
            self._publish_saved_candidate(original_game, candidate)
        except Exception:
            for member, checkpoint in zip(party_members, checkpoints):
                member.restore_battle_checkpoint(checkpoint)
            self._publish_game_state(original_game)
            self._active_battle = None
            self._active_battle_context = None
            self._screen = OverworldScreen.HUB
            self._adventure_text = None
            self._selected_character_target_id = previous_target
            self._notice = f"The Floor {floor_number} run could not be started."
            return None

        return self._initialize_active_battle_view(battle)

    def _pending_route_settlement(self):
        state = self.game_state
        if state.floor_two_boss_settlement_pending:
            return OverworldAction.FINALIZE_FLOOR_TWO_CLEAR
        elif state.floor_three_boss_settlement_pending:
            return OverworldAction.FINALIZE_FLOOR_THREE_CLEAR
        elif state.floor_four_boss_settlement_pending:
            return OverworldAction.FINALIZE_FLOOR_FOUR_CLEAR
        elif state.floor_five_approach_settlement_pending:
            return OverworldAction.FINALIZE_FLOOR_FIVE_APPROACH
        elif state.floor_five_reunion_settlement_pending:
            return OverworldAction.FINALIZE_FLOOR_FIVE_REUNION
        return None

    def _publish_saved_candidate(self, original_game, candidate):
        candidate_members = {
            member.character.profile.drifter_id: member
            for member in candidate.recruited_members
        }
        published_members = []
        for existing in original_game.recruited_members:
            drifter_id = existing.character.profile.drifter_id
            updated = candidate_members.pop(drifter_id)
            if existing is not updated:
                _replace_instance_attributes(existing, updated)
            published_members.append(existing)
        published_members.extend(candidate_members.values())

        original_party = original_game.party_state
        candidate_party = candidate.party_state
        candidate_party._companions = tuple(published_members[1:])
        _replace_instance_attributes(original_party, candidate_party)
        if self._active_battle is not None:
            self._active_battle._party_state = original_party

        for attribute in (
            "_story_state",
            "_world_state",
            "_overworld_state",
            "_expedition_state",
        ):
            existing = getattr(original_game, attribute)
            updated = getattr(candidate, attribute)
            _replace_instance_attributes(existing, updated)
        original_game._metadata = dict(candidate._metadata)
        original_game.refresh_equipment_projection()
        self._publish_game_state(original_game)
        return original_game

    def _persist_outing_terminal_state(self, candidate, *, secured_base_xp):
        from app.game.expeditions import (
            ExpeditionService,
            ExpeditionSettlementStatus,
        )

        now_factory = self._now_factory
        options = {} if now_factory is None else {"now_factory": now_factory}
        port = self._save_port_instance()
        now = now_factory() if now_factory is not None else _now_utc()
        candidate.expedition_state.update_energy(now)
        if candidate.expedition_state.active_assignment is not None:
            result = ExpeditionService(port, **options).settle_outing(
                candidate,
                secured_base_xp=secured_base_xp,
                now=now,
            )
            if result.status in {
                ExpeditionSettlementStatus.SETTLED,
                ExpeditionSettlementStatus.INCOMPLETE,
            }:
                return result.game_state
            if result.status is not ExpeditionSettlementStatus.NO_ASSIGNMENT:
                self._notice = (
                    "The outing return could not be saved. The last committed "
                    "save remains available."
                )
                return None

        try:
            saved = port.save(candidate)
        except (OSError, SavePortError, TypeError, ValueError):
            saved = None
        if saved is None or saved.status is not SaveLoadStatus.SAVED:
            self._notice = (
                "The outing return could not be saved. The last committed "
                "save remains available."
            )
            return None
        return candidate

    def _persist_route_rest_fallback(self, *, extraction=False):
        prepared = RouteSettlementWorkflow.prepare_rest_fallback_candidate(
            self.game_state,
            extraction=extraction,
        )
        if prepared is None:
            self._notice = "The next step could not be saved. You remain at this Rest."
            return False
        candidate, secured_base_xp, _secured_items, has_active_assignment = prepared
        persisted = self._persist_outing_terminal_state(
            candidate,
            secured_base_xp=secured_base_xp,
        )
        if persisted is None:
            self._notice = "The next step could not be saved. You remain at this Rest."
            return False
        if extraction and has_active_assignment:
            from app.game.expedition_state import ExpeditionState

            self.game_state._expedition_state = ExpeditionState.from_snapshot(
                persisted.expedition_state.snapshot()
            )
        return True

    def _save_current_session(self):
        from app.game.expedition_state import MAX_EXPEDITION_ENERGY

        has_active_assignment = (
            self.game_state.expedition_state.active_assignment is not None
        )
        full_energy_without_anchor = (
            not has_active_assignment
            and self.game_state.expedition_state.energy == MAX_EXPEDITION_ENERGY
            and self.game_state.expedition_state.energy_anchor_utc is None
        )
        candidate = (
            self.game_state
            if full_energy_without_anchor
            else self.game_state.clone()
        )
        now = (
            self._now_factory()
            if self._now_factory is not None
            else _now_utc()
        )
        if not full_energy_without_anchor:
            candidate.expedition_state.update_energy(now)
            candidate.expedition_state.observe_assignment_time(now)
        try:
            result = self._save_port_instance().save(candidate)
        except (SavePortError, TypeError, ValueError):
            self._notice = "The game could not be saved."
        else:
            if result.status is not SaveLoadStatus.SAVED:
                self._notice = result.error or "The game could not be saved."
            else:
                self._publish_game_state(candidate)
                self._notice = "Game saved."

    def _load_saved_session(self):
        try:
            result = self._save_port_instance().load()
        except SavePortError:
            result = None
        if result is None or result.status is not SaveLoadStatus.LOADED:
            self._notice = (
                "The saved game could not be loaded."
                if result is None
                else result.error or "The saved game could not be loaded."
            )
            self._screen = OverworldScreen.OPTIONS
            self._adventure_text = None
            return
        self._publish_game_state(result.game_state)
        self._screen = self._initial_screen(self.game_state)
        self._selected_item_key = None
        self._quit_return_screen = None
        self._rest_return_screen = None
        self._notice = "Saved session loaded."
        self._adventure_text = None

    def _navigate_back(self):
        if self._screen is OverworldScreen.STORY_SCENE:
            self._close_story_scene()
            return
        if self._screen is OverworldScreen.REGION_DESTINATIONS:
            self._screen = OverworldScreen.REGION_PORTAL
            self._selected_region_id = None
            self._adventure_text = None
            self._notice = None
            return
        if self._screen is OverworldScreen.REGION_PORTAL:
            self._screen = OverworldScreen.HUB
            self._selected_region_id = None
            self._adventure_text = None
            self._notice = None
            return
        if self._screen is OverworldScreen.EXPEDITION_SETUP:
            self._screen = OverworldScreen.EXPEDITIONS
            self._expedition_outing_floor_id = None
            self._expedition_pending = None
            self._adventure_text = None
            self._notice = None
            return
        if self._screen is OverworldScreen.EXPEDITIONS:
            self._screen = OverworldScreen.HUB
            self._adventure_text = None
            self._notice = None
            return
        if self._screen is OverworldScreen.DISCOVERY_CONFIRMATION:
            self._screen = OverworldScreen.DISCOVERY_TARGETS
            self._story_discovery_workflow.cancel_claim()
            self._adventure_text = (
                "Choose one active Drifter to receive the Ancient Well's "
                "permanent +5 Max HP."
            )
            self._notice = None
            return
        if self._screen in {
            OverworldScreen.DISCOVERY_SEARCHERS,
            OverworldScreen.DISCOVERY_TARGETS,
        }:
            self._screen = OverworldScreen.REST
            self._story_discovery_workflow.cancel_search()
            self._adventure_text = None
            self._notice = None
            return
        if self._screen is OverworldScreen.RESPEC_CONFIRMATION:
            self._screen = OverworldScreen.SKILLS
            self._respec_preview = None
            self._respec_target_id = None
            self._adventure_text = None
            return
        if self._screen is OverworldScreen.EQUIPMENT_CONFIRMATION:
            self._screen = self._get_equipment_workflow().cancel_confirmation()
            self._notice = "Cancelled. Nothing changed."
            return
        if self._screen in {
            OverworldScreen.COMPANION_SELECTION,
            OverworldScreen.PARTY_SELECTION,
            OverworldScreen.PARTY_READY,
        }:
            self._screen = (
                OverworldScreen.REST
                if self._screen is OverworldScreen.COMPANION_SELECTION
                and self._rest_return_screen is OverworldScreen.REST
                else OverworldScreen.HUB
            )
            self._rest_return_screen = None
            self._adventure_text = None
            return
        if self._screen is OverworldScreen.FLOOR_TWO_HELPER_SELECTION:
            self._screen = (
                OverworldScreen.REST
                if self.game_state.overworld_state.current_route_node_id
                == "floor_two_pre_boss_rest"
                else OverworldScreen.MAIN
            )
            self._adventure_text = None
            self._notice = None
            return
        if self._screen in {
            OverworldScreen.SKILLS,
            OverworldScreen.WEAPON,
            OverworldScreen.EQUIPMENT,
        }:
            self._screen = OverworldScreen.CHARACTER
            return
        if self._screen is OverworldScreen.VENDORS:
            self._screen = OverworldScreen.HUB
            return
        if self._screen is OverworldScreen.HUB_INVENTORY:
            self._screen = OverworldScreen.HUB
            return
        if self._screen in {
            OverworldScreen.MERCHANT,
            OverworldScreen.BLACKSMITH,
            OverworldScreen.ENCHANTER,
            OverworldScreen.ALCHEMIST,
        }:
            self._screen = OverworldScreen.VENDORS
            return
        if self._screen is OverworldScreen.ITEM_INSPECT:
            self._screen = OverworldScreen.ITEMS
            return
        if self._screen is OverworldScreen.HEALING_TARGETS:
            self._screen = OverworldScreen.ITEMS
            return
        if self._screen is OverworldScreen.MAP_INSPECT:
            self._screen = OverworldScreen.MAP
            return
        if self._screen in {
            OverworldScreen.CHARACTER,
            OverworldScreen.ITEMS,
        } and self._rest_return_screen is OverworldScreen.REST:
            self._screen = OverworldScreen.REST
            self._rest_return_screen = None
            return
        self._screen = (
            OverworldScreen.HUB
            if self.game_state.party_state.phase
            in {DungeonPhase.HUB, DungeonPhase.PARTY_READY}
            else OverworldScreen.MAIN
        )
        self._selected_item_key = None

    @staticmethod
    def _initial_screen(game_state):
        if (
            game_state.floor_two_boss_settlement_pending
            or game_state.floor_three_boss_settlement_pending
            or game_state.floor_four_boss_settlement_pending
            or game_state.floor_five_approach_settlement_pending
            or game_state.floor_five_reunion_settlement_pending
        ):
            return OverworldScreen.MAIN
        if game_state.party_state.phase in {
            DungeonPhase.HUB,
            DungeonPhase.PARTY_READY,
        }:
            return OverworldScreen.HUB
        if game_state.party_state.phase is DungeonPhase.EXTRACTION:
            return OverworldScreen.EXTRACTION
        if game_state.party_state.phase is DungeonPhase.OUTING:
            overworld = game_state.overworld_state
            if overworld.active_route_id in {
                "floor_one",
                "floor_two",
                "floor_three",
                "floor_four",
                "floor_five_approach",
                "floor_five_reunion",
            }:
                current_node = get_route_node_spec(
                    overworld.current_route_node_id
                )
                if (
                    current_node.kind is RouteNodeKind.REST
                    and overworld.current_route_node_id
                    not in overworld.resolved_rest_node_ids
                ):
                    return OverworldScreen.REST
                if overworld.current_contextual_route_phase in {
                    ContextualRoutePhase.ENTER_ENCOUNTER,
                    ContextualRoutePhase.RETRY,
                }:
                    return OverworldScreen.MAIN
            return OverworldScreen.OUTING
        return OverworldScreen.MAIN

    def _run_current_encounter(self, *, retry=False):
        view = self.retry_encounter() if retry else self.enter_encounter()
        battle = self._active_battle
        if battle is None or not isinstance(view, BattleView):
            return
        battle_ui = self._battle_ui_factory()
        while True:
            battle_ui.render(view)
            if battle.is_complete:
                if self._active_battle is None:
                    return
                if view.settlement_pending:
                    if not battle_ui.read_settlement_recovery(view):
                        return
                    view = self.recover_battle_settlement()
                else:
                    self.settle_completed_battle()
                    if self._active_battle is None:
                        return
                    view = self.current_view()
                if not isinstance(view, BattleView):
                    return
                continue
            view = self.submit(battle_ui.read_input(view))
            if not isinstance(view, BattleView):
                return

    def _create_active_battle(self, *, ui, tutorial=False, defer_start=False):
        if self._active_battle is not None:
            raise RuntimeError("an encounter is already active")
        self._battle_settlement_pending = False
        if tutorial:
            party_state = self.game_state.party_state
            party_members = self.game_state.active_party_members
            if (
                party_state.phase is not DungeonPhase.OUTING
                or party_state.tutorial_complete
                or len(party_members) != 2
            ):
                self._notice = "Your party is not ready for the tutorial encounter."
                return None
            encounter_id = "dungeon_goblin_trio"
            encounter = get_encounter_spec(encounter_id)
            exp_reward, gold_reward = get_encounter_rewards(encounter_id)
            enemies = tuple(
                self._enemy_factory(archetype_id, tier=0)
                for archetype_id in encounter.enemy_archetype_ids
            )
            checkpoints = tuple(
                member.create_battle_checkpoint() for member in party_members
            )
            try:
                battle_kwargs = {
                    "ui": ui,
                    "encounter_label": "Goblin Trio",
                    "party": party_members[1:],
                }
                if getattr(self, "_capture_opening_results", False):
                    battle_kwargs["capture_opening_results"] = True
                self._active_battle = self._battle_factory(
                    party_members[0],
                    enemies,
                    **battle_kwargs,
                )
            except Exception:
                for member, checkpoint in zip(party_members, checkpoints):
                    member.restore_battle_checkpoint(checkpoint)
                self._active_battle_context = None
                raise
            self._active_battle_context = (
                None,
                encounter_id,
                exp_reward,
                gold_reward,
                party_members,
                checkpoints,
                None,
            )
            return self._active_battle

        overworld = self.game_state.overworld_state
        current_node_id = overworld.current_route_node_id
        current_node = get_route_node_spec(current_node_id)
        if current_node.encounter_id is None:
            self._notice = "No encounter is available here."
            return None
        encounter = get_encounter_spec(current_node.encounter_id)
        exp_reward, gold_reward = get_encounter_rewards(encounter.encounter_id)

        is_floor_one = overworld.active_route_id == "floor_one"
        is_floor_two = overworld.active_route_id == "floor_two"
        is_floor_three = overworld.active_route_id == "floor_three"
        is_floor_four = overworld.active_route_id == "floor_four"
        is_floor_five_approach = overworld.active_route_id == "floor_five_approach"
        is_floor_five_reunion = overworld.active_route_id == "floor_five_reunion"
        is_party_run = (
            is_floor_one
            or is_floor_two
            or is_floor_three
            or is_floor_four
            or is_floor_five_approach
            or is_floor_five_reunion
        )
        party_members = (
            self.game_state.recruited_members
            if is_floor_five_reunion
            else self.game_state.active_party_members
            if is_party_run
            else (self.game_state.player_state,)
        )
        if is_floor_three and current_node.kind is RouteNodeKind.BOSS:
            active_ids = set(self.game_state.party_state.active_drifter_ids)
            party_members += tuple(
                member
                for member in self.game_state.recruited_members
                if member.character.profile.drifter_id not in active_ids
            )
        if is_floor_two and current_node.kind is RouteNodeKind.BOSS:
            helper_id = self.game_state.party_state.floor_two_boss_helper_id
            if helper_id is None:
                self._notice = (
                    "Choose D3 or D4 at the Pre-Boss Rest before entering this boss."
                )
                return None
            helper = create_floor_two_boss_helper(
                helper_id,
                min(member.level_state.current for member in party_members),
            )
            party_members += (helper,)
        checkpoints = tuple(
            member.create_battle_checkpoint() for member in party_members
        )
        if not is_party_run:
            overworld.begin_surface_route()
        tier = (
            3 if is_floor_four or is_floor_five_approach or is_floor_five_reunion else
            2 if is_floor_three else
            1 if is_floor_two else 0
        )
        enemies = tuple(
            self._enemy_factory(archetype_id, tier=tier)
            for archetype_id in encounter.enemy_archetype_ids
        )
        try:
            battle_kwargs = {
                "ui": ui,
                "encounter_label": current_node.display_label,
            }
            if getattr(self, "_capture_opening_results", False):
                battle_kwargs["capture_opening_results"] = True
            if overworld.active_route_id is not None:
                combat_configuration = get_route_spec(
                    overworld.active_route_id
                ).combat_configuration_for(current_node_id)
                if combat_configuration is not None:
                    battle_kwargs["enemy_damage_retained_percent"] = (
                        combat_configuration[0]
                    )
                    battle_kwargs["momentum_enabled"] = combat_configuration[1]
            if encounter.cave_in_power is not None:
                battle_kwargs["cave_in_power"] = encounter.cave_in_power
            if is_party_run:
                battle_kwargs["party"] = party_members[1:]
                battle_kwargs["party_state"] = self.game_state.party_state
                battle_kwargs["smoke_escape_allowed"] = (
                    current_node.kind is not RouteNodeKind.BOSS
                )
            if defer_start:
                battle_kwargs["defer_start"] = True
            self._active_battle = self._battle_factory(
                party_members[0],
                enemies,
                **battle_kwargs,
            )
        except Exception:
            for member, checkpoint in zip(party_members, checkpoints):
                member.restore_battle_checkpoint(checkpoint)
            self._active_battle_context = None
            raise
        self._active_battle_context = (
            current_node_id,
            encounter.encounter_id,
            exp_reward,
            gold_reward,
            party_members,
            checkpoints,
            (
                self.game_state.party_state.carried_items
                if is_party_run
                else None
            ),
        )
        return self._active_battle

    def _finalize_active_battle(self, *, winner=None):
        battle = self._active_battle
        context = self._active_battle_context
        if battle is None or context is None:
            raise RuntimeError("there is no active encounter to finalize")
        (
            current_node_id,
            encounter_id,
            exp_reward,
            gold_reward,
            party_members,
            checkpoints,
            carried_supplies_checkpoint,
        ) = context
        overworld = self.game_state.overworld_state
        if winner is None:
            winner = battle.winner
        if winner == "escaped":
            if (
                overworld.active_route_id
                not in {
                    "floor_one",
                    "floor_two",
                    "floor_three",
                    "floor_four",
                    "floor_five_approach",
                }
                or current_node_id is None
                or not self.game_state.party_state.tutorial_complete
            ):
                raise RuntimeError("Smoke Bomb escape is unavailable in this encounter")
            self._screen = OverworldScreen.MAIN
            self._adventure_text = (
                "The Smoke Bomb ends the encounter. No rewards are earned; "
                "the enemies remain, and your party can prepare and retry."
            )
            self._selected_item_key = None
            self._notice = None
            self._active_battle = None
            self._active_battle_context = None
            return None
        if current_node_id is None and encounter_id == "dungeon_goblin_trio":
            party_state = self.game_state.party_state
            if winner == "player":
                if not self._battle_enemies_are_defeated(battle):
                    raise RuntimeError(
                        "Battle reported victory before every enemy was defeated"
                    )
                if not party_state.begin_extraction(
                    experience=exp_reward,
                    gold=gold_reward,
                    items=dict(get_encounter_item_rewards(encounter_id)),
                ):
                    raise RuntimeError("the tutorial could not enter Extraction")
                self._screen = OverworldScreen.EXTRACTION
                self._adventure_text = (
                    "The Goblin trio is defeated. Return to the hub to secure "
                    "your rewards."
                )
            else:
                if not party_state.reset_failed_tutorial(party_members):
                    raise RuntimeError("the tutorial defeat could not be cleared")
                self._screen = OverworldScreen.PARTY_READY
                self._adventure_text = (
                    "The party was defeated. Your recruited Drifters return fully "
                    "restored; ready again when you are."
                )
            self._selected_item_key = None
            self._notice = None
            self._active_battle = None
            self._active_battle_context = None
            return None

        if overworld.active_route_id == "floor_one":
            self._finalize_floor_one_battle(
                battle,
                winner=winner,
                current_node_id=current_node_id,
                exp_reward=exp_reward,
                gold_reward=gold_reward,
                party_members=party_members,
                checkpoints=checkpoints,
                carried_supplies_checkpoint=carried_supplies_checkpoint,
            )
            return None

        standard_policy = standard_encounter_policy(overworld.active_route_id)
        if standard_policy is not None:
            self._finalize_standard_dungeon_battle(
                battle,
                policy=standard_policy,
                winner=winner,
                current_node_id=current_node_id,
                encounter_id=encounter_id,
                exp_reward=exp_reward,
                gold_reward=gold_reward,
                party_members=party_members,
                checkpoints=checkpoints,
                carried_supplies_checkpoint=carried_supplies_checkpoint,
            )
            return None

        if overworld.active_route_id == "floor_five_approach":
            self._finalize_floor_five_approach_battle(
                battle,
                winner=winner,
                current_node_id=current_node_id,
                encounter_id=encounter_id,
                exp_reward=exp_reward,
                gold_reward=gold_reward,
                party_members=party_members,
                checkpoints=checkpoints,
                carried_supplies_checkpoint=carried_supplies_checkpoint,
            )
            return None

        if overworld.active_route_id == "floor_five_reunion":
            self._finalize_floor_five_reunion_battle(
                battle,
                winner=winner,
                current_node_id=current_node_id,
                encounter_id=encounter_id,
                exp_reward=exp_reward,
                gold_reward=gold_reward,
                party_members=party_members,
                checkpoints=checkpoints,
                carried_supplies_checkpoint=carried_supplies_checkpoint,
            )
            return None

        if winner == "player":
            if not self._battle_enemies_are_defeated(battle):
                raise RuntimeError(
                    "Battle reported victory before every enemy was defeated"
                )
            next_node_id = get_route_successor_id(current_node_id)
            if next_node_id is None:
                raise RuntimeError(
                    "a completed encounter must have an authored successor"
                )
            next_node = get_route_node_spec(next_node_id)
            next_phase = self._contextual_phase_for_node(next_node.kind)
            if encounter_id in self.game_state.world_state.defeated_encounters:
                raise RuntimeError("encounter has already been defeated")
            player = self.game_state.player_state
            growth_points_before = player.growth_points
            secured_experience = self.game_state.party_state.secured_xp_awards(
                (player,),
                exp_reward,
            )[0]
            levels_gained = player.apply_encounter_reward(
                secured_experience,
                gold_reward,
            )
            growth_points_gained = player.growth_points - growth_points_before
            item_rewards = dict(get_encounter_item_rewards(encounter_id))
            if item_rewards:
                self.game_state.party_state.add_shared_items(item_rewards)
            self.game_state.world_state.mark_encounter_defeated(encounter_id)
            overworld.advance_to(next_node_id, contextual_phase=next_phase)
            if next_node.kind is RouteNodeKind.DUNGEON_ENTRANCE:
                if not self.game_state.party_state.arrive_at_hub(player):
                    raise RuntimeError("the party could not arrive at the dungeon hub")
            self._adventure_text = self._victory_adventure_text(
                current_node_id,
                next_node_id,
                exp_reward=secured_experience,
                gold_reward=gold_reward,
                levels_gained=levels_gained,
                growth_points_gained=growth_points_gained,
                resulting_level=player.level_state.current,
                item_rewards=item_rewards,
            )
            self._screen = (
                OverworldScreen.HUB
                if next_node.kind is RouteNodeKind.DUNGEON_ENTRANCE
                else (
                    OverworldScreen.REST
                    if next_node.kind is RouteNodeKind.REST
                    else OverworldScreen.MAIN
                )
            )
        else:
            for member, checkpoint in zip(party_members, checkpoints):
                member.restore_battle_checkpoint(checkpoint)
            overworld.set_contextual_route_phase(ContextualRoutePhase.RETRY)
            self._adventure_text = self.DEFEAT_ADVENTURE_TEXT
        if winner != "player":
            self._screen = OverworldScreen.MAIN
        self._selected_item_key = None
        self._notice = None
        self._active_battle = None
        self._active_battle_context = None
        return None

    def _finalize_standard_dungeon_battle(
        self,
        battle,
        *,
        policy,
        winner,
        current_node_id,
        encounter_id,
        exp_reward,
        gold_reward,
        party_members,
        checkpoints,
        carried_supplies_checkpoint,
    ):
        current_node = get_route_node_spec(current_node_id)
        floor_label = policy.display_label or policy.route_id
        if winner != "player":
            candidate = self.game_state.clone()
            if not candidate.party_state.fail_route_run(
                policy,
                candidate.active_party_members,
                recruited_members=candidate.recruited_members,
            ):
                raise RuntimeError(f"the {floor_label} defeat could not be cleared")
            candidate.refresh_equipment_projection()
            candidate.overworld_state.return_to_surface_entrance()
            self._restore_members(candidate.recruited_members)
            settled = self._persist_outing_terminal_state(
                candidate,
                secured_base_xp=0,
            )
            if settled is None:
                return
            self._publish_saved_candidate(self.game_state, settled)
            self._screen = OverworldScreen.HUB
            self._adventure_text = (
                "The party was defeated. All unsecured XP, gold, items, and "
                "carried supplies were lost. Your recruited party returns "
                "fully restored to the Hub."
            )
        else:
            if not self._battle_enemies_are_defeated(battle):
                raise RuntimeError(
                    "Battle reported victory before every enemy was defeated"
                )
            resolution = RouteSettlementWorkflow.resolve_victory(
                self.game_state,
                node_id=current_node_id,
                encounter_id=encounter_id,
                experience=exp_reward,
                gold=gold_reward,
                tier=policy.standard_encounter_tier,
                save_port=self._save_port_instance(),
                rng=self._run_event_rng,
            )
            result = resolution.result
            if result.status not in {
                RunEventStatus.RESOLVED,
                RunEventStatus.ALREADY_RESOLVED,
            }:
                for member, checkpoint in zip(party_members, checkpoints):
                    member.restore_battle_checkpoint(checkpoint)
                self.game_state.party_state.restore_carried_supplies_checkpoint(
                    carried_supplies_checkpoint
                )
                self.game_state.overworld_state.set_contextual_route_phase(
                    ContextualRoutePhase.RETRY
                )
                self._screen = OverworldScreen.MAIN
                self._adventure_text = (
                    f"{current_node.display_label} is defeated, but its "
                    "rewards could not be saved. Retry the encounter."
                )
                self._notice = (
                    f"The {floor_label} encounter outcome could not be saved."
                )
                self._active_battle = None
                self._active_battle_context = None
                return

            committed = result.game_state
            if current_node.kind is RouteNodeKind.BOSS:
                self._publish_game_state(committed)
                if policy.boss_clear_method is None:
                    raise RuntimeError(
                        f"{policy.route_id} has no authored boss-clear handler"
                    )
                handler = getattr(self, policy.boss_clear_method, None)
                if not callable(handler):
                    raise RuntimeError(
                        f"{policy.route_id} references an unavailable boss-clear handler"
                    )
                handler()
            else:
                self._publish_game_state(committed)
                next_node = get_route_node_spec(resolution.next_node_id)
                self._screen = (
                    OverworldScreen.REST
                    if next_node.kind is RouteNodeKind.REST
                    else OverworldScreen.MAIN
                )
                drop_text = _item_reward_text(
                    dict(result.items),
                    prefix="Items found:",
                )
                self._adventure_text = (
                    f"{current_node.display_label} is defeated. Unsecured "
                    f"rewards: {exp_reward} EXP and {gold_reward} gold. "
                    f"{drop_text} The route continues toward "
                    f"{next_node.display_label}."
                )
                self._notice = None

        self._selected_item_key = None
        self._active_battle = None
        self._active_battle_context = None

    def _finalize_floor_two_battle(
        self,
        battle,
        *,
        winner,
        current_node_id,
        encounter_id,
        exp_reward,
        gold_reward,
        party_members,
        checkpoints,
        carried_supplies_checkpoint,
    ):
        return self._finalize_standard_dungeon_battle(
            battle,
            policy=FLOOR_TWO_RUN,
            winner=winner,
            current_node_id=current_node_id,
            encounter_id=encounter_id,
            exp_reward=exp_reward,
            gold_reward=gold_reward,
            party_members=party_members,
            checkpoints=checkpoints,
            carried_supplies_checkpoint=carried_supplies_checkpoint,
        )

    def _persist_route_completion_candidate(
        self,
        candidate,
        *,
        secured_base_xp,
        retry_text,
        failure_notice,
        success_text,
    ):
        self._restore_members(candidate.recruited_members)
        candidate.refresh_equipment_projection()
        candidate.overworld_state.return_to_surface_entrance()
        saved_state = self._persist_outing_terminal_state(
            candidate,
            secured_base_xp=secured_base_xp,
        )
        if saved_state is None:
            self._screen = OverworldScreen.MAIN
            self._adventure_text = retry_text
            self._notice = failure_notice
            return False

        self._publish_saved_candidate(self.game_state, saved_state)
        self._screen = OverworldScreen.HUB
        self._adventure_text = success_text
        self._notice = None
        return True

    def _finalize_floor_two_boss_clear(self):
        committed = self.game_state
        if not committed.floor_two_boss_settlement_pending:
            self._notice = "That option is not available."
            return False
        settled = committed.clone()
        secured_base_xp = settled.party_state.secured_outing_payout().experience
        if not settled.party_state.complete_floor_two_boss(
            settled.active_party_members,
        ):
            raise RuntimeError("Floor 2 boss rewards could not be secured")
        return self._persist_route_completion_candidate(
            settled,
            secured_base_xp=secured_base_xp,
            retry_text=(
                "The Goblin Lord's victory is saved, but the Hub return could "
                "not be saved. Finalize the Floor 2 clear to retry."
            ),
            failure_notice="The Floor 2 clear could not be saved.",
            success_text=(
                "The Goblin Lord is defeated. Floor 2 is cleared; all run rewards "
                "are secured and your recruited party returns fully restored to the Hub."
            ),
        )

    def _finalize_floor_three_battle(
        self,
        battle,
        *,
        winner,
        current_node_id,
        encounter_id,
        exp_reward,
        gold_reward,
        party_members,
        checkpoints,
        carried_supplies_checkpoint,
    ):
        return self._finalize_standard_dungeon_battle(
            battle,
            policy=FLOOR_THREE_RUN,
            winner=winner,
            current_node_id=current_node_id,
            encounter_id=encounter_id,
            exp_reward=exp_reward,
            gold_reward=gold_reward,
            party_members=party_members,
            checkpoints=checkpoints,
            carried_supplies_checkpoint=carried_supplies_checkpoint,
        )

    def _finalize_floor_four_battle(
        self,
        battle,
        *,
        winner,
        current_node_id,
        encounter_id,
        exp_reward,
        gold_reward,
        party_members,
        checkpoints,
        carried_supplies_checkpoint,
    ):
        return self._finalize_standard_dungeon_battle(
            battle,
            policy=FLOOR_FOUR_RUN,
            winner=winner,
            current_node_id=current_node_id,
            encounter_id=encounter_id,
            exp_reward=exp_reward,
            gold_reward=gold_reward,
            party_members=party_members,
            checkpoints=checkpoints,
            carried_supplies_checkpoint=carried_supplies_checkpoint,
        )

    def _finalize_floor_five_approach_battle(
        self,
        battle,
        *,
        winner,
        current_node_id,
        encounter_id,
        exp_reward,
        gold_reward,
        party_members,
        checkpoints,
        carried_supplies_checkpoint,
    ):
        current_node = get_route_node_spec(current_node_id)
        is_final_encounter = current_node_id == "floor_five_battle_06"
        if winner != "player":
            candidate = self.game_state.clone()
            if not candidate.party_state.fail_floor_five_approach_run(
                candidate.active_party_members,
                recruited_members=candidate.recruited_members,
            ):
                raise RuntimeError("the Floor 5 approach defeat could not be cleared")
            candidate.refresh_equipment_projection()
            candidate.overworld_state.return_to_surface_entrance()
            self._restore_members(candidate.recruited_members)
            settled = self._persist_outing_terminal_state(
                candidate,
                secured_base_xp=0,
            )
            if settled is None:
                return
            self._publish_saved_candidate(self.game_state, settled)
            self._screen = OverworldScreen.HUB
            self._adventure_text = (
                "The party was defeated. All unsecured XP, gold, and items were "
                "lost. The four recruited Drifters return fully restored."
            )
        else:
            if not self._battle_enemies_are_defeated(battle):
                raise RuntimeError(
                    "Battle reported victory before every enemy was defeated"
                )
            if is_final_encounter:
                next_node_id = get_route_successor_id(current_node_id)
                if next_node_id is not None:
                    raise RuntimeError("the Floor V approach must end at encounter 06")
            resolution = RouteSettlementWorkflow.resolve_victory(
                self.game_state,
                node_id=current_node_id,
                encounter_id=encounter_id,
                experience=exp_reward,
                gold=gold_reward,
                tier=3,
                save_port=self._save_port_instance(),
                rng=self._run_event_rng,
                advance_to_successor=not is_final_encounter,
                enemy_drop_tables=tuple(
                    () for _ in get_encounter_spec(encounter_id).enemy_archetype_ids
                ),
            )
            next_node_id = resolution.next_node_id
            next_node = (
                get_route_node_spec(next_node_id)
                if next_node_id is not None
                else None
            )
            result = resolution.result
            if result.status not in {
                RunEventStatus.RESOLVED,
                RunEventStatus.ALREADY_RESOLVED,
            }:
                for member, checkpoint in zip(party_members, checkpoints):
                    member.restore_battle_checkpoint(checkpoint)
                self.game_state.party_state.restore_carried_supplies_checkpoint(
                    carried_supplies_checkpoint
                )
                self.game_state.overworld_state.set_contextual_route_phase(
                    ContextualRoutePhase.RETRY
                )
                self._screen = OverworldScreen.MAIN
                self._adventure_text = (
                    f"{current_node.display_label} is defeated, but its rewards "
                    "could not be saved. Retry the encounter."
                )
                self._notice = "The Floor 5 encounter outcome could not be saved."
                self._active_battle = None
                self._active_battle_context = None
                return

            self._publish_game_state(result.game_state)
            if is_final_encounter:
                self._finalize_floor_five_approach()
            else:
                self._screen = (
                    OverworldScreen.REST
                    if next_node.kind is RouteNodeKind.REST
                    else OverworldScreen.MAIN
                )
                self._adventure_text = (
                    f"{current_node.display_label} is defeated. Unsecured "
                    f"rewards: {exp_reward} EXP and {gold_reward} gold. "
                    f"The route continues toward {next_node.display_label}."
                )
                self._notice = None

        self._selected_item_key = None
        self._active_battle = None
        self._active_battle_context = None

    def _finalize_floor_five_reunion_battle(
        self,
        battle,
        *,
        winner,
        current_node_id,
        encounter_id,
        exp_reward,
        gold_reward,
        party_members,
        checkpoints,
        carried_supplies_checkpoint,
    ):
        if winner != "player":
            candidate = self.game_state.clone()
            if not candidate.party_state.fail_floor_five_reunion_run(
                candidate.recruited_members,
                recruited_members=candidate.recruited_members,
            ):
                raise RuntimeError("the Floor V reunion defeat could not be cleared")
            candidate.refresh_equipment_projection()
            candidate.overworld_state.return_to_surface_entrance()
            self._restore_members(candidate.recruited_members)
            settled = self._persist_outing_terminal_state(
                candidate,
                secured_base_xp=0,
            )
            if settled is None:
                for member, checkpoint in zip(party_members, checkpoints):
                    member.restore_battle_checkpoint(checkpoint)
                self.game_state.party_state.restore_carried_supplies_checkpoint(
                    carried_supplies_checkpoint
                )
                self.game_state.overworld_state.set_contextual_route_phase(
                    ContextualRoutePhase.RETRY
                )
                self._screen = OverworldScreen.MAIN
                self._adventure_text = (
                    "The defeat could not be saved. The arena remains open; "
                    "regroup and try again."
                )
                self._active_battle = None
                self._active_battle_context = None
                return
            self._publish_saved_candidate(self.game_state, settled)
            self._screen = OverworldScreen.HUB
            self._adventure_text = (
                "The Ashen Regent defeats the party. Unsecured rewards are lost; "
                "all four Drifters return restored to the Hub."
            )
            self._notice = None
        else:
            if not self._battle_enemies_are_defeated(battle):
                raise RuntimeError(
                    "Battle reported victory before every enemy was defeated"
                )
            resolution = RouteSettlementWorkflow.resolve_victory(
                self.game_state,
                node_id=current_node_id,
                encounter_id=encounter_id,
                experience=exp_reward,
                gold=gold_reward,
                tier=3,
                save_port=self._save_port_instance(),
                rng=self._run_event_rng,
            )
            result = resolution.result
            if result.status not in {
                RunEventStatus.RESOLVED,
                RunEventStatus.ALREADY_RESOLVED,
            }:
                for member, checkpoint in zip(party_members, checkpoints):
                    member.restore_battle_checkpoint(checkpoint)
                self.game_state.party_state.restore_carried_supplies_checkpoint(
                    carried_supplies_checkpoint
                )
                self.game_state.overworld_state.set_contextual_route_phase(
                    ContextualRoutePhase.RETRY
                )
                self._screen = OverworldScreen.MAIN
                self._adventure_text = (
                    "The Ashen Regent is defeated, but the victory could not be "
                    "saved. Retry the encounter."
                )
                self._notice = "The Ashen Regent victory could not be saved."
                self._active_battle = None
                self._active_battle_context = None
                return
            self._publish_game_state(result.game_state)
            self._finalize_floor_five_reunion()

        self._selected_item_key = None
        self._active_battle = None
        self._active_battle_context = None

    def _finalize_floor_five_approach(self):
        committed = self.game_state
        if not committed.floor_five_approach_settlement_pending:
            self._notice = "That option is not available."
            return False
        settled = committed.clone()
        secured_base_xp = settled.party_state.outing_rewards.experience
        if not settled.party_state.complete_floor_five_approach(
            settled.active_party_members,
        ):
            raise RuntimeError("Floor 5 approach rewards could not be secured")
        settled.story_state.complete_event(M8_ASHEN_ARENA_REVEALED_EVENT_ID)
        return self._persist_route_completion_candidate(
            settled,
            secured_base_xp=secured_base_xp,
            retry_text=(
                "The approach victory is saved, but the Hub return could not "
                "be saved. Finalize the Ashen Vault approach to retry."
            ),
            failure_notice="The Ashen Vault approach could not be saved.",
            success_text=(
                "The Ashen Vault approach is complete. The arena beyond the route "
                "has been revealed; your party returns to the Hub."
            ),
        )

    def _finalize_floor_five_reunion(self):
        committed = self.game_state
        if not committed.floor_five_reunion_settlement_pending:
            self._notice = "That option is not available."
            return False
        settled = committed.clone()
        boss_event = settled.party_state.run_event(
            "floor_five:"
            f"{settled.party_state.floor_five_reunion_run_id}:"
            "floor_five_reunion_battle_01:encounter_rewards"
        )
        if boss_event is None:
            raise RuntimeError("the Ashen Regent reward evidence is missing")
        boss_experience = boss_event["result"]["experience"]
        if not settled.party_state.complete_floor_five_reunion_boss(
            settled.recruited_members,
            boss_experience=boss_experience,
        ):
            raise RuntimeError("the Floor V reunion rewards could not be secured")
        settled.story_state.complete_event("m8_ashen_regent_defeated")
        return self._persist_route_completion_candidate(
            settled,
            secured_base_xp=settled.party_state.outing_rewards.experience,
            retry_text=(
                "The Ashen Regent's victory is saved, but its settlement could "
                "not be saved. Finalize the victory to retry."
            ),
            failure_notice="The Ashen Regent victory could not be finalized.",
            success_text=(
                "The Ashen Regent is defeated. The Floor V clear and Region 2 "
                "unlock are secured; all four Drifters return restored to the Hub."
            ),
        )

    def _finalize_floor_four_boss_clear(self):
        committed = self.game_state
        if not committed.floor_four_boss_settlement_pending:
            self._notice = "That option is not available."
            return False
        settled = committed.clone()
        event = settled.party_state.run_event(
            "floor_four:"
            f"{settled.party_state.floor_four_run_id}:"
            "floor_four_battle_10:encounter_rewards"
        )
        if event is None:
            raise RuntimeError("the Floor 4 boss reward evidence is missing")
        boss_experience = event["result"]["experience"]
        replay_rate = settled.party_state.floor_four_outing_xp_multiplier_percent
        secured_base_xp = (
            settled.party_state.outing_rewards.experience * replay_rate // 100
        )
        if not settled.party_state.complete_floor_four_boss(
            settled.active_party_members,
            boss_experience=boss_experience,
        ):
            raise RuntimeError("Floor 4 boss rewards could not be secured")
        settled.story_state.reveal_knowledge_fact(
            "m8_fact_ashen_vault",
            KnowledgeStatus.RUMORED,
        )
        return self._persist_route_completion_candidate(
            settled,
            secured_base_xp=secured_base_xp,
            retry_text=(
                "The Tidebound Curator's victory is saved, but the Hub return "
                "could not be saved. Finalize the Floor IV clear to retry."
            ),
            failure_notice="The Floor IV clear could not be saved.",
            success_text=(
                "The Tidebound Curator is defeated. Floor IV is cleared; run rewards "
                "are secured and all four recruited Drifters return fully restored. "
                "The Ashen Vault is now rumored."
            ),
        )

    def _finalize_floor_three_boss_clear(self):
        committed = self.game_state
        if not committed.floor_three_boss_settlement_pending:
            self._notice = "That option is not available."
            return False
        settled = committed.clone()
        event = settled.party_state.run_event(
            "floor_three:"
            f"{settled.party_state.floor_three_run_id}:"
            "floor_three_battle_10:encounter_rewards"
        )
        if event is None:
            raise RuntimeError("the Floor 3 boss reward evidence is missing")
        boss_experience = event["result"]["experience"]
        party_state = settled.party_state
        pre_boss_experience = party_state.outing_rewards.experience - boss_experience
        replay_rate = party_state.floor_three_outing_xp_multiplier_percent
        secured_base_xp = (
            pre_boss_experience * replay_rate // (100 * 2) * 2
            + boss_experience * replay_rate // (100 * 4) * 4
        )
        if not settled.party_state.complete_floor_three_boss(
            settled.recruited_members,
            boss_experience=boss_experience,
        ):
            raise RuntimeError("Floor 3 boss rewards could not be secured")
        return self._persist_route_completion_candidate(
            settled,
            secured_base_xp=secured_base_xp,
            retry_text=(
                "The Floor 3 boss victory is saved, but the Hub return could "
                "not be saved. Finalize the Floor 3 clear to retry."
            ),
            failure_notice="The Floor 3 clear could not be saved.",
            success_text=(
                "The Floor 3 boss is defeated. Floor 3 is cleared; rewards are "
                "secured and all four recruited Drifters return fully restored to the Hub."
            ),
        )

    def _finalize_floor_one_battle(
        self,
        battle,
        *,
        winner,
        current_node_id,
        exp_reward,
        gold_reward,
        party_members,
        checkpoints,
        carried_supplies_checkpoint,
    ):
        party_state = self.game_state.party_state
        overworld = self.game_state.overworld_state
        current_node = get_route_node_spec(current_node_id)

        if winner == "player":
            if not self._battle_enemies_are_defeated(battle):
                raise RuntimeError(
                    "Battle reported victory before every enemy was defeated"
                )
            if current_node.kind is RouteNodeKind.BOSS:
                boss_items = dict(
                    get_encounter_item_rewards(current_node.encounter_id)
                )
                candidate = self.game_state.clone()
                candidate_party = candidate.party_state
                candidate_party._mark_encounter_progress()
                candidate_party.add_floor_one_rewards(
                    experience=exp_reward,
                    gold=gold_reward,
                    items=boss_items,
                )
                secured_items = dict(candidate_party.outing_rewards.items)
                secured_base_xp = candidate_party.secured_outing_payout().experience
                if not candidate_party.complete_floor_one_boss(
                    candidate.active_party_members,
                ):
                    raise RuntimeError("Floor 1 boss rewards could not be secured")
                self._restore_members(candidate.recruited_members)
                candidate.refresh_equipment_projection()
                candidate.overworld_state.return_to_surface_entrance()
                saved_state = self._persist_outing_terminal_state(
                    candidate,
                    secured_base_xp=secured_base_xp,
                )
                if saved_state is None:
                    return
                self._publish_saved_candidate(self.game_state, saved_state)
                self._screen = OverworldScreen.HUB
                self._adventure_text = (
                    f"Victory over {current_node.display_label} clears Floor 1; all run "
                    + "rewards are secured and your recruited party returns to the Hub. "
                    + _item_reward_text(secured_items, prefix="Items secured:")
                )
            else:
                item_rewards = dict(
                    get_encounter_item_rewards(current_node.encounter_id)
                )
                candidate = self.game_state.clone()
                candidate.party_state._mark_encounter_progress()
                candidate.party_state.add_floor_one_rewards(
                    experience=exp_reward,
                    gold=gold_reward,
                    items=item_rewards,
                )
                next_node_id = get_route_successor_id(current_node_id)
                if next_node_id is None:
                    raise RuntimeError(
                        "a Floor 1 encounter must have an authored successor"
                    )
                next_node = get_route_node_spec(next_node_id)
                candidate.overworld_state.advance_to(
                    next_node_id,
                    contextual_phase=self._contextual_phase_for_node(
                        next_node.kind
                    ),
                )
                try:
                    saved = self._save_port_instance().save(candidate)
                except (OSError, SavePortError, TypeError, ValueError):
                    saved = None
                if saved is None or saved.status is not SaveLoadStatus.SAVED:
                    for member, checkpoint in zip(party_members, checkpoints):
                        member.restore_battle_checkpoint(checkpoint)
                    self.game_state.party_state.restore_carried_supplies_checkpoint(
                        carried_supplies_checkpoint
                    )
                    self.game_state.overworld_state.set_contextual_route_phase(
                        ContextualRoutePhase.RETRY
                    )
                    self._screen = OverworldScreen.MAIN
                    self._adventure_text = (
                        f"{current_node.display_label} is defeated, but its "
                        "rewards could not be saved. Retry the encounter."
                    )
                    self._notice = (
                        "The Floor 1 encounter outcome could not be saved."
                    )
                    self._selected_item_key = None
                    self._active_battle = None
                    self._active_battle_context = None
                    return
                self._publish_saved_candidate(self.game_state, candidate)
                self._screen = (
                    OverworldScreen.REST
                    if next_node.kind is RouteNodeKind.REST
                    else OverworldScreen.MAIN
                )
                self._adventure_text = (
                    f"{current_node.display_label} is defeated. Unsecured "
                    f"rewards: {exp_reward} EXP and {gold_reward} gold. "
                    f"{_item_reward_text(item_rewards)} "
                    f"The route continues toward {next_node.display_label}."
                )
        else:
            candidate = self.game_state.clone()
            if not candidate.party_state.fail_floor_one_run(
                candidate.active_party_members,
                recruited_members=candidate.recruited_members,
            ):
                raise RuntimeError("the Floor 1 defeat could not be cleared")
            candidate.refresh_equipment_projection()
            candidate.overworld_state.return_to_surface_entrance()
            self._restore_members(candidate.recruited_members)
            saved_state = self._persist_outing_terminal_state(
                candidate,
                secured_base_xp=0,
            )
            if saved_state is None:
                return
            self._publish_saved_candidate(self.game_state, saved_state)
            self._screen = OverworldScreen.HUB
            self._adventure_text = (
                "The party was defeated. All unsecured XP, gold, and items "
                "were lost. Your recruited party returns fully restored to the Hub."
            )

        self._selected_item_key = None
        self._active_battle = None
        self._active_battle_context = None

    def _open_current_rest(self):
        reason = self.rest_availability(operation="recover")
        if reason is not None:
            self._notice = reason
            return
        self._screen = OverworldScreen.REST

    def resolve_rest(self, *, recover):
        """Resolve the active authored Rest without relying on UI navigation."""
        reason = self.rest_availability(
            operation="recover" if recover else "continue"
        )
        if reason is not None:
            self._notice = reason
            return
        overworld = self.game_state.overworld_state
        current_node_id = overworld.current_route_node_id
        current_node = get_route_node_spec(current_node_id)

        next_node_id = get_route_successor_id(current_node_id)
        if next_node_id is None:
            self._notice = "That Rest has no available successor."
            return
        self._presentation_revision += 1
        next_node = get_route_node_spec(next_node_id)
        next_phase = self._contextual_phase_for_node(next_node.kind)

        if overworld.active_route_id in {"floor_four", "floor_five_approach"}:
            candidate = self.game_state.clone()
            if recover:
                for member in candidate.active_party_members:
                    member.health.heal(member.health.maximum)
                    member.mana_resource.restore(member.mana_resource.maximum)
                candidate.party_state.secure_outing_equipment()
            candidate.overworld_state.record_resolved_rest_node(current_node_id)
            candidate.overworld_state.advance_to(
                next_node_id,
                contextual_phase=next_phase,
            )
            try:
                saved = self._save_port_instance().save(candidate)
            except (OSError, SavePortError, TypeError, ValueError):
                saved = None
            if saved is None or saved.status is not SaveLoadStatus.SAVED:
                self._notice = "The Rest transition could not be saved. Nothing changed."
                return
            self._publish_saved_candidate(self.game_state, candidate)
            self._screen = OverworldScreen.MAIN
            self._notice = None
            if recover:
                self._adventure_text = (
                    f"You recover at {current_node.display_label}. HP and Mana "
                    f"are fully restored. The route continues toward "
                    f"{next_node.display_label}."
                )
            else:
                self._adventure_text = (
                    f"You continue from {current_node.display_label} without "
                    f"resting. The route continues toward {next_node.display_label}."
                )
            return

        if recover:
            members = (self.game_state.player_state,)
            if overworld.active_route_id in {
                "floor_one",
                "floor_two",
                "floor_three",
                "floor_four",
                "floor_five_approach",
            }:
                members = self.game_state.active_party_members
            for member in members:
                member.health.heal(member.health.maximum)
                member.mana_resource.restore(member.mana_resource.maximum)

            if overworld.active_route_id in {
                "floor_one",
                "floor_two",
                "floor_three",
            }:
                self.game_state.party_state.secure_outing_equipment()
                self._screen = OverworldScreen.REST
                self._notice = None
                self._adventure_text = (
                    f"You recover at {current_node.display_label}. HP and Mana "
                    "are fully restored. You may continue or extract."
                )
                return

        if (
            overworld.active_route_id
            in {"floor_one", "floor_two", "floor_three", "floor_four"}
            and not self._persist_route_rest_fallback()
        ):
            return

        overworld.record_resolved_rest_node(current_node_id)
        overworld.advance_to(next_node_id, contextual_phase=next_phase)
        self._screen = OverworldScreen.MAIN
        self._selected_item_key = None
        self._notice = None
        if recover:
            self._adventure_text = (
                f"You rest at {current_node.display_label}. HP and Mana are "
                f"fully restored. The route continues toward "
                f"{next_node.display_label}."
            )
        else:
            self._adventure_text = (
                f"You continue from {current_node.display_label} without "
                f"resting. The route continues toward "
                f"{next_node.display_label}."
            )

    @staticmethod
    def _battle_enemies_are_defeated(battle):
        enemies = getattr(battle, "enemies", None)
        if enemies is None:
            raise RuntimeError(
                "a winning Battle must expose its canonical enemy tuple"
            )
        if not enemies:
            raise RuntimeError(
                "a winning Battle must expose at least one enemy"
            )
        return all(not enemy.is_alive() for enemy in enemies)

    @staticmethod
    def _contextual_phase_for_node(node_kind):
        if node_kind in {RouteNodeKind.COMBAT, RouteNodeKind.BOSS}:
            return ContextualRoutePhase.ENTER_ENCOUNTER
        return ContextualRoutePhase.NONE

    @staticmethod
    def _victory_adventure_text(
        completed_node_id,
        next_node_id,
        *,
        exp_reward,
        gold_reward,
        levels_gained,
        growth_points_gained,
        resulting_level,
        item_rewards=(),
    ):
        completed = get_route_node_spec(completed_node_id).display_label
        next_node = get_route_node_spec(next_node_id).display_label
        lines = [
            f"{completed} is defeated.",
            f"Rewards: {exp_reward} EXP and {gold_reward} gold.",
        ]
        if item_rewards:
            lines.append(_item_reward_text(item_rewards))
        if levels_gained == 1:
            point_label = (
                "Growth Point"
                if growth_points_gained == 1
                else "Growth Points"
            )
            lines.append(
                f"Level up! Reached Level {resulting_level} and gained "
                f"{growth_points_gained} {point_label}."
            )
        elif levels_gained > 1:
            point_label = (
                "Growth Point"
                if growth_points_gained == 1
                else "Growth Points"
            )
            lines.append(
                f"Level up! Gained {levels_gained} levels, reached "
                f"Level {resulting_level}, and gained "
                f"{growth_points_gained} {point_label}."
            )
        lines.append(f"The route continues toward {next_node}.")
        return " ".join(lines)

    @staticmethod
    def _unavailable_action_message(action):
        if action in {
            OverworldAction.CRAFT,
            OverworldAction.USE,
            OverworldAction.SAVE,
            OverworldAction.LOAD,
        }:
            return "That feature is not yet available."
        return "That option is not available."


def _display_item_name(item_id):
    return " ".join(
        word[:1].upper() + word[1:]
        for word in item_id.split("_")
    )


def _item_reward_text(items, *, prefix="Items:"):
    pairs = items.items() if isinstance(items, dict) else items
    readable = tuple(
        f"{quantity} {_display_item_name(item_id)}"
        for item_id, quantity in sorted(pairs)
        if quantity
    )
    if not readable:
        return f"{prefix} none."
    return f"{prefix} {', '.join(readable)}."
