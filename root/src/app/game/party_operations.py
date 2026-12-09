from app.content.catalog import get_drifter_spec
from app.game.game_state import GameState
from app.game.recruitment import available_recruitment_event
from app.persistence.save_port_contract import SaveLoadStatus, SavePortError
from app.player.player_state import PlayerState


def party_roster(game_state):
    """Return recruited IDs, active IDs, bench IDs and the temporary helper ID."""
    _require_game_state(game_state)
    recruited_ids = tuple(
        member.character.profile.drifter_id
        for member in game_state.recruited_members
    )
    active_ids = game_state.party_state.active_drifter_ids
    return (
        recruited_ids,
        active_ids,
        tuple(
            drifter_id for drifter_id in recruited_ids if drifter_id not in active_ids
        ),
        game_state.party_state.floor_two_boss_helper_id,
    )


def recruitment_offer(game_state):
    """Return event ID, eligible Drifter IDs, cost and affordability."""
    _require_game_state(game_state)
    event = available_recruitment_event(game_state)
    if event is None:
        return None
    members = (game_state.player_state,) + game_state.party_state.companions
    recruited_ids = set()
    for member in members:
        profile = member.character.profile
        drifter_id = getattr(profile, "drifter_id", None)
        if drifter_id is None:
            return None
        recruited_ids.add(drifter_id)
    candidates = tuple(
        drifter_id
        for drifter_id in event.candidate_drifter_ids
        if drifter_id not in recruited_ids
    )
    if not candidates:
        return None
    return (
        event.event_id,
        candidates,
        event.cost,
        game_state.party_state.shared_gold >= event.cost,
    )


def recruit_drifter(game_state, event_id, drifter_id, *, save_port=None):
    """Return status, resulting state, authored event and recruited ID."""
    _require_game_state(game_state)
    offer = recruitment_offer(game_state)
    if (
        offer is None
        or event_id != offer[0]
        or drifter_id not in offer[1]
    ):
        return ("unavailable", game_state, None, None)
    event = available_recruitment_event(game_state)
    if game_state.party_state.shared_gold < event.cost:
        return (
            "insufficient_gold",
            game_state,
            event,
            drifter_id,
        )

    spec = get_drifter_spec(drifter_id)
    companion = PlayerState(spec.create_character())
    if event.route_id == "floor_two":
        candidate = game_state.clone()
        target_level = min(
            member.level_state.current for member in candidate.active_party_members
        )
        while companion.level_state.current < target_level:
            companion.gain_experience(companion.level_state.next_threshold)
        recruited = candidate.party_state.recruit_floor_two_companion(
            companion,
            recruited_ids=tuple(
                member.character.profile.drifter_id
                for member in candidate.recruited_members
            ),
            cost=event.cost,
        )
        if not recruited:
            return (
                "insufficient_gold",
                game_state,
                event,
                drifter_id,
            )
        candidate.story_state.complete_event(event.event_id)
        return _save_recruitment_candidate(
            game_state, candidate, event, drifter_id, save_port
        )

    if event.event_id == "floor_two_hub_recruitment":
        candidate = game_state.clone()
        recruited = candidate.party_state.recruit_companion(
            candidate.player_state,
            companion,
            cost=event.cost,
        )
        if not recruited:
            return (
                "insufficient_gold",
                game_state,
                event,
                drifter_id,
            )
        return _save_recruitment_candidate(
            game_state, candidate, event, drifter_id, save_port
        )

    try:
        recruited = game_state.party_state.recruit_companion(
            game_state.player_state,
            companion,
            cost=event.cost,
        )
    except (TypeError, ValueError):
        return (
            "unavailable",
            game_state,
            event,
            drifter_id,
        )
    if not recruited:
        return (
            "insufficient_gold",
            game_state,
            event,
            drifter_id,
        )
    game_state.story_state.complete_event(event.event_id)
    return (
        "recruited",
        game_state,
        event,
        drifter_id,
    )


def select_active_party(game_state, drifter_ids):
    _require_game_state(game_state)
    game_state.party_state.select_active_pair(
        drifter_ids,
        recruited_ids=tuple(
            member.character.profile.drifter_id
            for member in game_state.recruited_members
        ),
    )
    return game_state.party_state.active_drifter_ids


def _save_recruitment_candidate(
    original_game,
    candidate,
    event,
    drifter_id,
    save_port,
):
    if save_port is None:
        return (
            "save_failed",
            original_game,
            event,
            drifter_id,
        )
    try:
        save_result = save_port.save(candidate)
    except (SavePortError, TypeError, ValueError):
        save_result = None
    if save_result is None or save_result.status is not SaveLoadStatus.SAVED:
        return (
            "save_failed",
            original_game,
            event,
            drifter_id,
        )
    return (
        "recruited",
        candidate,
        event,
        drifter_id,
    )


def _require_game_state(game_state):
    if not isinstance(game_state, GameState):
        raise TypeError("game_state must be a GameState")


__all__ = [
    "party_roster",
    "recruit_drifter",
    "recruitment_offer",
    "select_active_party",
]
