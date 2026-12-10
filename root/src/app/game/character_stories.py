"""Eligibility rules for the finite M8 optional story scenes."""

from dataclasses import dataclass
from enum import StrEnum

from app.content.m8_story_scenes import M8_PAIR_SCENE_BY_PAIR
from app.game.party_state import DungeonPhase
from app.presentation.overworld_models import OverworldScreen


M8_AZH_ARCHIVE_MEMORY_ID = "m8_azh_archive_memory"
M8_RELIQUARY_ECHO_EVENT_ID = "m8_story_reliquary_echo"
M8_RELIQUARY_ECHO_SCENE_ID = "m8_reliquary_echo_scene"


class StoryCompletionStatus(StrEnum):
    COMPLETED = "completed"
    ALREADY_COMPLETED = "already_completed"
    INVALID_SCENE = "invalid_scene"
    INVALID_CHOICE = "invalid_choice"
    UNAVAILABLE = "unavailable"
    SAVE_FAILED = "save_failed"


@dataclass(frozen=True)
class StoryCompletionResult:
    status: StoryCompletionStatus
    game_state: object
    response_text: str | None = None


def eligible_m8_story_scene_ids(game_state):
    story = game_state.story_state
    completed = set(story.completed_events)
    party = game_state.party_state
    overworld = game_state.overworld_state

    if (
        party.phase is DungeonPhase.OUTING
        and overworld.active_route_id == "floor_four"
        and overworld.current_route_node_id == "floor_four_rest_midpoint"
        and "floor_four_rest_midpoint" not in overworld.resolved_rest_node_ids
    ):
        scenes = []
        active_pair = tuple(sorted(party.active_drifter_ids))
        pair_scene_id = M8_PAIR_SCENE_BY_PAIR.get(active_pair)
        if pair_scene_id is not None and pair_scene_id not in completed:
            scenes.append(pair_scene_id)
        if (
            "azhvielle" in party.active_drifter_ids
            and M8_AZH_ARCHIVE_MEMORY_ID not in completed
        ):
            scenes.append(M8_AZH_ARCHIVE_MEMORY_ID)
        return tuple(scenes)

    if (
        party.phase is DungeonPhase.HUB
        and M8_RELIQUARY_ECHO_EVENT_ID in completed
        and M8_RELIQUARY_ECHO_SCENE_ID not in completed
    ):
        return (M8_RELIQUARY_ECHO_SCENE_ID,)

    return ()


def available_m8_story_scene_ids(game_state, screen):
    screen = OverworldScreen(screen)
    eligible = eligible_m8_story_scene_ids(game_state)
    if screen is OverworldScreen.REST:
        return tuple(
            scene_id
            for scene_id in eligible
            if scene_id != M8_RELIQUARY_ECHO_SCENE_ID
        )
    if screen is OverworldScreen.HUB:
        return tuple(
            scene_id
            for scene_id in eligible
            if scene_id == M8_RELIQUARY_ECHO_SCENE_ID
        )
    return ()


def complete_m8_story_scene(game_state, scene_id, choice_id, *, save_port):
    from app.content.m8_story_scenes import format_story_scene, get_story_scene
    from app.game.game_state import GameState
    from app.game.story_state import KnowledgeStatus
    from app.persistence.save_port_contract import SaveLoadStatus, SavePortError

    if not isinstance(game_state, GameState):
        raise TypeError("game_state must be a GameState")
    try:
        scene = get_story_scene(scene_id)
    except (TypeError, ValueError):
        return StoryCompletionResult(StoryCompletionStatus.INVALID_SCENE, game_state)
    if scene_id in game_state.story_state.completed_events:
        return StoryCompletionResult(
            StoryCompletionStatus.ALREADY_COMPLETED,
            game_state,
        )
    if scene_id not in eligible_m8_story_scene_ids(game_state):
        return StoryCompletionResult(StoryCompletionStatus.UNAVAILABLE, game_state)

    choice = None
    if scene.choices:
        for item in scene.choices:
            if item.choice_id == choice_id:
                choice = item
                break
        if choice is None:
            return StoryCompletionResult(
                StoryCompletionStatus.INVALID_CHOICE,
                game_state,
            )
        response = choice.response
    else:
        if choice_id is not None:
            return StoryCompletionResult(
                StoryCompletionStatus.INVALID_CHOICE,
                game_state,
            )
        response = scene.completion_response

    candidate = game_state.clone()
    candidate.story_state.complete_event(scene_id)
    if choice is not None:
        candidate.story_state.record_decision(
            f"m8_story_choice_{scene_id}", choice.choice_id
        )
    if scene_id == M8_AZH_ARCHIVE_MEMORY_ID:
        candidate.story_state.reveal_knowledge_fact(
            "m8_fact_ashen_regent",
            KnowledgeStatus.CONFIRMED,
        )
    try:
        result = save_port.save(candidate)
    except (OSError, SavePortError, TypeError, ValueError):
        result = None
    if result is None or result.status is not SaveLoadStatus.SAVED:
        return StoryCompletionResult(StoryCompletionStatus.SAVE_FAILED, game_state)
    return StoryCompletionResult(
        StoryCompletionStatus.COMPLETED,
        candidate,
        format_story_scene(scene, response=response),
    )


__all__ = (
    "M8_AZH_ARCHIVE_MEMORY_ID",
    "M8_RELIQUARY_ECHO_EVENT_ID",
    "M8_RELIQUARY_ECHO_SCENE_ID",
    "StoryCompletionResult",
    "StoryCompletionStatus",
    "available_m8_story_scene_ids",
    "complete_m8_story_scene",
    "eligible_m8_story_scene_ids",
)
