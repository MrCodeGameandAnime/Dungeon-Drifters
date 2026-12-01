from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


TOOL_PATH = Path(__file__).parents[1] / "tools" / "b2_campaign_audit.py"
SPEC = importlib.util.spec_from_file_location("b2_campaign_audit", TOOL_PATH)
b2_campaign_audit = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
sys.modules["b2_campaign_audit"] = b2_campaign_audit
SPEC.loader.exec_module(b2_campaign_audit)


def test_manifest_covers_all_55_authored_campaign_fights_and_six_bosses():
    fights = b2_campaign_audit.campaign_fights()

    assert len(fights) == 55
    assert sum(fight.is_boss for fight in fights) == 6
    assert sum(not fight.is_boss for fight in fights) == 49
    assert len({fight.node_id for fight in fights}) == 55
    assert len(b2_campaign_audit.ENEMY_SPECS) == 30
    assert sum(1 + len(enemy.tier_profiles) for enemy in b2_campaign_audit.ENEMY_SPECS) == 120


def test_boss_deployments_follow_authored_party_contracts():
    fights = {fight.node_id: fight for fight in b2_campaign_audit.campaign_fights()}

    surface_boss = b2_campaign_audit.deployments_for(fights["surface_goblin_lord"])
    floor_one_boss = b2_campaign_audit.deployments_for(fights["floor_one_battle_10"])
    floor_two_boss = b2_campaign_audit.deployments_for(fights["floor_two_battle_10"])
    floor_three_boss = b2_campaign_audit.deployments_for(fights["floor_three_battle_10"])
    floor_four_boss = b2_campaign_audit.deployments_for(fights["floor_four_battle_10"])
    reunion_boss = b2_campaign_audit.deployments_for(fights["floor_five_reunion_battle_01"])

    assert len(surface_boss) == 4
    assert len(floor_one_boss) == 6
    assert len(floor_two_boss) == 6
    assert len(floor_three_boss) == 1
    assert len(floor_four_boss) == 6
    assert len(reunion_boss) == 1
    assert all(
        len(deployment.drifter_ids) == 2 and deployment.helper_id is None
        for deployment in floor_one_boss
    )
    assert all(
        deployment.helper_id in {"zhaivra", "joruun"}
        and deployment.helper_id not in deployment.drifter_ids
        for deployment in floor_two_boss
    )
    assert not any(
        set(deployment.drifter_ids) == {"zhaivra", "joruun"}
        for deployment in floor_two_boss
    )
    assert floor_three_boss[0].drifter_ids == b2_campaign_audit.PERMANENT_ROSTER
    assert reunion_boss[0].drifter_ids == b2_campaign_audit.PERMANENT_ROSTER
    floor_two_ordinary = b2_campaign_audit.deployments_for(
        next(
            fight
            for fight in b2_campaign_audit.campaign_fights()
            if fight.route_id == "floor_two" and not fight.is_boss
        )
    )
    assert len(floor_two_ordinary) == 5
    assert not any(
        set(deployment.drifter_ids) == {"zhaivra", "joruun"}
        for deployment in floor_two_ordinary
    )


def test_seeded_battle_simulation_is_reproducible_and_reports_real_combat():
    fight = next(
        fight
        for fight in b2_campaign_audit.campaign_fights()
        if fight.node_id == "floor_one_battle_01"
    )
    deployment = b2_campaign_audit.deployments_for(fight)[0]

    first = b2_campaign_audit.simulate_fight(
        fight,
        deployment,
        seed=314159,
        policy_id="burst",
        profile_id="level_1_unarmored",
    )
    second = b2_campaign_audit.simulate_fight(
        fight,
        deployment,
        seed=314159,
        policy_id="burst",
        profile_id="level_1_unarmored",
    )

    assert first == second
    assert first["winner"] in {"player", "enemy"}
    assert first["action_events"] > 0
    assert len(first["drifter_ids"]) == 2
    assert len(first["enemy_hp_end"]) == 2
    assert first["momentum_shift_count"] >= 0


def test_campaign_policies_share_paired_random_seeds():
    results = b2_campaign_audit.simulate_campaign_matrix(
        seeds=(111, 222),
        policies=("burst", "cautious"),
        profile_id="level_1_unarmored",
        fight_node_ids={"floor_one_battle_01"},
        deployment_ids={"branoc+azhvielle"},
    )
    grouped = {}
    for result in results:
        key = (result["node_id"], result["deployment_id"], result["policy_id"])
        grouped.setdefault(key, set()).add(result["seed"])

    policy_seeds = [
        grouped[("floor_one_battle_01", "branoc+azhvielle", policy)]
        for policy in ("burst", "cautious")
    ]
    assert policy_seeds[0] == policy_seeds[1]
    assert len(policy_seeds[0]) == 2


def test_level_profile_uses_authored_growth_and_minimum_field_armor():
    player = b2_campaign_audit.create_profile_player(
        "branoc",
        "level_25_role_build_field_armor_min",
    )

    assert player.level_state.current == 25
    assert player.growth_points == 0
    assert sum(
        player.character.permanent_stats.get_stat(name)
        for name in player.character.permanent_stats.STAT_NAMES
    ) == 132
    assert player.effective_stat("constitution") == (
        player.character.permanent_stats.get_stat("constitution") + 3
    )


def test_skill_profile_purchases_only_level_eligible_authored_advancements():
    from app.content.advancement_spec import get_advancement_skill

    player = b2_campaign_audit.create_profile_player(
        "azhvielle",
        "level_25_all_unlocked_skills_role_build_field_armor_min",
    )

    assert player.level_state.current == 25
    assert player.purchased_passive_skill_ids
    assert player.purchased_active_skill_ids
    assert all(
        get_advancement_skill(skill_id).minimum_level <= 25
        for skill_id in (
            player.purchased_passive_skill_ids + player.purchased_active_skill_ids
        )
    )
    equipped_move_names = {move.name for move in player.combat_moves}
    purchased_move_names = {
        get_advancement_skill(skill_id).name
        for skill_id in player.purchased_active_skill_ids
    }
    assert purchased_move_names <= equipped_move_names


def test_high_level_battle_policy_uses_the_equipped_advancement_moves():
    fight = next(
        fight
        for fight in b2_campaign_audit.campaign_fights()
        if fight.node_id == "floor_three_battle_01"
    )
    result = b2_campaign_audit.simulate_fight(
        fight,
        b2_campaign_audit.Deployment(("azhvielle", "joruun")),
        seed=271828,
        policy_id="burst",
        profile_id="level_25_all_unlocked_skills_role_build_field_armor_min",
    )

    assert result["drifter_resource_spent"] > 0


def test_route_simulation_recovers_only_at_authored_rest_nodes():
    result = b2_campaign_audit.simulate_route(
        "surface",
        b2_campaign_audit.Deployment(("branoc",)),
        seed=90210,
        policy_id="burst",
        profile_id="level_1_unarmored",
    )

    assert result["encounters_attempted"] == 4
    assert [rest["node_id"] for rest in result["rests"]] == [
        "surface_rest_after_warrior_solo"
    ]
    assert result["rests"][0]["before"]["branoc"]["hp"] < 116
    assert result["rests"][0]["after"]["branoc"] == {"hp": 116, "mana": 46}


def test_floor_two_route_audit_rejects_the_blocked_replay_pair():
    import pytest

    with pytest.raises(ValueError, match="must leave D3 or D4 available"):
        b2_campaign_audit.simulate_route(
            "floor_two",
            b2_campaign_audit.Deployment(("zhaivra", "joruun")),
            seed=123,
            policy_id="burst",
            profile_id="level_1_field_armor_min",
        )


def test_floor_two_route_matrix_preserves_helper_choices_without_duplicate_participants():
    deployments = b2_campaign_audit.route_deployments_for("floor_two")

    assert len(deployments) == 6
    assert all(deployment.helper_id in {"zhaivra", "joruun"} for deployment in deployments)
    assert all(deployment.helper_id not in deployment.drifter_ids for deployment in deployments)
    assert not any(
        set(deployment.drifter_ids) == {"zhaivra", "joruun"}
        for deployment in deployments
    )


def test_authored_baseline_summary_is_json_serializable_and_covers_campaign_economy():
    import json

    summary = b2_campaign_audit.authored_balance_baseline_summary()
    encoded = json.dumps(summary)

    assert encoded
    assert summary["content_counts"]["active_fight_count"] == 55
    assert len(summary["drifters"]) == 4
    assert len(summary["enemies"]) == 30
    assert len(summary["weapon_improvement_recipes"]) == 16
    assert len(summary["vendor_merchandise"]) > 0
    assert summary["tier_v_attempt"]["expected_attempts_geometric"] == 5


def test_burst_policy_uses_super_meter_activation_offer():
    from types import SimpleNamespace

    from app.commands.battle import ActionIntent, ChooseAction
    from app.presentation.battle_models import InteractionPhase

    policy = b2_campaign_audit.PolicyUI("burst")
    policy.battle = SimpleNamespace(player_state=object())
    view = SimpleNamespace(
        interaction_phase=InteractionPhase.ACTIONS,
        action_options=(SimpleNamespace(intent=ActionIntent.ATTACK, enabled=True),),
        super_meter=SimpleNamespace(activation_offered=True),
    )

    assert policy.read_input(view) == ChooseAction(ActionIntent.SUPER)


def test_burst_campaign_route_uses_super_after_meter_is_ready():
    result = b2_campaign_audit.simulate_route(
        "floor_one",
        b2_campaign_audit.Deployment(("branoc", "azhvielle")),
        seed=20261130,
        policy_id="burst",
        profile_id="level_75_all_unlocked_skills_role_build_field_armor_min",
    )

    assert result["route_completed"]
    assert sum(
        encounter["drifter_supers_used"] for encounter in result["encounters"]
    ) > 0
