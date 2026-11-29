"""Candidate-state preparation for starting an authored dungeon route."""

from app.game.party_state import PartyState
from app.game.region_progression import (
    confirm_destination_entry,
    destination_availability,
    is_reunion_boss_eligible,
)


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


def route_floor_label(floor_id):
    return _ROUTE_LABELS[floor_id]


def prepare_route_candidate(original_game, candidate, floor_id, *, destination_id=None):
    """Apply route-start state changes to a disposable candidate only."""
    try:
        start_method_name = _ROUTE_START_METHODS[floor_id]
    except KeyError as error:
        raise ValueError(f"unsupported route: {floor_id}") from error

    party_state = candidate.party_state
    if floor_id in {"floor_four", "floor_five_approach"}:
        expected_destination_id = (
            "drowned_reliquary"
            if floor_id == "floor_four"
            else "ashen_vault"
        )
        if (
            destination_id != expected_destination_id
            or not destination_availability(candidate, destination_id).enabled
        ):
            raise RuntimeError("the selected destination is no longer eligible")
        confirm_destination_entry(candidate, destination_id)
    if floor_id == "floor_five_reunion" and not is_reunion_boss_eligible(candidate):
        raise RuntimeError("the Ashen Regent entry is no longer eligible")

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


__all__ = ["prepare_route_candidate", "route_floor_label"]
