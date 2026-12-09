"""Candidate-state preparation for starting an authored dungeon route."""

from app.content.catalog import get_route_spec
from app.game.party_state import PartyState
from app.game.floor_two_boss_helper import floor_two_replay_requires_available_helper
from app.game.region_progression import (
    confirm_destination_entry,
    destination_availability,
    reunion_boss_unavailable_reason,
)
from app.game.route_run_policy import route_run_policy_for


_ROUTE_START_METHODS = {
    "floor_one": "start_floor_one_run",
    "floor_two": "start_floor_two_run",
    "floor_three": "start_floor_three_run",
    "floor_four": "start_floor_four_run",
    "floor_five_approach": "start_floor_five_approach_run",
    "floor_five_reunion": "start_floor_five_reunion_run",
}

_ROUTE_LABELS = {
    "floor_one": "1",
    "floor_two": "2",
    "floor_three": "3",
    "floor_four": "4",
    "floor_five_approach": "V",
    "floor_five_reunion": "V reunion",
}


def route_launch_availability(game_state, route_id, *, destination_id=None):
    """Return a rejection reason, or None when launch is currently eligible."""
    try:
        get_route_spec(route_id)
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"unknown route: {route_id!r}") from error
    policy = route_run_policy_for(route_id)
    if policy is None:
        raise ValueError(f"unknown route: {route_id!r}")

    party_state = game_state.party_state
    if route_id == "floor_three":
        if game_state.expedition_state.active_assignment is not None:
            return "End the current outing before starting Floor 3."
        if not party_state.floor_two_cleared:
            return "Clear Floor 2 before starting Floor 3."
        if len(game_state.recruited_members) != 4:
            return "Recruit D3 and D4 before starting Floor 3."

    if route_id == "floor_two" and (
        party_state.floor_two_cleared
        and floor_two_replay_requires_available_helper(
            party_state.active_drifter_ids
        )
    ):
        return "Choose an active pair that leaves D3 or D4 available for the Floor II boss."

    expected_destination = None
    if route_id == "floor_four":
        expected_destination = "drowned_reliquary"
    elif route_id == "floor_five_approach":
        expected_destination = "ashen_vault"
    if expected_destination is not None:
        if destination_id != expected_destination:
            return "The selected destination is no longer eligible."
        destination = destination_availability(game_state, destination_id)
        if not destination.enabled:
            return destination.reason or "The selected destination is not available."

    if route_id == "floor_five_reunion":
        reason = reunion_boss_unavailable_reason(game_state)
        if reason is not None:
            return reason

    return party_state.route_start_unavailable_reason(policy)


def route_floor_label(floor_id):
    return _ROUTE_LABELS[floor_id]


def prepare_route_candidate(
    original_game,
    candidate,
    floor_id,
    *,
    destination_id=None,
    eligibility_checked=False,
):
    """Apply route-start state changes to a disposable candidate only."""
    try:
        start_method_name = _ROUTE_START_METHODS[floor_id]
    except KeyError as error:
        raise ValueError(f"unsupported route: {floor_id}") from error

    party_state = candidate.party_state
    if not eligibility_checked:
        reason = route_launch_availability(
            original_game,
            floor_id,
            destination_id=destination_id,
        )
        if reason is not None:
            raise RuntimeError(reason)
    if floor_id in {"floor_four", "floor_five_approach"}:
        expected_destination_id = (
            "drowned_reliquary"
            if floor_id == "floor_four"
            else "ashen_vault"
        )
        if destination_id != expected_destination_id:
            raise RuntimeError("the selected destination is no longer eligible")
        if not confirm_destination_entry(candidate, destination_id):
            raise RuntimeError("the selected destination is no longer eligible")
    getattr(party_state, start_method_name)()
    candidate._player_state = original_game.player_state
    candidate._party_state = PartyState.from_snapshot(
        party_state.snapshot(),
        companions=original_game.party_state.companions,
        active_drifter_ids=party_state.active_drifter_ids,
    )
    candidate.refresh_equipment_projection()
    candidate.overworld_state.begin_route(floor_id)
    return candidate


__all__ = [
    "prepare_route_candidate",
    "route_floor_label",
    "route_launch_availability",
]
