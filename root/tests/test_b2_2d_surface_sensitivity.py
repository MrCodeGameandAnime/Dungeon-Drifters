import importlib.util
import gzip
import json
import sys
from pathlib import Path


TOOL_PATH = Path(__file__).parents[1] / "tools" / "b2_2d_surface_sensitivity.py"
SPEC = importlib.util.spec_from_file_location("b2_2d_surface_sensitivity", TOOL_PATH)
b2_2d_surface_sensitivity = importlib.util.module_from_spec(SPEC)
sys.modules["b2_2d_surface_sensitivity"] = b2_2d_surface_sensitivity
SPEC.loader.exec_module(b2_2d_surface_sensitivity)


def test_combat_metrics_use_resolved_damage_and_entry_advancement():
    battle = {
        "node_id": "surface_warrior_pair",
        "attempt": 1,
        "winner": "player",
        "battle_start": {
            "enemies": [
                {
                    "name": "Goblin Warrior",
                    "archetype_id": "goblin_warrior",
                    "hp": {"current": 35, "maximum": 35},
                }
            ]
        },
        "advancement_at_entry": {
            "level": 2,
            "growth_points": 0,
            "attributes": {"constitution": 14, "strength": 16},
            "purchased_stat_points": {"constitution": 1, "strength": 1},
            "active_skill_ids": [],
            "passive_skill_ids": [],
        },
        "state_before": {
            "health": {"current": 80, "maximum": 110},
            "mana": {"current": 20, "maximum": 20},
        },
        "state_after": {
            "health": {"current": 76, "maximum": 110},
            "mana": {"current": 20, "maximum": 20},
        },
        "turns": [
            {
                "before": {"enemies": [{"hp": 35}]},
                "after": {"enemies": [{"hp": 0}]},
                "commands": [
                    {"action": "attack", "move": "Ironwake Breaker"},
                    {"action": "defend"},
                ],
                "events": [
                    {
                        "type": "damage",
                        "actor": "Goblin Warrior",
                        "target": "Branoc",
                        "amount": 12,
                        "accepted": True,
                        "mana_spent": 0,
                        "statuses": [],
                    },
                    {
                        "type": "damage",
                        "actor": "Branoc",
                        "target": "Goblin Warrior",
                        "amount": 35,
                        "accepted": True,
                        "mana_spent": 0,
                        "statuses": ["staggered"],
                    },
                    {
                        "type": "healing",
                        "actor": "Branoc",
                        "target": "Branoc",
                        "amount": 9,
                        "accepted": True,
                        "mana_spent": 0,
                        "statuses": [],
                    },
                ],
            }
        ],
    }

    metrics = b2_2d_surface_sensitivity._combat_metrics(battle)

    assert metrics["entry"]["growth_points_unspent"] == 0
    assert metrics["entry"]["attributes"] == {"constitution": 14, "strength": 16}
    assert metrics["enemy_action_phases"] == 1
    assert metrics["damage_received"] == 12
    assert metrics["damage_received_per_enemy_phase"] == 12
    assert metrics["damage_per_player_attack_action"] == 35
    assert metrics["actions_to_first_enemy_defeat"] == 1
    assert metrics["healing_amount"] == 9
    assert metrics["longest_consecutive_defend_actions"] == 1
    assert metrics["statuses_applied"] == {"staggered": 1}


def test_relic_policy_selection_uses_the_declared_progression_rank():
    rows = []
    for policy, hub_count, clears, wins, defeats, resources in (
        ("skills_first", 0, 2, 3, 5, 30),
        ("constitution_only", 1, 3, 4, 6, 12),
        ("attributes_first_specialist", 1, 3, 4, 4, 20),
        ("attributes_first_balanced", 1, 3, 4, 4, 25),
    ):
        rows.append(
            {
                "drifter_id": "azhvielle",
                "advancement_policy": policy,
                "growth_profile": "specialist",
                "strategy_id": "test",
                "hub_reached": bool(hub_count),
                "target_encounter_clear_count": clears,
                "target_battles": [{"winner": "player"}] * wins,
                "defeat_count": defeats,
                "end_hp": {"current": resources},
                "end_mana": {"current": 0},
            }
        )

    selected = b2_2d_surface_sensitivity._select_relic_policy(rows)

    assert selected["azhvielle"] == {
        "advancement_policy": "attributes_first_balanced",
        "growth_profile": "specialist",
        "strategy_id": "test",
    }


def test_50_defeat_extension_preserves_the_scenario_identity(tmp_path):
    options = b2_2d_surface_sensitivity._retry_extension_options(
        {
            "case_id": "C1-joruun-storm-full",
            "drifter_id": "joruun",
            "strategy_id": "storm_full",
            "growth_profile": "specialist",
            "advancement_policy": "attributes_first_specialist",
        },
        {
            "seed": 20261202,
            "target_policy": "boss_lord_first",
            "action_policy": "control_first",
            "experiment_id": "C1",
            "surface_momentum_enabled": False,
            "mana_cost_profile": "current",
            "surface_relic": "protection",
        },
        tmp_path,
    )

    assert options["drifter_id"] == "joruun"
    assert options["strategy_id"] == "storm_full"
    assert options["advancement_policy"] == "attributes_first_specialist"
    assert options["target_policy"] == "boss_lord_first"
    assert options["surface_relic"] == "protection"
    assert options["max_failures_per_encounter"] == 50
    assert options["storage_root"] == tmp_path / "C1-joruun-storm-full-losses50"


def test_final_boss_retry_is_extended_after_three_target_clears():
    summary = {
        "stop_reason": "retry_cap:surface_goblin_lord",
        "target_encounters_cleared": [
            "surface_warrior_pair",
            "surface_shaman_pair",
            "surface_elite_patrol",
        ],
        "target_battles": [
            {
                "node_id": "surface_goblin_lord",
                "first_enemy_defeated": False,
                "first_enemy_hp_fraction_remaining": 0.7,
            }
        ],
    }

    assert b2_2d_surface_sensitivity._is_promising_retry_cap(summary)


def test_b2_2d_grid_reproduces_controls_and_adds_separate_relic_cases(
    monkeypatch,
    tmp_path,
):
    calls = []

    def run_scenario(drifter_id, strategy_id, **kwargs):
        calls.append((drifter_id, strategy_id, kwargs))
        return {
            "scenario_id": "{}-{}-{}".format(drifter_id, strategy_id, kwargs["seed"]),
            "experiment_id": kwargs["experiment_id"],
            "drifter_id": drifter_id,
            "strategy_id": strategy_id,
            "advancement_policy": kwargs["advancement_policy"],
            "growth_profile": kwargs["growth_profile"],
            "surface_relic": kwargs.get("surface_relic", "none"),
            "seed": kwargs["seed"],
            "target_policy": kwargs["target_policy"],
            "action_policy": kwargs["action_policy"],
            "stop_reason": "step_limit",
            "battles": [],
            "end_member": {
                "hp": {"current": 10, "maximum": 10},
                "mana": {"current": 5, "maximum": 5},
            },
            "rests": [],
            "progression_events": [],
            "spell_usage": {},
            "spell_costs_seen": {},
            "surface_relic_evidence": {
                "relic_id": kwargs.get("surface_relic", "none"),
                "active_at_stop": False,
            },
        }

    monkeypatch.setattr(
        b2_2d_surface_sensitivity.viability,
        "run_surface_viability_scenario",
        run_scenario,
    )
    result = b2_2d_surface_sensitivity.run_b2_2d_study(
        seeds=(101,),
        extend_promising=False,
        storage_root=tmp_path,
    )

    assert len(result["full_traces"]) == 120
    assert len(result["relic_traces"]) == 10
    assert len(result["combined_relic_traces"]) == 4
    assert result["counts"]["advancement_and_c0_c3_scenarios"] == 120
    assert result["counts"]["independent_relic_scenarios"] == 10
    assert result["counts"]["combined_relic_scenarios"] == 4
    assert result["counts"]["extended_50_defeat_scenarios"] == 0
    assert sum(
        row["advancement_policy"] == "skills_first"
        for row in result["advancement_and_combat_summaries"]
    ) == 60
    assert {row["surface_relic"] for row in result["relic_summaries"]} == {
        "vitality",
        "protection",
        "arcane_reserve",
    }
    assert {
        (row["experiment_id"], row["surface_relic"])
        for row in result["combined_relic_summaries"]
    } == {
        ("C0", "vitality_protection"),
        ("C1", "vitality_protection"),
        ("C2", "vitality_protection"),
        ("C3", "vitality_protection"),
    }
    assert len({str(call[2]["storage_root"]) for call in calls}) == len(calls)


def test_combination_followup_pairs_all_four_configs_to_saved_policy(
    monkeypatch,
    tmp_path,
):
    baseline = tmp_path / "baseline.json.gz"
    policies = {
        "C0": ("skills_first", "constitution_first", "freeze_budgeted"),
        "C1": ("attributes_first_balanced", "balanced", "freeze_budgeted"),
        "C2": ("constitution_only", "specialist", "arcane_loop"),
        "C3": ("constitution_only", "specialist", "arcane_loop"),
    }
    with gzip.open(baseline, "wt", encoding="utf-8") as stream:
        json.dump(
            {
                "baseline_sha": b2_2d_surface_sensitivity.BASELINE_SHA,
                "advancement_and_combat_summaries": [
                    {
                        "experiment_id": config,
                        "drifter_id": "azhvielle",
                        "advancement_policy": values[0],
                        "growth_profile": values[1],
                        "strategy_id": values[2],
                        "hub_reached": False,
                        "target_encounter_clear_count": 0,
                        "target_battles": [],
                        "defeat_count": 1,
                        "end_hp": {"current": 10},
                        "end_mana": {"current": 5},
                    }
                    for config, values in policies.items()
                ] + [
                    {
                        "experiment_id": "C1",
                        "drifter_id": "zhaivra",
                        "advancement_policy": "constitution_only",
                        "growth_profile": "specialist",
                        "strategy_id": "prepared_poison",
                        "hub_reached": False,
                        "target_encounter_clear_count": 0,
                        "target_battles": [],
                        "defeat_count": 1,
                        "end_hp": {"current": 10},
                        "end_mana": {"current": 5},
                    }
                ] + [
                    {
                        "experiment_id": "C1",
                        "drifter_id": drifter,
                        "advancement_policy": "constitution_only",
                        "growth_profile": "specialist",
                        "strategy_id": strategy,
                        "hub_reached": False,
                        "target_encounter_clear_count": 0,
                        "target_battles": [],
                        "defeat_count": 1,
                        "end_hp": {"current": 10},
                        "end_mana": {"current": 5},
                    }
                    for drifter, strategy in (
                        ("branoc", "reference"),
                        ("joruun", "storm_full"),
                    )
                ],
            },
            stream,
        )
    calls = []

    def run_scenario(drifter_id, strategy_id, **kwargs):
        calls.append((drifter_id, strategy_id, kwargs))
        return {
            "scenario_id": "azhvielle-{}-{}".format(strategy_id, kwargs["seed"]),
            "experiment_id": kwargs["experiment_id"],
            "drifter_id": drifter_id,
            "strategy_id": strategy_id,
            "advancement_policy": kwargs["advancement_policy"],
            "growth_profile": kwargs["growth_profile"],
            "surface_relic": kwargs["surface_relic"],
            "seed": kwargs["seed"],
            "target_policy": kwargs["target_policy"],
            "action_policy": kwargs["action_policy"],
            "stop_reason": "step_limit",
            "battles": [],
            "end_member": {
                "hp": {"current": 10, "maximum": 10},
                "mana": {"current": 5, "maximum": 5},
            },
            "rests": [],
            "progression_events": [],
            "spell_usage": {},
            "spell_costs_seen": {},
            "surface_relic_evidence": {
                "relic_id": kwargs["surface_relic"],
                "active_at_stop": False,
            },
        }

    monkeypatch.setattr(
        b2_2d_surface_sensitivity.viability,
        "run_surface_viability_scenario",
        run_scenario,
    )
    result = b2_2d_surface_sensitivity.run_combined_relic_followup(
        baseline,
        seeds=(101,),
        extend_promising=False,
        storage_root=tmp_path / "runs",
    )

    assert result["counts"]["combined_relic_scenarios"] == 4
    assert result["counts"]["protection_followup_scenarios"] == 6
    assert result["source_archive_sha256"]
    assert {
        (row["experiment_id"], row["surface_relic"])
        for row in result["combined_relic_summaries"]
    } == {
        ("C0", "vitality_protection"),
        ("C1", "vitality_protection"),
        ("C2", "vitality_protection"),
        ("C3", "vitality_protection"),
    }
    azhvielle_calls = [call for call in calls if call[0] == "azhvielle"]
    protection_calls = [call for call in calls if call[2]["surface_relic"] == "protection"]
    assert {
        (call[0], call[2]["experiment_id"])
        for call in protection_calls
    } == {
        ("azhvielle", "C2"),
        ("azhvielle", "C3"),
        ("azhvielle", "C1"),
        ("azhvielle", "C0"),
        ("zhaivra", "C1"),
        ("branoc", "C1"),
        ("joruun", "C1"),
    }
    assert {
        call[2]["advancement_policy"]
        for call in protection_calls
        if call[0] == "azhvielle" and call[2]["experiment_id"] == "C1"
    } >= {"constitution_only"}
    assert {
        call[2]["experiment_id"]
        for call in azhvielle_calls
        if call[2]["surface_relic"] == "vitality_protection"
    } == {"C0", "C1", "C2", "C3"}
    brace_calls = [call for call in calls if call[1] == "brace_ironwake"]
    assert result["counts"]["branoc_brace_followup_scenarios"] == 2
    assert result["counts"]["protection_policy_matrix_scenarios"] == 16
    assert result["counts"]["azh_c0_protection_scenarios"] == 1
    assert result["counts"]["azh_skillfirst_cost_sensitivity_scenarios"] == 2
    assert {
        (call[2]["experiment_id"], call[2]["surface_relic"])
        for call in brace_calls
    } == {("C1", "none"), ("C1", "protection")}
    assert {
        call[2]["advancement_policy"] for call in brace_calls
    } >= {"constitution_only"}
    policy_matrix_rows = result["protection_policy_matrix_summaries"]
    assert len(policy_matrix_rows) == 16
    assert {
        (row["drifter_id"], row["advancement_policy"])
        for row in policy_matrix_rows
    } == {
        (drifter, policy)
        for drifter in ("branoc", "azhvielle", "zhaivra", "joruun")
        for policy in (
            "skills_first",
            "constitution_only",
            "attributes_first_specialist",
            "attributes_first_balanced",
        )
    }
    azh_c0_rows = result["azh_c0_protection_summaries"]
    assert len(azh_c0_rows) == 1
    assert {
        (row["experiment_id"], row["drifter_id"], row["advancement_policy"], row["surface_relic"])
        for row in azh_c0_rows
    } == {("C0", "azhvielle", "constitution_only", "protection")}
    assert {
        (row["experiment_id"], row["drifter_id"], row["advancement_policy"], row["surface_relic"])
        for row in result["azh_skillfirst_cost_sensitivity_summaries"]
    } == {
        ("C2", "azhvielle", "skills_first", "protection"),
        ("C3", "azhvielle", "skills_first", "protection"),
    }
    assert {
        config: (policy, growth, strategy)
        for config, policy, growth, strategy in (
            (
                call[2]["experiment_id"],
                call[2]["advancement_policy"],
                call[2]["growth_profile"],
                call[1],
            )
            for call in azhvielle_calls
            if call[2]["surface_relic"] == "vitality_protection"
        )
    } == policies


def test_protection_overlay_wraps_direct_and_enemy_status_damage():
    from app.combat import resolver
    from app.combat.status_state import CombatOutcomeType, StatusState
    from app.content.catalog import create_enemy_state
    from app.game.new_game import create_new_game

    player = create_new_game("branoc").player_state
    enemy = create_enemy_state("goblin", tier=0)
    original_mitigation = resolver._momentum_incoming_mitigation
    with b2_2d_surface_sensitivity.viability._surface_relic_scope(
        "protection"
    ) as overlay:
        overlay.attach(player)
        assert resolver._momentum_incoming_mitigation(
            player,
            20,
            None,
            minimum_damage=1,
        ) == 16

        status = StatusState()
        status.apply_burn(enemy, player)
        hp_before = player.health.current
        outcomes, opposing_damage = status.advance_turn_start(
            player,
            opposing_sources=(enemy,),
        )
        tick = next(
            outcome
            for outcome in outcomes
            if outcome.outcome_type is CombatOutcomeType.BURN_TICK
        )

        assert opposing_damage == tick.amount
        assert hp_before - player.health.current == tick.amount
        assert overlay.damage["direct_hit_count"] == 1
        assert overlay.damage["status_tick_count"] == 1

    assert resolver._momentum_incoming_mitigation is original_mitigation
