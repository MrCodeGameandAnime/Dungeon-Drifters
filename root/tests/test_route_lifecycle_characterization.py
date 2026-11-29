"""Golden active-run snapshots captured before R9 lifecycle generalization.

Baseline: 38cc98908a3fca792664d8ce26b1244a40792c54.
"""

import hashlib
import json

import pytest

from app.content.catalog import get_drifter_spec
from app.player.player_state import PlayerState
from tests.game_test_support import completed_hub_game


_ROUTE_CASES = (
    (
        "floor_one",
        "start_floor_one_run",
        None,
        "floor_one",
        100,
        "152dd1bfe44c1836bb9aad85a5ddefda2749a17023c76bfc7e10d591ff0a8149",
    ),
    (
        "floor_two",
        "start_floor_two_run",
        "r9-floor_two",
        "floor_two",
        100,
        "d2594866f5537dedfb3c9d3e40c36739c7dbdadf8be3c83d2d736d589cc1e002",
    ),
    (
        "floor_three",
        "start_floor_three_run",
        "r9-floor_three",
        "floor_three",
        100,
        "86e0144befd45c13b1bfd6c31956a36e4de3c3d57c6e7623c5be821671362e84",
    ),
    (
        "floor_four",
        "start_floor_four_run",
        "r9-floor_four",
        "floor_four",
        100,
        "1db1d7ce2941c18f37a6d020c2a545ae2c227ca6f63ae12e2114cc3540b50e19",
    ),
    (
        "floor_five_approach",
        "start_floor_five_approach_run",
        "r9-floor_five_approach",
        "floor_five",
        100,
        "c1d90a2251aef894c09464aa942a2809f9818636271f22fdb3fc43334f07cc01",
    ),
    (
        "floor_five_reunion",
        "start_floor_five_reunion_run",
        "r9-floor-five-reunion",
        "floor_five",
        "r9-floor-five-reunion",
        "ae7bc64843b4b531c0e0837df7c4bbdd5ceeb960927f20553222a5934e0dedf8",
    ),
)


def _game_ready_for(route_id):
    game = completed_hub_game()
    party = game.party_state
    if route_id in {
        "floor_three",
        "floor_four",
        "floor_five_approach",
        "floor_five_reunion",
    }:
        for drifter_id in ("joruun", "zhaivra"):
            companion = PlayerState(
                get_drifter_spec(drifter_id).create_character()
            )
            assert party.recruit_companion(
                game.player_state,
                companion,
                cost=0,
            )
    if route_id != "floor_one":
        party._floor_one_cleared = True
    if route_id in {
        "floor_three",
        "floor_four",
        "floor_five_approach",
        "floor_five_reunion",
    }:
        party._floor_two_cleared = True
    if route_id in {
        "floor_four",
        "floor_five_approach",
        "floor_five_reunion",
    }:
        party._floor_three_cleared = True
    if route_id in {"floor_five_approach", "floor_five_reunion"}:
        party._floor_four_cleared = True
    return game


@pytest.mark.parametrize(
    "route_id,start_method,run_id,floor_id,expected_start,expected_digest",
    _ROUTE_CASES,
)
def test_pre_r9_active_run_snapshot_golden(
    route_id,
    start_method,
    run_id,
    floor_id,
    expected_start,
    expected_digest,
):
    party = _game_ready_for(route_id).party_state
    start = getattr(party, start_method)
    if run_id is None:
        actual_start = start()
    else:
        actual_start = start(run_id_factory=lambda: run_id)

    if route_id == "floor_one":
        party.add_floor_one_rewards(
            experience=31,
            gold=7,
            items={"goblin_scrap": 2},
        )
    else:
        party.add_active_run_rewards(
            experience=31,
            gold=7,
            items={"goblin_scrap": 2},
        )

    assert actual_start == expected_start
    assert party.phase.value == "outing"
    if route_id == "floor_one":
        assert party.active_run_floor_id is None
    else:
        assert party.active_run_floor_id == floor_id
    assert party.outing_rewards.snapshot() == {
        "experience": 31,
        "gold": 7,
        "items": {"goblin_scrap": 2},
    }
    payload = json.dumps(party.snapshot(), sort_keys=True, separators=(",", ":"))
    assert hashlib.sha256(payload.encode("utf-8")).hexdigest() == expected_digest


def test_test_only_ordinary_route_reuses_shared_lifecycle_operations():
    from app.game.route_run_policy import (
        RouteRunPolicy,
        standard_encounter_policy,
    )

    game = completed_hub_game()
    party = game.party_state
    future_route = RouteRunPolicy(
        route_id="test_only_ordinary_route",
        floor_id="floor_four",
        run_id_attr="_test_route_run_id",
        hub_outing_id="floor_four",
        replay_count_attr=None,
        replay_rate_attr=None,
        cleared_attr=None,
        prerequisite_clear_attr=None,
        permanent_roster_size=2,
        resets_event_history_on_start=True,
        supports_extraction=True,
        defeat_party_rule="active_pair",
        standard_encounter_tier=3,
        display_label="Test Floor",
    )

    assert standard_encounter_policy(
        future_route.route_id,
        policies=(future_route,),
    ) is future_route

    assert party.start_route_run(
        future_route,
        run_id_factory=lambda: "test-only-route-run",
    ) == 100
    party.add_route_rewards(
        future_route,
        experience=800,
        gold=9,
        items={"goblin_scrap": 2},
    )
    assert party.begin_route_extraction(future_route, partial=True)
    starting_xp = tuple(
        member.exp_state.current for member in game.active_party_members
    )
    expected_xp_awards = party.secured_xp_awards(
        game.active_party_members,
        party.outing_rewards.experience,
    )
    assert party.complete_route_extraction(
        future_route,
        game.active_party_members,
    )
    assert expected_xp_awards == (200, 200)
    assert starting_xp == (0, 0)
    assert tuple(
        (member.level_state.current, member.exp_state.current)
        for member in game.active_party_members
    ) == ((2, 100), (2, 100))
    assert party.shared_gold == 15
    assert party.shared_items["goblin_scrap"] == 2
    assert party._test_route_run_id is None
    assert party.phase.value == "hub"

    assert party.start_route_run(
        future_route,
        run_id_factory=lambda: "test-only-defeat-run",
    ) == 100
    party.add_route_rewards(
        future_route,
        experience=100,
        gold=50,
        items={"goblin_scrap": 3},
    )
    assert party.fail_route_run(
        future_route,
        game.active_party_members,
        recruited_members=game.recruited_members,
    )

    assert party.outing_rewards.snapshot() == {
        "experience": 0,
        "gold": 0,
        "items": {},
    }
    assert party.shared_gold == 15
    assert party.shared_items["goblin_scrap"] == 2
    assert party._test_route_run_id is None
    assert party.phase.value == "hub"
