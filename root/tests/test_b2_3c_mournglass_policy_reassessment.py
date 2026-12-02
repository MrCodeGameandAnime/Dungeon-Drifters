from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import copy
import gzip
import hashlib
import json
import sys

import pytest


ROOT = Path(__file__).parents[1]
TOOL_DIR = ROOT / "tools"
for path in (ROOT / "src", TOOL_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from app.content.catalog import create_enemy_state
from app.game.new_game import create_new_game
from app.presentation.battle_models import InteractionPhase
import b2_2f_surface_difficulty_calibration as calibration
import b2_3b_mournglass_aoe_feasibility as prior_study
import b2_3c_mournglass_policy_reassessment as study
import b2_starting_viability_audit as viability


class FrostState:
    def __init__(self):
        self.charges = {}
        self.frozen = set()

    def frost_charge_count(self, _actor, enemy):
        return self.charges.get(id(enemy), 0)

    def frozen_active(self, enemy):
        return id(enemy) in self.frozen


def _battle(*, mana=30, enemy_hp=(100,), charges=(), frozen=()):
    actor = create_new_game("azhvielle").player_state
    actor.mana_resource.current = mana
    enemies = tuple(create_enemy_state("goblin") for _ in enemy_hp)
    for enemy, hp in zip(enemies, enemy_hp):
        enemy.health.maximum = max(enemy.health.maximum, hp)
        enemy.health.current = hp
    state = FrostState()
    for index, count in charges:
        state.charges[id(enemies[index])] = count
    for index in frozen:
        state.frozen.add(id(enemies[index]))
    battle = SimpleNamespace(
        player_state=actor,
        enemies=enemies,
        combat_state=state,
    )
    options = tuple(
        SimpleNamespace(selection_key=move.name, enabled=(
            move.resource_type.value == "none"
            or (move.resource_type.value == "mana" and mana >= move.resource_cost)
        ))
        for move in actor.combat_moves
        if move.resource_type.value != "super"
    )
    return battle, options


def test_resource_aware_policy_has_no_three_cast_ceiling():
    battle, options = _battle(mana=30)

    selected = [
        study.choose_resource_aware_move(battle, options)[0]
        for _ in range(7)
    ]

    assert selected == ["Mournglass Bloom"] * 7


def test_resource_aware_policy_completes_frost_before_starting_another_sequence():
    battle, options = _battle(mana=30, enemy_hp=(100, 100), charges=((1, 2),))

    move, reason = study.choose_resource_aware_move(battle, options)

    assert move == "Mournglass Bloom"
    assert reason == "complete_frost_sequence"


def test_resource_aware_policy_saves_mana_during_a_frozen_window():
    battle, options = _battle(mana=30, enemy_hp=(100, 100), frozen=(0, 1))

    move, reason = study.choose_resource_aware_move(battle, options)

    assert move == "Scepter Sweep"
    assert reason == "conserve_mana_while_all_enemies_frozen"


def test_resource_aware_policy_uses_scepter_to_finish_the_last_low_hp_enemy():
    battle, options = _battle(mana=30, enemy_hp=(1,))

    move, reason = study.choose_resource_aware_move(battle, options)

    assert move == "Scepter Sweep"
    assert reason == "finish_last_enemy_without_spending_mana"


def test_resource_aware_policy_uses_an_affordable_spell_when_mournglass_is_not():
    battle, options = _battle(mana=5)
    options = tuple(
        SimpleNamespace(
            selection_key=option.selection_key,
            enabled=(
                option.enabled
                and option.selection_key != "Mournglass Bloom"
            ),
        )
        for option in options
    )

    move, reason = study.choose_resource_aware_move(battle, options)

    assert move == "Gloamweight Sepulcher"
    assert reason == "use_best_affordable_mana_attack"


def test_mana_flow_counts_mana_spells_but_not_super_resource_costs():
    battle = {
        "battle_start": {
            "player": {
                "moves": [
                    {"name": "Mournglass Bloom", "resource_type": "mana", "resource_cost": 3},
                    {"name": "Causality Nullwake", "resource_type": "super", "resource_cost": 100},
                ]
            },
            "enemies": [],
        },
        "driver_start": {"player": {"mana": {"current": 5, "maximum": 5}}},
        "turns": [
            {
                "commands": [
                    {"move": "Mournglass Bloom"},
                    {"move": "Causality Nullwake"},
                ],
                "events": [],
            },
            {
                "commands": [],
                "events": [
                    {"actor": "Azhvielle", "type": "mana_restoration", "amount": 2},
                ],
            },
            {"commands": [{"move": "Mournglass Bloom"}], "events": []},
            {"commands": [{"move": "Mournglass Bloom"}], "events": []},
        ],
    }

    metrics = study._mana_flow_metrics(battle)

    assert metrics == {
        "mana_spent_from_commands": 9,
        "mana_restored_from_events": 2,
        "event_flow_mana_at_outcome": 0,
        "mana_depletion_events": 1,
        "insufficient_mana_events": 0,
    }


def test_resource_aware_target_finishes_an_unfrozen_frost_sequence_first():
    battle, _ = _battle(mana=30, enemy_hp=(100, 100), charges=((1, 2),))
    options = tuple(
        SimpleNamespace(target_id=f"enemy_{index}", enabled=True)
        for index in range(1, 3)
    )

    target, reason = study.choose_resource_aware_target(
        battle,
        options,
        target_policy="boss_adds_first",
    )

    assert target == "enemy_2"
    assert reason == "complete_highest_charge_frost_sequence"


def test_policy_scope_restores_historical_strategy_and_input_handler():
    original_input = viability._choose_input
    original_strategies = viability.STRATEGIES["azhvielle"]
    original_plan = prior_study.encounter_pressure.CHARACTER_PLANS["azhvielle"]

    with pytest.raises(RuntimeError, match="scope restoration"):
        with study.resource_aware_policy_scope():
            assert study.RESOURCE_AWARE_STRATEGY in viability.STRATEGIES["azhvielle"]
            assert prior_study.encounter_pressure.CHARACTER_PLANS["azhvielle"][0] == (
                study.RESOURCE_AWARE_STRATEGY
            )
            raise RuntimeError("scope restoration")

    assert viability._choose_input is original_input
    assert viability.STRATEGIES["azhvielle"] == original_strategies
    assert prior_study.encounter_pressure.CHARACTER_PLANS["azhvielle"] == original_plan


def test_control_journey_is_identical_with_diagnostic_and_canonical_resolvers():
    seed = 20261201
    with TemporaryDirectory(prefix="dd-b2-3c-control-parity-") as temporary:
        storage_root = Path(temporary)
        with study.resource_aware_policy_scope():
            with study.capture_battle_outcomes() as captured:
                diagnostic = prior_study.run_surface_case(
                    "control",
                    damage_percent=65,
                    seed=seed,
                    storage_root=storage_root / "diagnostic",
                )
            with calibration.resolved_surface_damage_scope(65):
                canonical = viability.run_surface_viability_scenario(
                    "azhvielle",
                    study.RESOURCE_AWARE_STRATEGY,
                    seed=seed,
                    growth_profile=prior_study.GROWTH_PROFILE,
                    advancement_policy=prior_study.ADVANCEMENT_POLICY,
                    target_policy=study.TARGET_POLICY,
                    action_policy=study.ACTION_POLICY,
                    surface_momentum_enabled=False,
                    mana_cost_profile="current",
                    surface_relic="none",
                    surface_enemy_hp_percent=100,
                    max_failures_per_encounter=prior_study.FAILURE_CAP,
                    storage_root=storage_root / "canonical",
                )
        study.enrich_scenario(diagnostic, captured)

    assert diagnostic["battle_trace"]["battles"] == canonical["battles"]
    assert diagnostic["stop_reason"] == canonical["stop_reason"]
    assert diagnostic["end_resources"]["mana"] == canonical["end"]["mana"]
    assert all(
        battle["mana_flow_matches_actual_outcome"]
        for battle in diagnostic["battle_metrics"]
    )
    assert max(battle["mournglass_casts"] for battle in diagnostic["battle_metrics"]) > 3
    assert all("hp_at_outcome" in battle for battle in diagnostic["battle_metrics"])


def test_new_policy_does_not_replace_the_historical_budgeted_strategy():
    assert viability.CHARACTER_STRATEGY_PLANS["azhvielle"][0] != study.RESOURCE_AWARE_STRATEGY
    assert study.RESOURCE_AWARE_STRATEGY == "freeze_resource_aware"


def test_historical_b2_3b_summary_is_loaded_from_the_unchanged_archive():
    archive_path = (
        ROOT.parent
        / "docs"
        / "current"
        / "milestones"
        / "b2-3b-mournglass-aoe-feasibility.json.gz"
    )
    archive_bytes = archive_path.read_bytes()
    expected_digest = "98E3D04F8E28DE149A846CD2088C771E14B38B8A5CBF6BBAE0F13237B10CD9F6"
    assert hashlib.sha256(archive_bytes).hexdigest().upper() == expected_digest

    with gzip.open(archive_path, "rt", encoding="utf-8") as stream:
        original = json.load(stream)
    summary, digest = study.load_reference_b2_3b_summary()

    assert digest == expected_digest
    assert summary == original["phase_one_summary"]
    control_65 = next(
        row
        for row in summary
        if row["profile_id"] == "control" and row["surface_damage_percent"] == 65
    )
    assert control_65["hub_arrivals"] == 0
    assert control_65["goblin_lord_attempts"] == 24
    assert control_65["goblin_lord_mana_spent"] == 216


def test_current_policy_aggregates_are_separate_from_historical_reference():
    archive_path = (
        ROOT.parent
        / "docs"
        / "current"
        / "milestones"
        / "b2-3c-mournglass-policy-reassessment.json.gz"
    )
    with gzip.open(archive_path, "rt", encoding="utf-8") as stream:
        evidence = json.load(stream)

    original_scenarios = copy.deepcopy(evidence["phase_one_scenarios"])
    evidence = study.reconcile_summary_from_traces(evidence)
    current_metrics = {
        "resource_aware_policy_metrics": evidence["summary"]["resource_aware_policy_metrics"],
        "resource_aware_policy_additional_metrics": evidence["summary"]["resource_aware_policy_additional_metrics"],
    }
    historical_metrics, historical_digest = study.load_reference_b2_3b_summary()
    old_control_65 = next(
        row
        for row in historical_metrics
        if row["profile_id"] == "control" and row["surface_damage_percent"] == 65
    )
    new_control_65 = next(
        row
        for row in current_metrics["resource_aware_policy_metrics"]
        if row["profile_id"] == "control" and row["surface_damage_percent"] == 65
    )

    assert "resource_aware_policy_metrics" in current_metrics
    assert "retained_b2_3b_metrics" not in current_metrics
    assert evidence["summary"]["b2_3b_reference_archive_sha256"] == historical_digest
    assert evidence["phase_one_scenarios"] == original_scenarios
    assert evidence["summary_reconciliation"]["journeys_rerun"] == 0
    assert old_control_65["hub_arrivals"] == 0
    assert new_control_65["hub_arrivals"] == 3
