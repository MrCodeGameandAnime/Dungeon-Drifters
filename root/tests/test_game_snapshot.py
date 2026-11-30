import json

import pytest

from app.content.catalog import create_drifter
from app.game.game_state import GameState
from app.player.player_state import PlayerState
from app.snapshot import STATE_SCHEMA_VERSION, to_plain_value, validate_plain_value
from tests.game_test_support import hub_game


def test_all_surface_completion_ids_round_trip_in_world_snapshot():
    game = hub_game()
    expected = (
        "surface_goblin_solo", "surface_goblin_pair",
        "surface_warrior_solo", "surface_warrior_pair",
        "surface_shaman_solo", "surface_shaman_pair",
        "surface_elite_patrol", "surface_goblin_lord",
    )
    snapshot = game.snapshot()

    assert game.world_state.defeated_encounters == expected
    assert snapshot["schema_version"] == 29
    assert snapshot["world"]["defeated_encounters"] == list(expected)
    assert "defeated_encounters" not in snapshot["overworld"]


def assert_strict_json(snapshot):
    validate_plain_value(snapshot)
    json.dumps(snapshot, allow_nan=False)


def create_populated_game_state():
    player_state = PlayerState(create_drifter("branoc"), gold=12)
    game_state = GameState(player_state)

    game_state.set_metadata("run_id", "test-run")
    game_state.story_state.current_chapter = "chapter_one"
    game_state.story_state.current_scene = "opening"
    game_state.story_state.current_location = "ketlyv_woods"
    game_state.story_state.add_story_flag("heard_goblin")
    game_state.story_state.complete_event("opening_ambush")
    game_state.story_state.record_decision("first_choice", "attack")
    game_state.world_state.discover_location("ketlyv_woods")
    game_state.world_state.mark_encounter_defeated("goblin")
    game_state.world_state.mark_object_opened("old_chest")
    game_state.world_state.mark_object_consumed("campfire")
    game_state.world_state.set_dungeon_change("first_gate", "open")

    return player_state, game_state


def test_game_snapshot_has_required_shape_and_schema_version():
    player_state, game_state = create_populated_game_state()

    snapshot = game_state.snapshot()

    assert game_state.player_state is player_state
    assert snapshot["schema_version"] == STATE_SCHEMA_VERSION
    assert snapshot["schema_version"] == 29
    assert set(snapshot.keys()) == {
        "schema_version",
        "player",
        "story",
        "world",
        "overworld",
        "party",
        "expedition",
        "metadata",
    }
    assert snapshot["expedition"] == {
        "energy": 100,
        "energy_anchor_utc": None,
        "active_assignment": None,
        "reports": [],
    }
    assert snapshot["party"] == {
        "companions": [],
        "equipment_instances": [],
        "modifier_instances": [],
        "active_drifter_ids": [],
        "shared_gold": 0,
        "shared_items": {},
        "tutorial_complete": False,
        "phase": "outside",
        "outing_rewards": {"experience": 0, "gold": 0, "items": {}},
        "floor_one_cleared": False,
        "floor_one_runs_started_after_clear": 0,
        "outing_xp_multiplier_percent": 100,
        "crafting_experience": 0,
        "carried_items": {},
        "floor_two_cleared": False,
        "floor_two_runs_started_after_clear": 0,
        "floor_two_run_id": None,
        "floor_two_outing_xp_multiplier_percent": 100,
        "resolved_run_events": [],
        "floor_three_cleared": False,
        "floor_three_runs_started_after_clear": 0,
        "floor_three_run_id": None,
        "floor_three_outing_xp_multiplier_percent": 100,
        "floor_four_cleared": False,
        "floor_five_cleared": False,
        "region_two_unlocked": False,
        "floor_four_runs_started_after_clear": 0,
        "floor_four_run_id": None,
        "floor_four_outing_xp_multiplier_percent": 100,
        "floor_five_approach_run_id": None,
        "floor_five_reunion_run_id": None,
        "hub_economy": game_state.party_state.hub_economy,
    }
    assert snapshot["player"]["gold"] == 12
    assert snapshot["player"]["resources"]["super"] == {
        "current": 0,
        "maximum": 100,
    }
    assert snapshot["metadata"] == {"run_id": "test-run"}
    assert snapshot["overworld"]["current_route_node_id"] == "surface_goblin_solo"
    assert_strict_json(snapshot)


def test_game_snapshot_validates_child_payloads_without_copying_them_again(
    monkeypatch,
):
    import app.game.game_state as game_state_module

    _, game_state = create_populated_game_state()
    game_state.set_metadata("nested", {"items": [1]})
    copied_paths = []
    original_to_plain_value = game_state_module.to_plain_value

    def track_top_level_copy(value, path="snapshot"):
        copied_paths.append(path)
        return original_to_plain_value(value, path)

    monkeypatch.setattr(game_state_module, "to_plain_value", track_top_level_copy)

    snapshot = game_state.snapshot()

    assert copied_paths == ["game.metadata"]
    snapshot["metadata"]["nested"]["items"].append(2)
    snapshot["story"]["story_flags"].append("snapshot-only")
    assert game_state.metadata["nested"]["items"] == [1]
    assert "snapshot-only" not in game_state.story_state.story_flags
    assert_strict_json(snapshot)


def test_runtime_snapshot_keeps_active_pair_separate_from_roster():
    game = hub_game()
    snapshot = game.snapshot()

    assert snapshot["party"]["active_drifter_ids"] == ["branoc"]


def test_story_and_world_snapshot_content_is_owned_by_their_state_classes():
    _, game_state = create_populated_game_state()

    snapshot = game_state.snapshot()

    assert "defeated_encounters" not in snapshot["overworld"]
    assert snapshot["story"] == {
        "current_chapter": "chapter_one",
        "current_scene": "opening",
        "current_location": "ketlyv_woods",
        "story_flags": ["heard_goblin"],
        "completed_events": ["opening_ambush"],
        "player_decisions": {"first_choice": "attack"},
        "knowledge_facts": {},
    }
    assert snapshot["world"] == {
        "discovered_locations": ["ketlyv_woods"],
        "defeated_encounters": ["goblin"],
        "opened_objects": ["old_chest"],
        "consumed_objects": ["campfire"],
        "dungeon_changes": {"first_gate": "open"},
        "permanent_discovery_claims": [],
        "discovered_permanent_discovery_sources": [],
    }
    assert_strict_json(snapshot)


def test_game_snapshot_is_isolated_from_runtime_state():
    _, game_state = create_populated_game_state()

    first_snapshot = game_state.snapshot()
    second_snapshot = game_state.snapshot()

    assert first_snapshot == second_snapshot
    first_snapshot["metadata"]["run_id"] = "changed"
    first_snapshot["story"]["story_flags"].append("changed")
    first_snapshot["world"]["opened_objects"].append("changed")
    first_snapshot["overworld"]["resolved_rest_node_ids"].append("changed")
    first_snapshot["party"]["shared_items"]["changed"] = 1
    first_snapshot["player"]["gold"] = 999

    assert game_state.metadata == {"run_id": "test-run"}
    assert game_state.story_state.story_flags == ("heard_goblin",)
    assert game_state.world_state.opened_objects == ("old_chest",)
    assert game_state.overworld_state.resolved_rest_node_ids == ()
    assert game_state.party_state.shared_items == {}
    assert game_state.player_state.gold == 12
    assert second_snapshot["metadata"] == {"run_id": "test-run"}
    assert second_snapshot["story"]["story_flags"] == ["heard_goblin"]
    assert second_snapshot["world"]["opened_objects"] == ["old_chest"]

    game_state.set_metadata("later", "mutation")
    game_state.story_state.add_story_flag("later_flag")
    game_state.world_state.mark_object_opened("later_chest")

    assert first_snapshot["metadata"] == {"run_id": "changed"}
    assert second_snapshot["metadata"] == {"run_id": "test-run"}
    assert game_state.snapshot()["metadata"] == {
        "run_id": "test-run",
        "later": "mutation",
    }


def test_independent_sessions_do_not_share_snapshot_containers():
    _, first = create_populated_game_state()
    _, second = create_populated_game_state()

    first.set_metadata("session", "first")
    first.story_state.add_story_flag("first_only")
    first.world_state.discover_location("first_only_location")

    first_snapshot = first.snapshot()
    second_snapshot = second.snapshot()

    assert first_snapshot is not second_snapshot
    assert first_snapshot["metadata"] is not second_snapshot["metadata"]
    assert first_snapshot["story"]["story_flags"] is not second_snapshot["story"]["story_flags"]
    assert first_snapshot["world"]["discovered_locations"] is not second_snapshot["world"]["discovered_locations"]
    assert "first_only" in first_snapshot["story"]["story_flags"]
    assert "first_only" not in second_snapshot["story"]["story_flags"]
    assert "first_only_location" in first_snapshot["world"]["discovered_locations"]
    assert "first_only_location" not in second_snapshot["world"]["discovered_locations"]
    assert_strict_json(first_snapshot)
    assert_strict_json(second_snapshot)


def test_unsupported_metadata_story_and_world_values_fail_clearly():
    _, game_state = create_populated_game_state()
    game_state.set_metadata("bad", object())

    with pytest.raises(TypeError) as metadata_error:
        game_state.snapshot()
    assert "game.metadata.bad" in str(metadata_error.value)

    _, game_state = create_populated_game_state()
    game_state.story_state.record_decision("bad", object())

    with pytest.raises(TypeError) as story_error:
        game_state.snapshot()
    assert "story.player_decisions.bad" in str(story_error.value)

    _, game_state = create_populated_game_state()
    game_state.world_state.set_dungeon_change("bad", object())

    with pytest.raises(TypeError) as world_error:
        game_state.snapshot()
    assert "world.dungeon_changes.bad" in str(world_error.value)


def test_non_finite_floats_are_rejected_with_paths():
    non_finite_values = (
        ("nan", float("nan")),
        ("positive_inf", float("inf")),
        ("negative_inf", float("-inf")),
    )

    for name, value in non_finite_values:
        _, game_state = create_populated_game_state()
        game_state.set_metadata(name, value)

        with pytest.raises(TypeError) as error:
            game_state.snapshot()
        assert f"game.metadata.{name}" in str(error.value)


def test_plain_value_conversion_and_validation_treat_tuples_differently():
    assert to_plain_value((1, 2)) == [1, 2]

    with pytest.raises(TypeError) as tuple_error:
        validate_plain_value((1, 2))
    assert "snapshot" in str(tuple_error.value)
    assert "tuple" in str(tuple_error.value)

    with pytest.raises(TypeError) as nested_error:
        validate_plain_value({"outer": [{"inner": (1, 2)}]})
    assert "snapshot.outer[0].inner" in str(nested_error.value)


def test_to_plain_value_normalizes_dict_subclasses_to_plain_dicts():
    from collections import OrderedDict

    value = OrderedDict((('nested', OrderedDict((('count', 2),))),))

    result = to_plain_value(value)

    assert type(result) is dict
    assert type(result["nested"]) is dict
    assert result == {"nested": {"count": 2}}
