"""Story scenes and permanent-discovery interaction workflows."""

from dataclasses import dataclass

from app.commands.overworld import OverworldAction
from app.content.catalog import (
    get_permanent_discovery_search_source_at,
    get_permanent_discovery_source,
)
from app.content.m8_story_scenes import format_story_scene, get_story_scene
from app.game.character_stories import (
    M8_AZH_ARCHIVE_MEMORY_ID,
    M8_RELIQUARY_ECHO_SCENE_ID,
    available_m8_story_scene_ids,
)
from app.game.permanent_discovery import (
    DiscoveryClaimStatus,
    PermanentDiscoveryService,
)
from app.game.run_events import RunEventService, RunEventStatus
from app.game.story_state import KnowledgeStatus
from app.iteration import first_or_none
from app.persistence.save_port_contract import SaveLoadStatus, SavePortError
from app.presentation.overworld_models import OverworldScreen


UNHANDLED = object()


@dataclass(frozen=True)
class StoryDiscoveryUpdate:
    game_state: object
    screen: OverworldScreen
    adventure_text: str | None
    notice: str | None
    publish_candidate: bool = False


class StoryDiscoveryWorkflow:
    """Own story/discovery interaction state while delegating durable rules."""

    def __init__(self):
        self.discovery_source_id = None
        self.discovery_target_id = None
        self.story_scene_id = None
        self.story_return_screen = None
        self.story_scene_completed = False

    @staticmethod
    def _update(game_state, screen, adventure_text, notice, *, publish=False):
        return StoryDiscoveryUpdate(game_state, screen, adventure_text, notice, publish)

    @staticmethod
    def discovery_name(source):
        return {
            "ancient_well": "Ancient Well",
            "forgotten_altar": "Forgotten Altar",
            "spirit_relic": "Spirit Relic",
        }[source.discovery_type.value]

    @staticmethod
    def discovery_reward(source):
        return {
            "ancient_well": f"+{source.amount} Max HP",
            "forgotten_altar": f"+{source.amount} Max Mana",
            "spirit_relic": f"+{source.amount} Growth Points",
        }[source.discovery_type.value]

    @staticmethod
    def floor_display(floor_id):
        return {
            "floor_two": "Floor II",
            "floor_four": "Floor IV",
            "floor_five": "Floor V",
        }.get(floor_id, "dungeon")

    def dispatch_discovery_action(self, game_state, screen, action, adventure_text):
        if action not in {OverworldAction.SEARCH_SITE, OverworldAction.CLAIM_DISCOVERY}:
            return UNHANDLED
        overworld = game_state.overworld_state
        party = game_state.party_state
        source = get_permanent_discovery_search_source_at(
            overworld.active_route_id,
            overworld.current_route_node_id,
        )
        if screen is not OverworldScreen.REST or party.phase.value != "outing" or source is None:
            return self._update(game_state, screen, adventure_text, "That discovery is not available here.")
        source_id = source.source_id
        discovered = source_id in game_state.world_state.discovered_permanent_discovery_sources
        claimed = source_id in game_state.world_state.permanent_discovery_claims
        if action is OverworldAction.SEARCH_SITE:
            already_searched = any(
                event["run_id"] == party.active_run_id
                and event["node_id"] == overworld.current_route_node_id
                and event["kind"] == "discovery_search"
                for event in party.resolved_run_events
            )
            if discovered or claimed or already_searched:
                return self._update(game_state, screen, adventure_text, "This site has already been searched in this run.")
            self.discovery_source_id = source_id
            self.discovery_target_id = None
            return self._update(
                game_state,
                OverworldScreen.DISCOVERY_SEARCHERS,
                f"Choose an active Drifter to search the {self.discovery_name(source)}. Their Intuition affects the search.",
                None,
            )
        if claimed or not discovered:
            return self._update(game_state, screen, adventure_text, "There is no unclaimed discovery here.")
        self.discovery_source_id = source_id
        self.discovery_target_id = None
        return self._update(
            game_state,
            OverworldScreen.DISCOVERY_TARGETS,
            f"The {self.discovery_name(source)} is revealed. Choose one active Drifter to receive its permanent {self.discovery_reward(source)}.",
            None,
        )

    def dispatch_story_action(self, game_state, screen, action, *, save_port):
        requested_scene = {
            OverworldAction.OPEN_ARCHIVE_MEMORY: M8_AZH_ARCHIVE_MEMORY_ID,
            OverworldAction.OPEN_RELIQUARY_ECHO: M8_RELIQUARY_ECHO_SCENE_ID,
        }.get(action)
        if action is OverworldAction.OPEN_PAIR_STORY:
            requested_scene = first_or_none(
                scene_id for scene_id in available_m8_story_scene_ids(game_state, screen)
                if scene_id.startswith("m8_pair_scene_")
            )
        if action in {
            OverworldAction.OPEN_PAIR_STORY,
            OverworldAction.OPEN_ARCHIVE_MEMORY,
            OverworldAction.OPEN_RELIQUARY_ECHO,
        }:
            if requested_scene not in available_m8_story_scene_ids(game_state, screen):
                return self._update(game_state, screen, None, "That story is not available here.")
            scene = get_story_scene(requested_scene)
            self.story_scene_id = requested_scene
            self.story_return_screen = screen
            self.story_scene_completed = False
            return self._update(
                game_state,
                OverworldScreen.STORY_SCENE,
                format_story_scene(scene),
                None,
            )
        if action in {
            OverworldAction.STORY_CHOICE_ONE,
            OverworldAction.STORY_CHOICE_TWO,
            OverworldAction.STORY_CONTINUE,
        }:
            return self.complete_story(game_state, screen, action, save_port=save_port)
        return UNHANDLED

    def complete_story(self, game_state, screen, action, *, save_port):
        scene_id = self.story_scene_id
        if screen is not OverworldScreen.STORY_SCENE or scene_id is None:
            return self._update(game_state, screen, None, "That story choice is not available.")
        scene = get_story_scene(scene_id)
        if (
            self.story_scene_completed
            or scene_id in game_state.story_state.completed_events
            or scene_id not in available_m8_story_scene_ids(game_state, self.story_return_screen)
        ):
            return self._update(game_state, screen, None, "That story has already ended.")
        choice_index = {
            OverworldAction.STORY_CHOICE_ONE: 0,
            OverworldAction.STORY_CHOICE_TWO: 1,
        }.get(action)
        if choice_index is None:
            if action is not OverworldAction.STORY_CONTINUE or scene.choices:
                return self._update(game_state, screen, None, "That story choice is not available.")
            choice = None
            response = scene.completion_response
        else:
            if choice_index >= len(scene.choices):
                return self._update(game_state, screen, None, "That story choice is not available.")
            choice = scene.choices[choice_index]
            response = choice.response

        candidate = game_state.clone()
        candidate.story_state.complete_event(scene_id)
        if choice is not None:
            candidate.story_state.record_decision(f"m8_story_choice_{scene_id}", choice.choice_id)
        if scene_id == M8_AZH_ARCHIVE_MEMORY_ID:
            candidate.story_state.reveal_knowledge_fact("m8_fact_ashen_regent", KnowledgeStatus.CONFIRMED)
        try:
            result = save_port.save(candidate)
        except (OSError, SavePortError, TypeError, ValueError):
            result = None
        if result is None or result.status is not SaveLoadStatus.SAVED:
            return self._update(game_state, screen, None, "The story could not be saved. Nothing changed.")
        self.story_scene_completed = True
        return self._update(
            candidate,
            screen,
            format_story_scene(scene, response=response),
            None,
            publish=True,
        )

    def close_story(self, screen):
        next_screen = self.story_return_screen or OverworldScreen.HUB
        self.story_scene_id = None
        self.story_return_screen = None
        self.story_scene_completed = False
        return next_screen

    def select_searcher(self, game_state, view, session_input, *, save_port, rng=None):
        if (
            view.screen is not OverworldScreen.DISCOVERY_SEARCHERS
            or self.discovery_source_id is None
            or not any(choice.drifter_id == session_input.drifter_id for choice in view.discovery_choices)
        ):
            return self._update(game_state, view.screen, None, "That searcher is not available.")
        source = get_permanent_discovery_source(self.discovery_source_id)
        source_floor_id = game_state.party_state.active_run_floor_id
        if rng is None:
            from app import randomness

            rng = randomness
        try:
            result = RunEventService(save_port=save_port, rng=rng).search_discovery(
                game_state,
                node_id=game_state.overworld_state.current_route_node_id,
                searcher_drifter_id=session_input.drifter_id,
                source=source,
            )
        except (OSError, SavePortError, TypeError, ValueError):
            result = None
        if result is None or result.status is RunEventStatus.SAVE_FAILED:
            return self._update(game_state, OverworldScreen.REST, None, "The search could not be saved. Nothing changed.")
        if result.status is RunEventStatus.INVALID_TARGET:
            return self._update(game_state, view.screen, None, "Only an active Drifter can search this site.")
        if result.status is RunEventStatus.INVALID_SOURCE:
            return self._update(game_state, OverworldScreen.REST, None, "This discovery source is unavailable.")
        if result.status is RunEventStatus.ALREADY_FOUND:
            return self._update(
                result.game_state,
                OverworldScreen.DISCOVERY_TARGETS,
                f"The {self.discovery_name(source)} is already revealed. Choose one active Drifter to receive its permanent {self.discovery_reward(source)}.",
                None,
            )
        if result.status not in {RunEventStatus.RESOLVED, RunEventStatus.ALREADY_RESOLVED}:
            return self._update(game_state, OverworldScreen.REST, None, "The search could not be completed.")
        if result.found:
            return self._update(
                result.game_state,
                OverworldScreen.DISCOVERY_TARGETS,
                f"You found the {self.discovery_name(source)}. Choose one active Drifter to receive its permanent {self.discovery_reward(source)}.",
                None,
            )
        self.discovery_source_id = None
        return self._update(
            result.game_state,
            OverworldScreen.REST,
            None,
            f"The search found nothing. This site cannot be searched again until a later {self.floor_display(source_floor_id)} run.",
        )

    def select_target(self, game_state, view, session_input):
        if (
            view.screen is not OverworldScreen.DISCOVERY_TARGETS
            or self.discovery_source_id is None
            or not any(choice.drifter_id == session_input.drifter_id for choice in view.discovery_choices)
        ):
            return self._update(game_state, view.screen, None, "Only an active Drifter can receive this discovery.")
        target = game_state.member_for_drifter_id(session_input.drifter_id)
        self.discovery_target_id = session_input.drifter_id
        source = get_permanent_discovery_source(self.discovery_source_id)
        return self._update(
            game_state,
            OverworldScreen.DISCOVERY_CONFIRMATION,
            f"Consume the {self.discovery_name(source)} for {target.character.full_display_name}? This permanently grants {self.discovery_reward(source)} to that Drifter only.",
            None,
        )

    def confirm_claim(self, game_state, screen, *, save_port, adventure_text=None):
        if (
            screen is not OverworldScreen.DISCOVERY_CONFIRMATION
            or self.discovery_source_id is None
            or self.discovery_target_id is None
        ):
            return self._update(game_state, screen, adventure_text, "That discovery claim is not available.")
        source = get_permanent_discovery_source(self.discovery_source_id)
        try:
            result = PermanentDiscoveryService((source,), save_port=save_port).consume(
                game_state,
                source.source_id,
                self.discovery_target_id,
                confirmed=True,
            )
        except (OSError, SavePortError, TypeError, ValueError):
            result = None
        if result is not None and result.status is DiscoveryClaimStatus.CLAIMED:
            target = result.game_state.member_for_drifter_id(self.discovery_target_id)
            self.discovery_source_id = None
            self.discovery_target_id = None
            return self._update(
                result.game_state,
                OverworldScreen.REST,
                None,
                f"{self.discovery_name(source)} claimed by {target.character.full_display_name}: {self.discovery_reward(source)}.",
            )
        if result is not None and result.status is DiscoveryClaimStatus.SAVE_FAILED:
            return self._update(game_state, screen, adventure_text, "The discovery could not be saved. Nothing changed.")
        self.discovery_source_id = None
        self.discovery_target_id = None
        return self._update(game_state, OverworldScreen.REST, None, "That discovery is no longer available.")

    def cancel_discovery(self):
        self.discovery_source_id = None
        self.discovery_target_id = None

    def cancel_claim(self):
        self.discovery_target_id = None

    def cancel_search(self):
        self.cancel_discovery()
