import pytest

from app.game.overworld_state import ContextualRoutePhase
from app.game.party_state import DungeonPhase
from app.game.route_launch import prepare_route_candidate
from tests.game_test_support import completed_hub_game


def test_route_launch_prepares_candidate_without_mutating_live_game():
    game = completed_hub_game()
    before = game.snapshot()

    candidate = game.clone()
    prepare_route_candidate(game, candidate, "floor_one")

    assert candidate is not game
    assert candidate.party_state.phase is DungeonPhase.OUTING
    assert candidate.overworld_state.active_route_id == "floor_one"
    assert candidate.overworld_state.current_contextual_route_phase is (
        ContextualRoutePhase.ENTER_ENCOUNTER
    )
    assert game.snapshot() == before
    assert game.party_state.phase is DungeonPhase.HUB
    assert game.overworld_state.active_route_id == "surface"


def test_ineligible_route_launch_does_not_mutate_live_game():
    game = completed_hub_game()
    before = game.snapshot()

    with pytest.raises(RuntimeError):
        prepare_route_candidate(
            game,
            game.clone(),
            "floor_four",
            destination_id="drowned_reliquary",
        )

    assert game.snapshot() == before
    assert game.party_state.phase is DungeonPhase.HUB
    assert game.overworld_state.active_route_id == "surface"
