from pathlib import Path
import sys

import pytest


ROOT = Path(__file__).parents[1]
TOOL_DIR = ROOT / "tools"
for path in (ROOT / "src", TOOL_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from app.combat import resolver as combat_resolver
from app.combat.combat_state import CombatState
from app.combat.resolver import CombatResolver
from app.content.catalog import create_enemy_state
from app.game.new_game import create_new_game
import b2_3b_mournglass_aoe_feasibility as study
import b2_starting_viability_audit as viability


class ScriptedRng:
    def __init__(self, *rolls):
        self.rolls = list(rolls)
        self.calls = []

    def randint(self, start, end):
        self.calls.append((start, end))
        return self.rolls.pop(0) if self.rolls else end

    def choice(self, values):
        return values[0]


def _cast(
    profile_id,
    *,
    rolls=(1, 100, 100),
    enemy_count=2,
    primary_hp=1000,
    momentum_shift=0,
    secondary_seed=None,
):
    actor = create_new_game("azhvielle").player_state
    enemies = tuple(create_enemy_state("goblin") for _ in range(enemy_count))
    for enemy in enemies:
        enemy.health.maximum = 1000
        enemy.health.current = 1000
    enemies[0].health.current = primary_hp
    rng = ScriptedRng(*rolls)
    state = CombatState()
    state.momentum.shift(momentum_shift)
    resolver = study.DiagnosticMournglassResolver(
        profile_id,
        rng,
        secondary_seed=secondary_seed,
    )
    resolver.enemies = enemies
    result = resolver.resolve_move(
        actor,
        enemies[0],
        study.MOURNGLASS,
        combat_state=state,
        character_run_state=actor.character_run_state,
    )
    return actor, enemies, state, resolver, result, rng


def test_profile_contract_matches_requested_control_and_two_experiments():
    assert study.PROFILES == {
        "control": {"secondary_damage_percent": 0, "secondary_frost_percent": 0},
        "conservative": {"secondary_damage_percent": 33, "secondary_frost_percent": 25},
        "moderate": {"secondary_damage_percent": 50, "secondary_frost_percent": 25},
    }
    assert len(study.build_cases()) == 18


def test_control_leaves_secondary_target_unchanged_and_records_primary_cast():
    actor, enemies, _, resolver, result, _ = _cast("control")

    assert result.accepted and result.hit
    assert result.resource_spent == 3
    assert enemies[1].health.current == 1000
    assert resolver.records[0]["primary_damage"] == result.damage
    assert resolver.records[0]["secondary_targets"] == []
    assert actor.mana_resource.current < actor.mana_resource.maximum


def test_control_profile_is_identical_to_the_canonical_b2_3a_resolver():
    control_actor, control_enemies, control_state, _, control_result, _ = _cast(
        "control",
        rolls=(1, 100, 100),
    )
    base_actor = create_new_game("azhvielle").player_state
    base_enemy = create_enemy_state("goblin")
    base_enemy.health.maximum = 1000
    base_enemy.health.current = 1000
    base_rng = ScriptedRng(1, 100)
    base_state = CombatState()
    base_result = CombatResolver(base_rng).resolve_move(
        base_actor,
        base_enemy,
        study.MOURNGLASS,
        combat_state=base_state,
        character_run_state=base_actor.character_run_state,
    )

    assert control_result == base_result
    assert control_actor.snapshot() == base_actor.snapshot()
    assert control_enemies[0].health.current == base_enemy.health.current
    assert control_state.momentum.position == base_state.momentum.position


def test_secondary_damage_uses_coefficient_before_target_mitigation():
    _, conservative_enemies, _, conservative, _, _ = _cast("conservative")
    _, moderate_enemies, _, moderate, _, _ = _cast("moderate")
    conservative_record = conservative.records[0]["secondary_targets"][0]
    moderate_record = moderate.records[0]["secondary_targets"][0]

    assert conservative_record["scaled_damage_before_target_defenses"] > 0
    assert moderate_record["scaled_damage_before_target_defenses"] >= (
        conservative_record["scaled_damage_before_target_defenses"]
    )
    assert conservative_record["actual_hp_removed"] == (
        1000 - conservative_enemies[1].health.current
    )
    assert moderate_record["actual_hp_removed"] == (
        1000 - moderate_enemies[1].health.current
    )
    assert moderate_record["actual_hp_removed"] >= conservative_record["actual_hp_removed"]


def test_paired_frost_rolls_do_not_advance_the_battle_random_stream():
    _, _, _, conservative, _, conservative_rng = _cast(
        "conservative",
        secondary_seed=20261201,
    )
    _, _, _, moderate, _, moderate_rng = _cast(
        "moderate",
        secondary_seed=20261201,
    )

    conservative_record = conservative.records[0]["secondary_targets"][0]
    moderate_record = moderate.records[0]["secondary_targets"][0]
    assert conservative_record["frost_roll"] == moderate_record["frost_roll"]
    assert conservative_rng.calls == [(1, 100), (1, 100)]
    assert moderate_rng.calls == [(1, 100), (1, 100)]


def test_missed_primary_does_not_splash_or_attempt_secondary_frost():
    _, enemies, _, resolver, result, _ = _cast(
        "moderate",
        rolls=(100,),
    )

    assert result.accepted and not result.hit
    assert enemies[1].health.current == 1000
    assert resolver.records[0]["secondary_targets"] == []
    assert resolver.records[0]["secondary_frost_attempts"] == 0


def test_splash_resolves_after_primary_target_is_defeated():
    _, enemies, _, resolver, result, _ = _cast(
        "moderate",
        primary_hp=1,
    )

    assert result.hit
    assert not enemies[0].is_alive()
    assert enemies[1].health.current < 1000
    assert resolver.records[0]["secondary_targets"][0]["actual_hp_removed"] > 0


def test_critical_primary_multiplier_is_not_inherited_by_secondary_damage():
    # +5 Momentum supplies a crit chance while keeping the cast on the
    # canonical resolver's critical-roll path.
    actor, enemies, state, resolver, result, _ = _cast(
        "moderate",
        rolls=(1, 1, 100),
        momentum_shift=5,
    )
    assert result.critical
    secondary = enemies[1]
    expected_actor = create_new_game("azhvielle").player_state
    expected_target = create_enemy_state("goblin")
    expected_target.health.maximum = 1000
    expected_target.health.current = 1000
    expected_state = CombatState()
    expected_state.momentum.shift(5)
    original = combat_resolver._scaled_damage_power
    combat_resolver._scaled_damage_power = (
        lambda source, move, passive_output_bonus_bps=0: original(
            source,
            move,
            passive_output_bonus_bps,
        )
        * 50
        // 100
    )
    try:
        expected_damage = combat_resolver._apply_damage(
            expected_actor,
            expected_target,
            next(move for move in expected_actor.combat_moves if move.name == study.MOURNGLASS),
            combat_state=expected_state,
            critical=False,
        )
    finally:
        combat_resolver._scaled_damage_power = original

    assert resolver.records[0]["secondary_targets"][0]["actual_hp_removed"] == expected_damage
    assert secondary.health.current == 1000 - expected_damage


def test_primary_and_secondary_frost_triggers_share_at_most_one_backlash_check():
    actor = create_new_game("azhvielle").player_state
    primary, secondary = create_enemy_state("goblin"), create_enemy_state("goblin")
    for enemy in (primary, secondary):
        enemy.health.maximum = 1000
        enemy.health.current = 1000
    rng = ScriptedRng(1, 100, 100, 1)
    state = CombatState()
    for _ in range(2):
        state.apply_frost_charge(actor, primary)
        state.apply_frost_charge(actor, secondary)
    resolver = study.DiagnosticMournglassResolver("moderate", rng)
    resolver.enemies = (primary, secondary)

    result = resolver.resolve_move(
        actor,
        primary,
        study.MOURNGLASS,
        combat_state=state,
        character_run_state=actor.character_run_state,
    )

    record = resolver.records[0]
    assert result.hit
    assert record["primary_frost_triggered"]
    assert record["secondary_frost_triggers"] == 1
    assert record["primary_backlash_check"]
    assert not record["secondary_backlash_check"]
    assert len(rng.calls) == 4
    assert state.frozen_active(primary)
    assert state.frozen_active(secondary)


def test_secondary_only_frost_trigger_performs_one_backlash_check():
    actor = create_new_game("azhvielle").player_state
    primary, secondary = create_enemy_state("goblin"), create_enemy_state("goblin")
    for enemy in (primary, secondary):
        enemy.health.maximum = 1000
        enemy.health.current = 1000
    rng = ScriptedRng(1, 100, 1, 1)
    state = CombatState()
    state.apply_frost_charge(actor, secondary)
    state.apply_frost_charge(actor, secondary)
    resolver = study.DiagnosticMournglassResolver("moderate", rng)
    resolver.enemies = (primary, secondary)

    result = resolver.resolve_move(
        actor,
        primary,
        study.MOURNGLASS,
        combat_state=state,
        character_run_state=actor.character_run_state,
    )

    record = resolver.records[0]
    assert result.hit
    assert not record["primary_frost_triggered"]
    assert record["secondary_frost_triggers"] == 1
    assert record["secondary_backlash_check"]
    assert record["secondary_backlash_triggered"]
    assert len(rng.calls) == 4
    assert state.frozen_active(actor)


def test_splash_does_not_duplicate_mana_super_or_momentum_contributions():
    control_actor, _, control_state, _, control_result, _ = _cast("control")
    splash_actor, _, splash_state, _, splash_result, _ = _cast("moderate")

    assert control_result.resource_spent == splash_result.resource_spent == 3
    assert (
        control_actor.mana_resource.maximum - control_actor.mana_resource.current
        == splash_actor.mana_resource.maximum - splash_actor.mana_resource.current
    )
    assert control_actor.super_resource.current == splash_actor.super_resource.current
    assert control_state.momentum.position == splash_state.momentum.position


def test_diagnostic_battle_injection_is_restored_after_exit():
    original = viability.Battle
    with pytest.raises(RuntimeError):
        with study.diagnostic_battle_profile("conservative", seed=20261201):
            assert viability.Battle is not original
            raise RuntimeError("test restoration")
    assert viability.Battle is original
