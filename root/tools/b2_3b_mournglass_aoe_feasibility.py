"""Diagnostic-only Mournglass Bloom splash feasibility experiment.

The experimental resolver is installed only around the B2 Surface harness.
No production combat module or authored content is changed by this tool.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import gzip
import hashlib
import io
import json
import random
import statistics
import sys
import tempfile
from collections import Counter
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
ROOT_DIR = TOOL_DIR.parent
SOURCE_ROOT = ROOT_DIR / "src"
for path in (TOOL_DIR, SOURCE_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import b2_2f_surface_difficulty_calibration as calibration
import b2_2e_surface_encounter_pressure as encounter_pressure
import b2_starting_viability_audit as viability
from app.combat import resolver as combat_resolver
from app.combat.combat_state import CombatState
from app.combat.frost import FROST_RULES
from app.combat.resolver import CombatResolver
from app.combat.result import CombatOutcomeType
from app.content.catalog import create_enemy_state
from app.game.new_game import create_new_game
from app.player.progression import xp_required_for_next_level


BASELINE_SHA = "8a170b987f4b3e1425017dd5e8fad59b420e7ccb"
SEEDS = (20261201, 20261202, 20261203)
DAMAGE_PERCENTAGES = (65, 75)
PROFILES = {
    "control": {"secondary_damage_percent": 0, "secondary_frost_percent": 0},
    "conservative": {"secondary_damage_percent": 33, "secondary_frost_percent": 25},
    "moderate": {"secondary_damage_percent": 50, "secondary_frost_percent": 25},
}
GROWTH_PROFILE = "balanced"
ADVANCEMENT_POLICY = "skills_first"
FAILURE_CAP = 8
MOURNGLASS = "Mournglass Bloom"
_MISSING = object()


class _HitNoCritRng:
    """Force a successful, noncritical cast in isolated comparisons."""

    def __init__(self):
        self.calls = 0

    def randint(self, start, end):
        if (start, end) == (1, 100):
            self.calls += 1
            return 1 if self.calls == 1 else 100
        return start

    def choice(self, values):
        return values[0]


class DiagnosticMournglassResolver(CombatResolver):
    """Run the canonical primary cast, then diagnostic-only secondary effects."""

    def __init__(self, profile_id, rng, *, secondary_seed=None):
        if profile_id not in PROFILES:
            raise ValueError(f"unknown AoE profile: {profile_id!r}")
        super().__init__(rng=rng)
        self.profile_id = profile_id
        self.profile = PROFILES[profile_id]
        self.secondary_seed = secondary_seed
        self.enemies = ()
        self.battle_index = 0
        self.records = []

    def resolve_move(
        self,
        actor,
        target,
        move_name,
        *,
        combat_state=None,
        character_run_state=None,
    ):
        move = next(
            (
                candidate
                for candidate in getattr(actor, "combat_moves", ())
                if candidate.name == move_name
            ),
            None,
        )
        if (
            getattr(actor, "drifter_id", None) != "azhvielle"
            or move is None
            or move.name != MOURNGLASS
        ):
            return super().resolve_move(
                actor,
                target,
                move_name,
                combat_state=combat_state,
                character_run_state=character_run_state,
            )

        secondaries = (
            tuple(
                enemy
                for enemy in self.enemies
                if enemy is not target and enemy.is_alive()
            )
            if self.profile["secondary_damage_percent"]
            else ()
        )
        cast_index = len(self.records)
        captured_discharge = [None]
        result = self._resolve_primary_and_capture_discharge(
            actor,
            target,
            move_name,
            combat_state,
            character_run_state,
            captured_discharge,
        )
        record = {
            "battle_index": self.battle_index,
            "cast_index": cast_index,
            "profile_id": self.profile_id,
            "primary_target": target.archetype_id,
            "primary_hit": result.hit,
            "primary_critical": result.critical,
            "primary_damage": result.damage,
            "mana_spent": result.resource_spent,
            "secondary_damage_percent": self.profile["secondary_damage_percent"],
            "secondary_targets": [],
            "primary_frost_triggered": _contains_outcome(
                result.outcomes,
                CombatOutcomeType.FROST_TRIGGERED,
            ),
            "primary_frost_applications": sum(
                outcome.outcome_type
                in {
                    CombatOutcomeType.FROST_APPLIED,
                    CombatOutcomeType.FROST_TRIGGERED,
                }
                for outcome in result.outcomes
            ),
            "primary_backlash_check": _contains_outcome(
                result.outcomes,
                CombatOutcomeType.FROST_TRIGGERED,
            ),
            "primary_backlash_triggered": _contains_outcome(
                result.outcomes,
                CombatOutcomeType.FROST_BACKLASH_TRIGGERED,
            ),
            "secondary_frost_attempts": 0,
            "secondary_frost_applications": 0,
            "secondary_frost_triggers": 0,
            "secondary_backlash_check": False,
            "secondary_backlash_triggered": False,
            "simultaneous_frozen_enemies": 0,
        }
        if (
            not result.accepted
            or not result.hit
            or not self.profile["secondary_damage_percent"]
        ):
            record["simultaneous_frozen_enemies"] = sum(
                enemy.is_alive() and combat_state.frozen_active(enemy)
                for enemy in self.enemies
            ) if combat_state is not None else 0
            self.records.append(record)
            return result

        secondary_triggered = False
        for secondary in secondaries:
            if not secondary.is_alive():
                continue
            scaled_damage, actual_damage = self._apply_splash_damage(
                actor,
                secondary,
                move,
                combat_state,
                captured_discharge[0],
            )
            secondary_record = {
                "target": secondary.archetype_id,
                "scaled_damage_before_target_defenses": scaled_damage,
                "actual_hp_removed": actual_damage,
                "frost_attempted": False,
                "frost_applied": False,
                "frost_triggered": False,
                "frost_roll": None,
            }
            if secondary.is_alive() and actual_damage > 0:
                record["secondary_frost_attempts"] += 1
                secondary_record["frost_attempted"] = True
                frost_roll = self._secondary_roll(
                    cast_index,
                    self.enemies.index(secondary),
                    purpose=1,
                )
                secondary_record["frost_roll"] = frost_roll
                if frost_roll <= self.profile["secondary_frost_percent"]:
                    outcomes = combat_state.apply_frost_charge(actor, secondary)
                    secondary_record["frost_applied"] = any(
                        outcome.outcome_type
                        in {
                            CombatOutcomeType.FROST_APPLIED,
                            CombatOutcomeType.FROST_TRIGGERED,
                        }
                        for outcome in outcomes
                    )
                    secondary_record["frost_triggered"] = _contains_outcome(
                        outcomes,
                        CombatOutcomeType.FROST_TRIGGERED,
                    )
                    record["secondary_frost_applications"] += int(
                        secondary_record["frost_applied"]
                    )
                    record["secondary_frost_triggers"] += int(
                        secondary_record["frost_triggered"]
                    )
                    secondary_triggered = (
                        secondary_triggered or secondary_record["frost_triggered"]
                    )
            record["secondary_targets"].append(secondary_record)

        if (
            secondary_triggered
            and not record["primary_backlash_check"]
            and move.frost_backlash
        ):
            record["secondary_backlash_check"] = True
            backlash_roll = self._secondary_roll(
                cast_index,
                0,
                purpose=2,
            )
            record["secondary_backlash_roll"] = backlash_roll
            if backlash_roll <= FROST_RULES.mournglass_backlash_chance_percent:
                combat_state.apply_frozen(actor, actor)
                record["secondary_backlash_triggered"] = True

        record["simultaneous_frozen_enemies"] = sum(
            enemy.is_alive() and combat_state.frozen_active(enemy)
            for enemy in self.enemies
        )
        self.records.append(record)
        return result

    def _secondary_roll(self, cast_index, target_index, *, purpose):
        if self.secondary_seed is None:
            return self.rng.randint(1, 100)
        value = (
            self.secondary_seed
            ^ ((self.battle_index + 1) * 0x9E3779B1)
            ^ ((cast_index + 1) * 0x85EBCA6B)
            ^ ((target_index + 1) * 0xC2B2AE35)
            ^ (purpose * 0x27D4EB2F)
        )
        return random.Random(value).randint(1, 100)

    def _resolve_primary_and_capture_discharge(
        self,
        actor,
        target,
        move_name,
        combat_state,
        character_run_state,
        captured_discharge,
    ):
        if combat_state is None:
            return super().resolve_move(
                actor,
                target,
                move_name,
                combat_state=combat_state,
                character_run_state=character_run_state,
            )

        previous_instance_value = combat_state.__dict__.get(
            "consume_arcane_discharge",
            _MISSING,
        )
        original = combat_state.consume_arcane_discharge

        def capture_discharge(owner):
            discharge = original(owner)
            if owner is actor:
                captured_discharge[0] = discharge
            return discharge

        combat_state.consume_arcane_discharge = capture_discharge
        try:
            return super().resolve_move(
                actor,
                target,
                move_name,
                combat_state=combat_state,
                character_run_state=character_run_state,
            )
        finally:
            if previous_instance_value is _MISSING:
                del combat_state.consume_arcane_discharge
            else:
                combat_state.consume_arcane_discharge = previous_instance_value

    def _apply_splash_damage(
        self,
        actor,
        target,
        move,
        combat_state,
        arcane_discharge,
    ):
        coefficient = self.profile["secondary_damage_percent"]
        original_scaled_damage = combat_resolver._scaled_damage_power
        scaled_values = []

        def scale_before_defenses(source, scaled_move, passive_output_bonus_bps=0):
            value = original_scaled_damage(
                source,
                scaled_move,
                passive_output_bonus_bps,
            )
            value = value * coefficient // 100
            scaled_values.append(value)
            return value

        combat_resolver._scaled_damage_power = scale_before_defenses
        try:
            actual = combat_resolver._apply_damage(
                actor,
                target,
                move,
                combat_state=combat_state,
                critical=False,
                arcane_discharge=arcane_discharge,
            )
        finally:
            combat_resolver._scaled_damage_power = original_scaled_damage
        return (scaled_values[-1] if scaled_values else 0), actual


def _contains_outcome(outcomes, outcome_type):
    return any(outcome.outcome_type == outcome_type for outcome in outcomes)


@contextmanager
def diagnostic_battle_profile(profile_id, *, seed):
    """Temporarily inject the experiment resolver into the existing harness."""
    original_battle = viability.Battle
    resolvers = []

    def build_battle(player, enemies, **kwargs):
        battle = original_battle(player, enemies, **kwargs)
        diagnostic_resolver = DiagnosticMournglassResolver(
            profile_id,
            battle.rng,
            secondary_seed=seed ^ 0xB23B5EC0,
        )
        diagnostic_resolver.enemies = battle.enemies
        diagnostic_resolver.battle_index = len(resolvers)
        battle.resolver = diagnostic_resolver
        resolvers.append(diagnostic_resolver)
        return battle

    viability.Battle = build_battle
    try:
        yield resolvers
    finally:
        viability.Battle = original_battle


def run_surface_case(profile_id, *, damage_percent, seed, storage_root):
    strategy_id, target_policy, action_policy = encounter_pressure.CHARACTER_PLANS[
        "azhvielle"
    ]
    scenario_id = f"b2-3b-{profile_id}-d{damage_percent}-s{seed}"
    with diagnostic_battle_profile(profile_id, seed=seed) as resolvers:
        with calibration.resolved_surface_damage_scope(damage_percent) as incoming:
            trace = viability.run_surface_viability_scenario(
                "azhvielle",
                strategy_id,
                seed=seed,
                growth_profile=GROWTH_PROFILE,
                advancement_policy=ADVANCEMENT_POLICY,
                target_policy=target_policy,
                action_policy=action_policy,
                surface_momentum_enabled=False,
                mana_cost_profile="current",
                surface_relic="none",
                surface_enemy_hp_percent=100,
                max_failures_per_encounter=FAILURE_CAP,
                storage_root=Path(storage_root) / scenario_id,
            )

    if len(trace["battles"]) != len(resolvers):
        raise RuntimeError("diagnostic battle count diverged from the gameplay trace")
    battle_metrics = []
    for battle, resolver in zip(trace["battles"], resolvers):
        casts = resolver.records
        enemy_phases = _enemy_action_phases(battle)
        primary_damage = sum(cast["primary_damage"] for cast in casts)
        secondary_damage = sum(
            target["actual_hp_removed"]
            for cast in casts
            for target in cast["secondary_targets"]
        )
        player_actions = sum(len(turn.get("commands", ())) for turn in battle["turns"])
        attack_actions = sum(
            command.get("action") == "attack"
            for turn in battle["turns"]
            for command in turn.get("commands", ())
        )
        normal_metrics = _standard_battle_metrics(battle)
        all_attack_damage = (
            normal_metrics["damage_per_player_attack_action"] * attack_actions
        )
        total_damage = all_attack_damage + secondary_damage
        first_enemy_actions = _actions_to_first_enemy_defeat(battle)
        battle_metrics.append({
            "node_id": battle["node_id"],
            "encounter_id": battle["encounter_id"],
            "attempt": battle["attempt"],
            "winner": battle["winner"],
            "enemy_action_phases": enemy_phases,
            "player_actions": player_actions,
            "primary_mournglass_damage": primary_damage,
            "secondary_damage": secondary_damage,
            "all_attack_damage_including_primary": all_attack_damage,
            "total_attack_damage_including_splash": total_damage,
            "damage_per_player_action": (
                total_damage / player_actions
                if player_actions
                else 0
            ),
            "actions_to_first_enemy_defeat": first_enemy_actions,
            "healing_actions": sum(
                event.get("type") == "healing"
                for turn in battle["turns"]
                for event in turn.get("events", ())
            ),
            "hp_restored": sum(
                event.get("amount", 0)
                for turn in battle["turns"]
                for event in turn.get("events", ())
                if event.get("type") == "healing"
            ),
            "mana_spent": sum(cast["mana_spent"] for cast in casts),
            "all_battle_mana_spent": normal_metrics["mana_spent"],
            "casts": casts,
        })

    all_casts = [cast for resolver in resolvers for cast in resolver.records]
    standard_attack_actions = sum(
        command.get("action") == "attack"
        for battle in trace["battles"]
        for turn in battle["turns"]
        for command in turn.get("commands", ())
    )
    all_player_actions = sum(metric["player_actions"] for metric in battle_metrics)
    primary_damage = sum(cast["primary_damage"] for cast in all_casts)
    secondary_damage = sum(
        target["actual_hp_removed"]
        for cast in all_casts
        for target in cast["secondary_targets"]
    )
    control_stats = _aggregate_standard_metrics(trace)
    all_attack_damage = sum(
        metric["all_attack_damage_including_primary"]
        for metric in battle_metrics
    )
    total_damage = all_attack_damage + secondary_damage
    return {
        "case_id": scenario_id,
        "profile_id": profile_id,
        "secondary_damage_percent": PROFILES[profile_id]["secondary_damage_percent"],
        "secondary_frost_percent": PROFILES[profile_id]["secondary_frost_percent"],
        "surface_damage_percent": damage_percent,
        "surface_momentum_enabled": False,
        "seed": seed,
        "strategy_id": strategy_id,
        "target_policy": target_policy,
        "action_policy": action_policy,
        "growth_profile": GROWTH_PROFILE,
        "advancement_policy": ADVANCEMENT_POLICY,
        "stop_reason": trace["stop_reason"],
        "hub_arrived": trace["stop_reason"] == "hub_reached",
        "defeats": sum(battle["winner"] == "enemy" for battle in trace["battles"]),
        "stopping_encounter": (
            trace["stop_reason"].split(":", 1)[1]
            if trace["stop_reason"].startswith("retry_cap:")
            else None
        ),
        "end_resources": {
            "gold": trace["end"]["shared_gold"],
            "hp": trace["end"]["health"],
            "mana": trace["end"]["mana"],
        },
        "control_metrics": control_stats,
        "primary_damage": primary_damage,
        "secondary_damage": secondary_damage,
        "all_attack_damage_including_primary": all_attack_damage,
        "total_attack_damage_including_splash": total_damage,
        "damage_per_player_action": (
            total_damage / all_player_actions
            if all_player_actions
            else 0
        ),
        "first_enemy_actions_by_battle": {
            f"{row['node_id']}#{row['attempt']}": row["actions_to_first_enemy_defeat"]
            for row in battle_metrics
        },
        "enemy_action_phases": sum(row["enemy_action_phases"] for row in battle_metrics),
        "healing_actions": sum(row["healing_actions"] for row in battle_metrics),
        "hp_restored": sum(row["hp_restored"] for row in battle_metrics),
        "mana_spent": sum(row["mana_spent"] for row in battle_metrics),
        "frost_attempts": sum(cast["secondary_frost_attempts"] for cast in all_casts),
        "secondary_frost_applications": sum(
            cast["secondary_frost_applications"] for cast in all_casts
        ),
        "primary_frost_triggers": sum(cast["primary_frost_triggered"] for cast in all_casts),
        "primary_frost_applications": sum(
            cast["primary_frost_applications"] for cast in all_casts
        ),
        "secondary_frost_triggers": sum(
            cast["secondary_frost_triggers"] for cast in all_casts
        ),
        "frozen_enemies_peak": max(
            (cast["simultaneous_frozen_enemies"] for cast in all_casts),
            default=0,
        ),
        "frost_backlash_checks": sum(
            cast["primary_backlash_check"] or cast["secondary_backlash_check"]
            for cast in all_casts
        ),
        "frost_backlash_events": sum(
            cast["primary_backlash_triggered"] or cast["secondary_backlash_triggered"]
            for cast in all_casts
        ),
        "goblin_lord": _goblin_lord_summary(battle_metrics),
        "battle_metrics": battle_metrics,
        "battle_trace": trace,
        "incoming_damage_evidence": incoming,
    }


def _aggregate_standard_metrics(trace):
    # The established B2.2 combat metric routine is used as the control lens.
    from b2_2d_surface_sensitivity import _combat_metrics

    return [
        _combat_metrics(battle)
        for battle in trace["battles"]
    ]


def _standard_battle_metrics(battle):
    from b2_2d_surface_sensitivity import _combat_metrics

    return _combat_metrics(battle)


def _enemy_action_phases(battle):
    enemies = {
        enemy.get("name")
        for enemy in battle.get("battle_start", {}).get("enemies", ())
    }
    enemies.update(battle.get("battle_start", {}).get("enemy_labels", ()))
    count = 0
    opening = battle.get("driver_start", {}).get("opening_events", ())
    if any(
        event.get("actor") in enemies
        and event.get("type") in {"damage", "miss", "utility", "defend"}
        for event in opening
    ):
        count += 1
    for turn in battle.get("turns", ()):
        if any(
            event.get("actor") in enemies
            and event.get("type") in {"damage", "miss", "utility", "defend"}
            for event in turn.get("events", ())
        ):
            count += 1
    return count


def _actions_to_first_enemy_defeat(battle):
    enemies = battle.get("battle_start", {}).get("enemies", ())
    if not enemies:
        return None
    if enemies[0].get("hp", {}).get("current", 0) <= 0:
        return 0
    for index, turn in enumerate(battle.get("turns", ()), start=1):
        after = turn.get("after", {}).get("enemies", ())
        if after and after[0].get("hp", 0) <= 0:
            return index
    return None


def _goblin_lord_summary(battles):
    matches = [row for row in battles if row["node_id"] == "surface_goblin_lord"]
    return {
        "attempts": len(matches),
        "victories": sum(row["winner"] == "player" for row in matches),
        "defeats": sum(row["winner"] == "enemy" for row in matches),
        "mournglass_casts": sum(len(row["casts"]) for row in matches),
        "primary_damage": sum(
            cast["primary_damage"] for row in matches for cast in row["casts"]
        ),
        "secondary_damage": sum(
            target["actual_hp_removed"]
            for row in matches
            for cast in row["casts"]
            for target in cast["secondary_targets"]
        ),
        "healing_actions": sum(row["healing_actions"] for row in matches),
        "mana_spent": sum(row["mana_spent"] for row in matches),
    }


def build_cases():
    return [
        {
            "profile_id": profile_id,
            "damage_percent": damage_percent,
            "seed": seed,
        }
        for profile_id in PROFILES
        for damage_percent in DAMAGE_PERCENTAGES
        for seed in SEEDS
    ]


def run_phase_one(*, storage_root):
    scenarios = []
    for case in build_cases():
        scenario = run_surface_case(
            case["profile_id"],
            damage_percent=case["damage_percent"],
            seed=case["seed"],
            storage_root=storage_root,
        )
        scenarios.append(scenario)
    return scenarios


def _level_player(player, target_level, *, passive_skill_ids=()):
    total_xp = sum(
        xp_required_for_next_level(level)
        for level in range(1, target_level)
    )
    levels_gained = player.gain_experience(total_xp)
    if levels_gained != target_level - 1:
        raise RuntimeError("diagnostic XP did not reach the requested level")
    for skill_id in passive_skill_ids:
        player.purchase_advancement(skill_id)
    while player.growth_points:
        values = player.character.permanent_stats.as_dict()
        candidates = ("intelligence", "spirit", "constitution")
        eligible = [name for name in candidates if values[name] < 100]
        stat = min(eligible, key=lambda name: (values[name], candidates.index(name))) if eligible else None
        if stat is None:
            break
        player.increase_permanent_stat(stat)
    player.health.current = player.health.maximum
    player.mana_resource.current = player.mana_resource.maximum


def _one_cast_profile(
    profile_id,
    *,
    level,
    enemy_count,
    seed,
    passive_skill_ids=(),
    component_id=None,
    starting_momentum=5,
):
    from app.combat.battle import Battle

    game = create_new_game("azhvielle")
    player = game.player_state
    if level > 1:
        _level_player(
            player,
            level,
            passive_skill_ids=passive_skill_ids,
        )
    elif passive_skill_ids:
        raise ValueError("diagnostic passives require earned Growth Points")
    if component_id is not None:
        player.signature_weapon_state.install_component("haft", component_id)
    enemies = tuple(create_enemy_state("goblin") for _ in range(enemy_count))
    for enemy in enemies:
        enemy.health.maximum = 10_000
        enemy.health.current = 10_000
    rng = _HitNoCritRng()
    battle = Battle(player, enemies, rng=rng, defer_start=True)
    resolver = DiagnosticMournglassResolver(
        profile_id,
        rng,
        secondary_seed=seed ^ 0xB23B5EC0,
    )
    resolver.enemies = battle.enemies
    battle.resolver = resolver
    battle.combat_state.momentum.shift(starting_momentum - 5)
    before_mana = player.mana_resource.current
    before_super = player.super_resource.current
    before_momentum = battle.combat_state.momentum.position
    target = battle.enemies[0]
    move = next(move for move in player.combat_moves if move.name == MOURNGLASS)
    target_hp_before = [enemy.health.current for enemy in enemies]
    move_result = resolver.resolve_move(
        player,
        target,
        move.name,
        combat_state=battle.combat_state,
        character_run_state=player.character_run_state,
    )
    record = resolver.records[-1]
    total_damage = record["primary_damage"] + sum(
        secondary["actual_hp_removed"]
        for secondary in record["secondary_targets"]
    )
    return {
        "level": level,
        "enemy_count": enemy_count,
        "profile_id": profile_id,
        "primary_critical": move_result.critical,
        "mana_cost": move_result.resource_spent,
        "mana_before": before_mana,
        "mana_after": player.mana_resource.current,
        "super_before": before_super,
        "super_after": player.super_resource.current,
        "momentum_before": before_momentum,
        "momentum_after": battle.combat_state.momentum.position,
        "enemy_hp_before": target_hp_before,
        "enemy_hp_after": [enemy.health.current for enemy in enemies],
        "primary_damage": record["primary_damage"],
        "secondary_damage": sum(
            secondary["actual_hp_removed"]
            for secondary in record["secondary_targets"]
        ),
        "total_damage": total_damage,
        "damage_per_mana": total_damage / move_result.resource_spent
        if move_result.resource_spent
        else 0,
        "scaled_secondary_values": [
            target["scaled_damage_before_target_defenses"]
            for target in record["secondary_targets"]
        ],
        "frozen_enemy_count": record["simultaneous_frozen_enemies"],
        "record": record,
        "effective_stats": player.character.permanent_stats.as_dict(),
        "move_power": move.power,
        "move_accuracy": move.accuracy,
        "move_scales_with": [value.value for value in move.scales_with],
        "equipment_effects": [
            {
                "kind": effect.kind.value,
                "value": effect.value,
                "damage_class": (
                    effect.damage_class.value if effect.damage_class is not None else None
                ),
                "mechanic": effect.mechanic,
                "condition": effect.condition.value,
            }
            for effect in player.combat_passive_effects
        ],
        "purchased_passive_skill_ids": list(player.purchased_passive_skill_ids),
        "signature_weapon_id": player.signature_weapon_state.weapon_id,
        "signature_weapon_components": player.signature_weapon_state.components,
        "mournglass_effective_accuracy": move.accuracy,
    }


def run_phase_two():
    rows = []
    for profile_id in ("control", "conservative", "moderate"):
        for level in (1, 25, 75):
            for enemy_count in (1, 2, 3, 4):
                rows.append(
                    _one_cast_profile(
                        profile_id,
                        level=level,
                        enemy_count=enemy_count,
                        seed=20261201 + level * 10 + enemy_count,
                    )
                )
    spell_rows = []
    for level in (1, 25, 75):
        for enemy_count in (1, 2, 3, 4):
            for move_name in (
                "Scepter Sweep",
                "Gloamweight Sepulcher",
                "Gravemantle Rupture",
            ):
                spell_rows.append(
                    _one_cast_other_move(
                        move_name,
                        level=level,
                        enemy_count=enemy_count,
                        seed=20262000 + level * 10 + enemy_count,
                    )
                )

    saturation_rows = [
        _repeat_cast_saturation(
            profile_id,
            level=level,
            enemy_count=enemy_count,
            starting_momentum=starting_momentum,
            seed=20263000 + level * 10 + enemy_count + starting_momentum,
        )
        for profile_id in ("conservative", "moderate")
        for level in (1, 25, 75)
        for enemy_count in (2, 3, 4)
        for starting_momentum in (5, 10)
    ]

    equipment_passive_rows = []
    for level, component_id in (
        (25, "m8_needle_haft_ashwood_grade_ii"),
        (75, "m8_needle_haft_ashwood_grade_iv"),
    ):
        for enemy_count in (1, 4):
            for label, passives, component in (
                ("p01_p04", ("azhvielle_p01", "azhvielle_p04"), None),
                ("grade_component", (), component_id),
                ("p01_p04_plus_grade_component", ("azhvielle_p01", "azhvielle_p04"), component_id),
            ):
                row = _one_cast_profile(
                    "moderate",
                    level=level,
                    enemy_count=enemy_count,
                    seed=20264000 + level * 10 + enemy_count,
                    passive_skill_ids=passives,
                    component_id=component,
                )
                row["sensitivity_id"] = label
                row["equipment_unlock_note"] = (
                    "Grade II component requires its approved Floor II progression gate."
                    if level == 25
                    else "Grade IV component requires the approved Floor IV clear gate."
                )
                equipment_passive_rows.append(row)
    return {
        "single_cast_mournglass": rows,
        "single_cast_other_moves": spell_rows,
        "three_cast_no_response_saturation": saturation_rows,
        "passive_and_component_sensitivity": equipment_passive_rows,
    }


def _one_cast_other_move(move_name, *, level, enemy_count, seed):
    from app.combat.battle import Battle

    game = create_new_game("azhvielle")
    player = game.player_state
    if level > 1:
        _level_player(player, level)
    enemies = tuple(create_enemy_state("goblin") for _ in range(enemy_count))
    for enemy in enemies:
        enemy.health.maximum = 10_000
        enemy.health.current = 10_000
    rng = _HitNoCritRng()
    battle = Battle(player, enemies, rng=rng, defer_start=True)
    before_mana = player.mana_resource.current
    before_hp = player.health.current
    before_super = player.super_resource.current
    move = next(move for move in player.combat_moves if move.name == move_name)
    result = battle.resolver.resolve_move(
        player,
        enemies[0],
        move.name,
        combat_state=battle.combat_state,
        character_run_state=player.character_run_state,
    )
    return {
        "level": level,
        "enemy_count": enemy_count,
        "move_name": move_name,
        "move_power": move.power,
        "resource_cost": result.resource_spent,
        "hit": result.hit,
        "critical": result.critical,
        "primary_damage": result.damage,
        "damage_per_mana": (
            result.damage / result.resource_spent if result.resource_spent else None
        ),
        "mana_before": before_mana,
        "mana_after": player.mana_resource.current,
        "backlash_hp_lost": before_hp - player.health.current,
        "super_gained": player.super_resource.current - before_super,
        "momentum_after": battle.combat_state.momentum.position,
    }


def _repeat_cast_saturation(
    profile_id,
    *,
    level,
    enemy_count,
    starting_momentum,
    seed,
):
    from app.combat.battle import Battle

    game = create_new_game("azhvielle")
    player = game.player_state
    if level > 1:
        _level_player(player, level)
    enemies = tuple(create_enemy_state("goblin") for _ in range(enemy_count))
    for enemy in enemies:
        enemy.health.maximum = 10_000
        enemy.health.current = 10_000
    rng = random.Random(seed)
    battle = Battle(player, enemies, rng=rng, defer_start=True)
    battle.combat_state.momentum.shift(starting_momentum - 5)
    resolver = DiagnosticMournglassResolver(
        profile_id,
        rng,
        secondary_seed=seed ^ 0xB23B5EC0,
    )
    resolver.enemies = battle.enemies
    battle.resolver = resolver
    before_super = player.super_resource.current
    before_mana = player.mana_resource.current
    steps = []
    for _ in range(3):
        if not player.is_alive() or not enemies[0].is_alive():
            break
        before_position = battle.combat_state.momentum.position
        result = resolver.resolve_move(
            player,
            enemies[0],
            MOURNGLASS,
            combat_state=battle.combat_state,
            character_run_state=player.character_run_state,
        )
        if not result.accepted:
            break
        steps.append({
            "hit": result.hit,
            "critical": result.critical,
            "primary_damage": result.damage,
            "secondary_damage": sum(
                target["actual_hp_removed"]
                for target in resolver.records[-1]["secondary_targets"]
            ),
            "mana_spent": result.resource_spent,
            "super_gained": player.super_resource.current - before_super,
            "momentum_before": before_position,
            "momentum_after": battle.combat_state.momentum.position,
            "frozen_enemies": resolver.records[-1]["simultaneous_frozen_enemies"],
            "secondary_frost_attempts": resolver.records[-1]["secondary_frost_attempts"],
            "secondary_frost_applications": resolver.records[-1]["secondary_frost_applications"],
        })
        before_super = player.super_resource.current
        battle.combat_state.complete_accepted_action(player, enemies)
    return {
        "profile_id": profile_id,
        "level": level,
        "enemy_count": enemy_count,
        "starting_momentum_position": starting_momentum,
        "ending_momentum_position": battle.combat_state.momentum.position,
        "mana_spent": before_mana - player.mana_resource.current,
        "super_gained": player.super_resource.current,
        "maximum_simultaneous_frozen": max(
            (step["frozen_enemies"] for step in steps),
            default=0,
        ),
        "cast_count": len(steps),
        "steps": steps,
        "assumption": "Three player casts are resolved without enemy responses; status durations are not advanced. This is a control-saturation ceiling, not a battle outcome.",
    }


def summarize(scenarios):
    rows = []
    for profile_id in PROFILES:
        for damage_percent in DAMAGE_PERCENTAGES:
            group = [
                row
                for row in scenarios
                if row["profile_id"] == profile_id
                and row["surface_damage_percent"] == damage_percent
            ]
            lords = [row["goblin_lord"] for row in group]
            rows.append({
                "profile_id": profile_id,
                "surface_damage_percent": damage_percent,
                "journeys": len(group),
                "hub_arrivals": sum(row["hub_arrived"] for row in group),
                "total_defeats": sum(row["defeats"] for row in group),
                "mean_defeats": statistics.mean(row["defeats"] for row in group),
                "stopping_encounters": dict(Counter(
                    row["stopping_encounter"]
                    for row in group
                    if row["stopping_encounter"]
                )),
                "mean_primary_damage": statistics.mean(row["primary_damage"] for row in group),
                "mean_secondary_damage": statistics.mean(row["secondary_damage"] for row in group),
                "mean_damage_per_player_action": statistics.mean(
                    row["damage_per_player_action"] for row in group
                ),
                "mean_enemy_action_phases": statistics.mean(
                    row["enemy_action_phases"] for row in group
                ),
                "mean_healing_actions": statistics.mean(row["healing_actions"] for row in group),
                "mean_hp_restored": statistics.mean(row["hp_restored"] for row in group),
                "mean_mana_spent": statistics.mean(row["mana_spent"] for row in group),
                "secondary_frost_attempts": sum(row["frost_attempts"] for row in group),
                "secondary_frost_applications": sum(
                    row["secondary_frost_applications"] for row in group
                ),
                "primary_frost_triggers": sum(row["primary_frost_triggers"] for row in group),
                "primary_frost_applications": sum(
                    row["primary_frost_applications"] for row in group
                ),
                "secondary_frost_triggers": sum(
                    row["secondary_frost_triggers"] for row in group
                ),
                "max_simultaneous_frozen": max(
                    row["frozen_enemies_peak"] for row in group
                ),
                "frost_backlash_checks": sum(row["frost_backlash_checks"] for row in group),
                "frost_backlash_events": sum(row["frost_backlash_events"] for row in group),
                "goblin_lord_attempts": sum(row["attempts"] for row in lords),
                "goblin_lord_wins": sum(row["victories"] for row in lords),
                "goblin_lord_primary_damage": sum(row["primary_damage"] for row in lords),
                "goblin_lord_secondary_damage": sum(row["secondary_damage"] for row in lords),
                "goblin_lord_healing_actions": sum(row["healing_actions"] for row in lords),
                "goblin_lord_mana_spent": sum(row["mana_spent"] for row in lords),
            })
    return rows


def build_evidence(*, storage_root):
    source_files = (
        Path(__file__),
        Path(viability.__file__),
        Path(encounter_pressure.__file__),
        Path(calibration.__file__),
        ROOT_DIR / "src" / "app" / "combat" / "resolver.py",
        ROOT_DIR / "src" / "app" / "combat" / "battle.py",
        ROOT_DIR / "src" / "app" / "content" / "drifters" / "azhvielle" / "drifter.py",
    )
    phase_one = run_phase_one(storage_root=storage_root)
    phase_two = run_phase_two()
    return {
        "format": "dd-b2-3b-mournglass-aoe-evidence-v1",
        "baseline_sha": BASELINE_SHA,
        "scope": "Diagnostic-only Mournglass Bloom splash and Frost propagation; no production changes.",
        "runtime": sys.version,
        "phase_one_design": {
            "profiles": PROFILES,
            "surface_damage_percentages": list(DAMAGE_PERCENTAGES),
            "surface_momentum": "disabled for both factions; no later dungeon scenarios were included",
            "advancement": ADVANCEMENT_POLICY,
            "growth_profile": GROWTH_PROFILE,
            "strategy": encounter_pressure.CHARACTER_PLANS["azhvielle"],
            "seeds": list(SEEDS),
            "journey_count": len(phase_one),
            "failure_cap_per_encounter": FAILURE_CAP,
            "mana_cost_baseline": 3,
            "secondary_frost_randomness": (
                "Per-scenario, cast, target, and purpose deterministic draws;"
                " independent of the canonical battle RNG and paired across profiles."
            ),
        },
        "phase_one_summary": summarize(phase_one),
        "phase_one_scenarios": phase_one,
        "phase_two_design": {
            "profiles": ["control", "conservative", "moderate"],
            "levels": [1, 25, 75],
            "enemy_counts": [1, 2, 3, 4],
            "enemy_archetype": "Goblin at authored tier, HP raised only for nonlethal one-cast measurement; no enemy definition changed.",
            "level_progression": "XP and three Growth Points per level granted through PlayerState.gain_experience; remaining points spent through PlayerState.increase_permanent_stat using the lowest current value among Intelligence, Spirit, and Constitution. The separate passive sensitivity purchases authored skills through PlayerState.purchase_advancement.",
            "passive_and_equipment": "Base loadout is the authored starting signature weapon. Sensitivity equips the authored M8.2 Grade-II haft at level 25 and Grade-IV haft at level 75, with approved progression prerequisites called out. P01 and P04 are separately purchased through PlayerState; all combat effects flow through the canonical resolver.",
            "mana_efficiency": "Mournglass is compared with the other available non-Super damage moves using fresh combat states. Zero-cost physical damage has no finite damage-per-Mana ratio.",
            "crowd_control_limit": "Three-cast stress cases resolve without enemy responses to show an upper bound on immediate freeze saturation; they do not claim normal battle status duration or enemy-action outcomes.",
            "momentum_and_super": "Repeated-cast stress cases compare neutral position 5 with Drifter maximum position 10. Splash hits use per-target outgoing damage modifiers but never add independent Momentum shifts or Super awards.",
        },
        "phase_two": phase_two,
        "source_sha256": {
            str(path.relative_to(ROOT_DIR)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in source_files
        },
        "command": list(sys.argv),
        "note": "Control is the unchanged canonical primary resolver. Experimental secondary damage uses resolver._apply_damage and only scales _scaled_damage_power before target defenses; no second resolver call, resource charge, critical, Super, or Momentum contribution is made. The final campaign evidence isolates secondary Frost rolls from the canonical battle RNG so adding splash cannot shift later primary hit or critical draws.",
    }


def write_archive(evidence, output):
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode("utf-8")
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", compresslevel=9, mtime=0) as stream:
        stream.write(raw)
    path.write_bytes(buffer.getvalue())
    return {
        "path": str(path),
        "bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest().upper(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        default="docs/current/milestones/b2-3b-mournglass-aoe-feasibility.json.gz",
    )
    parser.add_argument("--storage-root", default=None)
    args = parser.parse_args(argv)
    if args.storage_root:
        storage_root = Path(args.storage_root)
        storage_root.mkdir(parents=True, exist_ok=True)
        evidence = build_evidence(storage_root=storage_root)
    else:
        with tempfile.TemporaryDirectory(prefix="dd-b2-3b-") as temporary:
            evidence = build_evidence(storage_root=Path(temporary))
    archive = write_archive(evidence, args.output)
    print(json.dumps({
        "baseline_sha": BASELINE_SHA,
        "journeys": len(evidence["phase_one_scenarios"]),
        "phase_two_cases": sum(
            len(rows)
            for rows in evidence["phase_two"].values()
        ),
        "archive": archive,
        "summary": evidence["phase_one_summary"],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
