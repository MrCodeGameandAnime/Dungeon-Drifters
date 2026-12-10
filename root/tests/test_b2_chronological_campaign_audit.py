import importlib.util
import sys
from pathlib import Path

import pytest
from app.player.progression import xp_required_for_next_level


TOOL_PATH = Path(__file__).parents[1] / "tools" / "b2_chronological_campaign_audit.py"
SPEC = importlib.util.spec_from_file_location(
    "b2_chronological_campaign_audit",
    TOOL_PATH,
)
b2_chronological_campaign_audit = importlib.util.module_from_spec(SPEC)
sys.modules["b2_chronological_campaign_audit"] = b2_chronological_campaign_audit
SPEC.loader.exec_module(b2_chronological_campaign_audit)


def test_measurement_save_port_supports_sequential_saves_and_reload(tmp_path):
    save_port = b2_chronological_campaign_audit._build_save_port(
        tmp_path,
        "save-sequence",
    )
    game_state = b2_chronological_campaign_audit.create_new_game("branoc")

    first = save_port.save(game_state)
    second = save_port.save(game_state)

    assert first.status.value == "saved"
    assert second.status.value == "saved"
    assert save_port.load().status.value == "loaded"


def test_campaign_measurement_uses_new_game_session_and_authored_rest(tmp_path):
    result = b2_chronological_campaign_audit.run_chronological_scenario(
        "branoc",
        seed=20261201,
        max_battle_attempts=4,
        storage_root=tmp_path,
    )

    assert result["start"]["source"] == "create_new_game"
    assert result["start"]["drifter_id"] == "branoc"
    assert result["start"]["level"] == 1
    assert result["start"]["recruited_drifter_ids"] == ["branoc"]
    assert len(result["battle_attempts"]) == 4
    assert result["battle_attempts"][0]["encounter_id"] == "surface_goblin_solo"
    assert result["rest_events"]
    rest = result["rest_events"][0]
    assert rest["action"] == "rest"
    assert rest["hp_after"] > rest["hp_before"]
    assert result["stop_reason"] == "battle_attempt_limit"
    assert result["policy_id"] == "mana_saver"
    assert result["save_calls"] == [{"operation": "inspect", "status": "missing"}]
    stat_events = [
        event["stat"]
        for event in result["progression_events"]
        if event["type"] == "stat_increase"
    ]
    assert stat_events[0] == "constitution"


@pytest.mark.parametrize(
    ("drifter_id", "policy", "expected"),
    (
        ("branoc", "skills_first", "constitution"),
        ("azhvielle", "constitution_only", "constitution"),
        ("azhvielle", "attributes_first_specialist", "intelligence"),
        ("azhvielle", "attributes_first_balanced", "constitution"),
    ),
)
def test_advancement_policy_selects_its_authored_stat_order(
    drifter_id,
    policy,
    expected,
):
    assert b2_chronological_campaign_audit._stat_for_advancement_policy(
        drifter_id,
        policy,
        0,
        {"constitution", "intelligence", "strength"},
        growth_profile="specialist",
    ) == expected


def test_attributes_first_advancement_spends_points_without_buying_skills(tmp_path):
    module = b2_chronological_campaign_audit
    game = module.create_new_game("branoc")
    player = game.player_state
    player.gain_experience(xp_required_for_next_level(1))
    initial_constitution = player.stats.effective_stat("constitution")
    initial_strength = player.stats.effective_stat("strength")
    session = module.OverworldSession(
        game,
        battle_factory=lambda player, enemies, **kwargs: module.Battle(
            player,
            enemies,
            **kwargs,
        ),
        enemy_factory=module.create_enemy_state,
        save_port=module._build_save_port(tmp_path, "attributes-first"),
    )
    events = []

    module._spend_growth_points(
        session,
        "branoc",
        events,
        growth_profile="specialist",
        advancement_policy="attributes_first_balanced",
    )

    stat_events = [event["stat"] for event in events if event["type"] == "stat_increase"]
    assert stat_events == ["constitution", "strength", "constitution"]
    assert not [event for event in events if event["type"] == "skill_purchase"]
    assert player.growth_points == 0
    assert player.stats.effective_stat("constitution") == initial_constitution + 2
    assert player.stats.effective_stat("strength") == initial_strength + 1


@pytest.mark.parametrize("policy_id", ("burst", "cautious", "mana_saver"))
def test_campaign_measurement_accepts_existing_b2_policies(tmp_path, policy_id):
    result = b2_chronological_campaign_audit.run_chronological_scenario(
        "branoc",
        seed=20261201,
        policy_id=policy_id,
        max_battle_attempts=1,
        storage_root=tmp_path,
    )

    assert result["policy_id"] == policy_id


def test_floor_five_continuation_requires_a_completed_surface_hub(tmp_path):
    with pytest.raises(ValueError, match="requires continue_after_hub"):
        b2_chronological_campaign_audit.run_chronological_scenario(
            "branoc",
            seed=20261201,
            continue_through_floor_five=True,
            storage_root=tmp_path,
        )


def test_campaign_continuation_uses_destination_start_and_records_final_clear(
    tmp_path,
):
    result = b2_chronological_campaign_audit.run_chronological_scenario(
        "branoc",
        seed=20261201,
        policy_id="cautious",
        max_failed_attempts_per_encounter=20,
        continue_after_hub=True,
        exercise_extraction_replay=True,
        continue_through_floor_five=True,
        storage_root=tmp_path,
    )

    campaign = result["post_hub_campaign"]
    later = campaign["later_floors"]
    assert later["routes"]["floor_two"]["route_id"] == "floor_two"
    assert later["campaign_complete"] is True
    assert later["final_state"]["recruited_drifter_ids"] == [
        "branoc",
        "azhvielle",
        "zhaivra",
        "joruun",
    ]
    assert later["routes"]["floor_five_reunion"]["floor_clear_flags"][
        "region_two_unlocked"
    ] is True

    routes = later["routes"]
    # The approved lower Azhvielle costs alter this live campaign path; archived
    # B2 measurements remain unchanged snapshots of their original rules.
    expected_battles = {
        "floor_two": 10,
        "newcomer_floor_one_replay": 9,
        "floor_three": 10,
        "floor_four": 10,
        "floor_five_approach": 6,
        "floor_five_reunion": 1,
    }
    assert {
        route_id: len(routes[route_id]["battle_attempts"])
        for route_id in expected_battles
    } == expected_battles
    all_campaign_battles = (
        result["battle_attempts"]
        + [campaign["tutorial"]]
        + campaign["floor_one"]["extraction_run"]["battle_attempts"]
        + campaign["floor_one"]["battle_attempts"]
        + [battle for route in routes.values() for battle in route["battle_attempts"]]
    )
    assert len(all_campaign_battles) == 70
    assert sum(battle["winner"] == "player" for battle in all_campaign_battles) == 69
    assert sum(battle["winner"] == "enemy" for battle in all_campaign_battles) == 1
    assert sum(
        battle["winner"] == "enemy"
        for battle in routes["newcomer_floor_one_replay"]["battle_attempts"]
    ) == 1
    assert routes["newcomer_floor_one_replay"]["stop_reason"] == "defeat_returned_to_hub"
    assert routes["newcomer_floor_one_replay"]["floor_clear_flags"]["floor_one"] is True
    assert later["outing_count_after_surface"] == 6

    expedition = later["expedition"]
    assert expedition["launch"]["energy_before"] == 100
    assert expedition["launch"]["energy_after_launch"] == 90
    assert expedition["launch"]["initial_remaining_seconds"] == 20 * 60
    assert expedition["report_after_claim"]["claimed"] is True
    assert expedition["report_after_claim"]["secured_base_xp"] == 3480
    assert sum(expedition["report_after_claim"]["experience_awards"].values()) == 696
    assert expedition["reload_status"] == "loaded"
    assert routes["floor_five_approach"]["stop_reason"] == "hub_reached"
    assert routes["floor_five_approach"]["floor_clear_flags"]["floor_five"] is False
    assert routes["floor_five_reunion"]["floor_clear_flags"]["floor_five"] is True
    assert later["final_state"]["shared_gold"] == 921


def test_tempered_growth_policy_reserves_each_third_point_for_constitution():
    choose = b2_chronological_campaign_audit._growth_stat_for_point

    assert [
        choose("azhvielle", "tempered", point_index, {"intelligence", "constitution"})
        for point_index in range(6)
    ] == [
        "intelligence",
        "intelligence",
        "constitution",
        "intelligence",
        "intelligence",
        "constitution",
    ]


def test_constitution_first_growth_policy_uses_available_constitution_before_role_stats():
    choose = b2_chronological_campaign_audit._growth_stat_for_point

    assert choose(
        "azhvielle",
        "constitution_first",
        0,
        {"intelligence", "constitution"},
    ) == "constitution"


def test_new_game_campaign_uses_real_recruitment_tutorial_and_supply_transactions(
    tmp_path,
):
    result = b2_chronological_campaign_audit.run_chronological_scenario(
        "branoc",
        seed=20261201,
        policy_id="cautious",
        continue_after_hub=True,
        exercise_extraction_replay=True,
        storage_root=tmp_path,
    )

    assert result["stop_reason"] == "hub_reached"
    campaign = result["post_hub_campaign"]
    assert campaign["recruitment"]["selected_drifter_id"] == "azhvielle"
    assert campaign["recruitment"]["gold_spent"] == 65
    assert campaign["tutorial"]["winner"] == "player"
    assert campaign["tutorial"]["rewards"] == {
        "experience": 120,
        "gold": 9,
        "items": {"goblin_scrap": 3},
    }
    assert campaign["reload"]["status"] == "loaded"
    assert campaign["alchemist_purchase"]["unit_price"] == 9
    assert campaign["supply_pack"]["stored_healing_potions"] == 0
    assert campaign["supply_pack"]["carried_healing_potions"] == 1
    assert campaign["supply_pack"]["reloaded_carried_items"] == {
        "healing_potion": 1
    }
    assert campaign["floor_one"]["started"] is True
    assert campaign["floor_one"]["first_encounter_id"] == "b1_floor_one_battle_01"
    floor_one = campaign["floor_one"]
    assert floor_one["extraction_run"]["reload_status"] == "loaded"
    assert floor_one["extraction_run"]["floor_one_cleared"] is False
    assert floor_one["extraction_run"]["battle_attempts"]
    assert floor_one["extraction_run"]["secured_rewards"]["experience"] > 0
    assert floor_one["extraction_run"]["secured_rewards"] == {
        "experience": 310,
        "gold": 20,
        "items": {
            "goblin_scrap": 6,
            "grade_i_fiber": 4,
            "grade_i_metal": 1,
        },
    }
    repack = floor_one["extraction_run"]["supply_repack"]
    # The single carried potion is used during extraction at the new costs.
    assert repack["stored_before"] == 0
    assert repack["carried_before"] == 0
    assert repack["stored_after"] == 0
    assert repack["carried_after"] == 0
    assert repack["reload_status"] == "loaded"
    assert floor_one["replay_entry"]["route_id"] == "floor_one"
    assert floor_one["replay_entry"]["node_id"] == floor_one["first_node_id"]
    assert floor_one["replay_entry"]["state"]["shared_gold"] == floor_one[
        "extraction_run"
    ]["settled_state"]["shared_gold"]
    assert floor_one["floor_one_cleared"] is True
    assert len(floor_one["battle_attempts"]) == 10
    assert all(row["winner"] == "player" for row in floor_one["battle_attempts"])
    assert sum(
        row["actions"].get("healing_potion", 0)
        for row in (
            floor_one["extraction_run"]["battle_attempts"]
            + floor_one["battle_attempts"]
        )
    ) == 1
    assert floor_one["carried_healing_potions"] == 0
    assert [
        member["drifter_id"] for member in floor_one["end_members"]
    ] == ["branoc", "azhvielle"]
    assert floor_one["post_clear_reload_status"] == "loaded"
    assert all(
        member["growth_points"] == 0
        for member in floor_one["post_clear_reloaded_members"]
    )
    assert floor_one["post_clear_reloaded_members"] == floor_one[
        "post_clear_members"
    ]
    assessment = floor_one["blacksmith_assessment"]
    assert len(assessment["slot_improvements"]) == 4
    field_helm_offer = next(
        item
        for item in assessment["equipment_merchandise"]
        if item["item_id"] == "field_helm"
    )
    assert field_helm_offer["stock_quantity"] == 1
    assert field_helm_offer["can_buy"] is True
    assert floor_one["post_floor_one_recruitment"]["recruited_drifter_ids"] == [
        "branoc",
        "azhvielle",
    ]
    component = floor_one["component_improvement"]
    assert component["target_drifter_id"] == "azhvielle"
    assert component["installed_component_id"] == "needle_focus_fitted"
    assert component["material_quantity_before"] == 2
    assert component["material_quantity_after"] == 1
    assert component["crafting_experience_after"] > component[
        "crafting_experience_before"
    ]
    assert any("Scepter Sweep: Power +2" in text for text in component["effect_summary"])
    equipment = floor_one["equipment_purchase"]
    assert equipment["item_id"] == "field_helm"
    assert equipment["gold_before"] == 134
    assert equipment["gold_after"] == 110
    assert equipment["secured"] is True
    assert equipment["selected_target_id"] == "branoc"
    assert equipment["selected_instance_id"] == equipment["instance_id"]
    assert equipment["equip_notice"] == "Equipment assigned to the selected Drifter."
    assert equipment["reload_status"] == "loaded"
    assert equipment["reloaded_instance_id"] == equipment["instance_id"]
    assert equipment["reloaded_equipped_by_drifter_id"] == "branoc"
    reloaded_branoc = next(
        member
        for member in floor_one["post_equipment_reloaded_members"]
        if member["drifter_id"] == "branoc"
    )
    assert reloaded_branoc["equipment_refs"]["helm"] == equipment["instance_id"]
    assert floor_one["post_equipment_reloaded_state"]["shared_gold"] == 110
    assert floor_one["post_equipment_reloaded_state"]["shared_items"][
        "grade_i_metal"
    ] == 1
