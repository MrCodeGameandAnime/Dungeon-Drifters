"""Audit and measure separately versioned, diagnostic-only combat policies."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
import gzip
import hashlib
import io
import json
import sys
import tempfile
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
ROOT_DIR = TOOL_DIR.parent
REPO_DIR = ROOT_DIR.parent
for path in (TOOL_DIR, ROOT_DIR / "src"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import b2_2d_surface_sensitivity as sensitivity
import b2_2e_surface_encounter_pressure as encounter_pressure
import b2_2f_surface_difficulty_calibration as calibration
import b2_3c_mournglass_policy_reassessment as azh_study
import b2_starting_viability_audit as viability
from app.commands.battle import (
    ActionIntent,
    ChooseAction,
    ChooseHealingTarget,
    ChooseInventoryCommand,
    ChooseInventoryCompanion,
    ChooseInventoryItem,
    ChooseMove,
    ChooseTarget,
    ConfirmInventoryUse,
)
from app.combat import resolver
from app.combat.arcane import ArcaneDischarge, GRAVEMANTLE_RULES
from app.combat.battle import Battle
from app.combat.frost import FROST_RULES, FROST_ATTACK_MECHANIC
from app.combat.move import DamageType, MoveKind, ResourceType, TargetType
from app.combat.storm import (
    HYDRO_WHIP_MECHANIC,
    LIGHTNING_PALM_MECHANIC,
    STORM_RULES,
    TEMPEST_SURGE_MECHANIC,
)
from app.combat.status_state import (
    BURN_DURATION_TICKS,
    POISON_DURATION_TICKS,
    burn_damage_per_tick,
    poison_damage_per_tick,
)
from app.content.hub_economy import get_supply_item
from app.player.character_run_state import InfusionKind, PreparedPayloadId
from app.presentation.battle_models import InteractionPhase
from app.player.run_items import InventoryCommand


BASELINE_SHA = "137fcd3daad3b503b8b5f0e6e847b91efb72bc4e"
SEEDS = (20261201, 20261202, 20261203)
DRIFTER_IDS = ("branoc", "azhvielle", "zhaivra", "joruun")
DAMAGE_PERCENTAGES = (65, 75)
FAILURE_CAP = 8
STRATEGY_IDS = {drifter_id: f"b2_3d_{drifter_id}" for drifter_id in DRIFTER_IDS}
RESOURCE_SHADOW_BASE = 0.65
RESOURCE_SHADOW_SCARCITY = 1.2
SUPER_SHADOW_PER_POINT = 0.06
EXPECTED_CRIT_DAMAGE_FACTOR = 0.5

POLICY_AUDIT = {
    "branoc": [
        "The historical policy selected Brace whenever available, even when no physical pressure justified the setup.",
        "Its follow-up check was useful but coupled Ironwake selection to Brace instead of comparing it with reliable immediate kills.",
        "Crestgrave and Cinderlung were not compared against Ironwake by target-specific resolved damage.",
    ],
    "azhvielle": [
        "B2.3C removed the three-cast ceiling but continued to prioritize Frost with a fixed action order and independent target choice.",
        "It did not compare Frost control with Arcane Overcharge/Break payoffs or a direct elimination on the same target.",
        "The fixed Healing, Mana Potion, Super, Heal, and Defend thresholds did not account for current enemy pressure.",
    ],
    "zhaivra": [
        "Historical Surface policies prepared infusions only for the Goblin Lord and primarily selected Poison by study configuration.",
        "The policy could prepare before emergency healing, spent Infused Barb without evaluating status value, and ranked regular attacks by power/accuracy without a resource shadow cost.",
        "Targeting preserved existing burn/poison without checking remaining ticks, value, or refresh gain; boss healing was delayed and Defend disabled.",
    ],
    "joruun": [
        "The historical policy used a fixed 65-HP/Shaman setup threshold and a predetermined partial or full sequence.",
        "It did not compare the sequence's resolved damage per action, resource cost, stun chance, or setup exposure with direct attacks.",
        "Separate move and target heuristics could abandon the target used for setup.",
    ],
    "shared": [
        "Move and target were independently selected, so target-sensitive setup/value decisions could diverge.",
        "Expected damage ranking omitted defender mitigation, passive/equipment scaling, target HP, elimination value, and current status value.",
        "No consistent, state-aware comparison covered healing, Defend, consumables, Super, and attack denial.",
    ],
}

SCORING_ASSUMPTIONS = {
    "damage": "Use the authoritative resolver's non-mutating final-hit-chance and landed-damage calculations, including current attributes, equipment, passives, mitigation, Brace, Arcane, Storm, and current Momentum. Apply expected critical damage from the current capped critical chance; never roll RNG.",
    "elimination": "When a legal hit can eliminate a target, add its expected next enemy-action pressure multiplied by hit probability. Current frozen/stunned enemies have zero immediate action pressure.",
    "mana": "Subtract effective Mana cost times 0.65 + 1.2 * (1 - current Mana / maximum Mana). This gives Mana a tactical opportunity cost that rises as the reserve falls, without a cast limit or fixed reservation.",
    "super": "Subtract 0.06 points per Super resource point when comparing an offered Super with regular actions; do not impose an unavailability or once-per-encounter preference beyond the authoritative meter.",
    "dot": "Evaluate authored Burn/Poison potency and duration, cap value by remaining enemy HP, and score only the incremental value over the active status. Discount delayed damage by 25% for uncertainty that the target survives long enough.",
    "frost": "Value Frost charges progressively; completion on the third successful application includes one expected denied enemy action and up to the authored three Frostbite ticks. No value is assigned for adding charges to an already Frozen target.",
    "storm": "Compare direct Lightning Palm, one-status payoffs, and same-target setup sequences by expected damage per player action after Mana and estimated intervening enemy-action costs. Use the authored Storm bonuses and 35% Conductive stun chance.",
    "arcane": "A Rupture candidate includes expected incremental next-spell value from Overcharge and hit-dependent Break, discounted for the added action and expected authored backlash; no global mechanic or combat state is changed.",
    "survival": "Estimate the next enemy phase from the average of each living enemy's currently affordable authored move set, matching the game's uniform legal-move selection. Scale the estimate by the active diagnostic Surface damage percentage. Choose healing only when missing HP, current HP, and pressure indicate a survival need; choose Defend when its authored mitigation materially changes that risk.",
    "ties": "Break score ties lexically by authored move name and stable enemy target ID. Recompute after every resolved action.",
    "information": "Use only current player/enemy state, authored content, current enabled choices, and the explicitly configured current Surface damage setting. No future enemy intent, future RNG, or RNG draws are inspected.",
}

_SURFACE_DAMAGE_PERCENT = 100


def _target_id(index):
    return f"enemy_{index + 1}"


def _enemy_pairs(battle):
    return [
        (_target_id(index), enemy)
        for index, enemy in enumerate(battle.enemies)
        if enemy.is_alive()
    ]


def _resource_cost(actor, target, move, combat_state):
    context = resolver._capture_passive_context(actor, target, move, combat_state)
    return resolver._effective_resource_cost(
        actor,
        target,
        move,
        combat_state,
        context,
    )


def _resource_penalty(actor, target, move, combat_state, *, mana_current=None):
    cost = _resource_cost(actor, target, move, combat_state)
    if move.resource_type is ResourceType.MANA:
        maximum = max(1, actor.mana_resource.maximum)
        current = actor.mana_resource.current if mana_current is None else mana_current
        ratio = min(1.0, current / maximum)
        weight = RESOURCE_SHADOW_BASE + RESOURCE_SHADOW_SCARCITY * (1 - ratio)
        return cost * weight
    if move.resource_type is ResourceType.SUPER:
        return cost * SUPER_SHADOW_PER_POINT
    return 0.0


def _arcane_discharge(battle, actor, target, *, assume_break=False):
    state = battle.combat_state
    if not state.arcane_overcharge_active(actor):
        return None
    broken_target = target if assume_break or state.gravemantle_break_active(target) else None
    return ArcaneDischarge(
        spell_bonus_percent=GRAVEMANTLE_RULES.overcharge_bonus_percent,
        broken_target=broken_target,
        break_reduction_percent=(
            GRAVEMANTLE_RULES.break_mitigation_reduction_percent
            if broken_target is not None
            else 0
        ),
        instability_was_active=state.arcane_instability_active(actor),
    )


def _storm_bonus(battle, actor, target, move):
    if getattr(move, "mechanic", None) != LIGHTNING_PALM_MECHANIC:
        return 0
    conductive = battle.combat_state.conductive_active(actor, target)
    turbulence = battle.combat_state.turbulence_active(actor, target)
    if conductive and turbulence:
        return STORM_RULES.lightning_storm_damage_bonus_percent
    if conductive:
        return STORM_RULES.conductive_damage_bonus_percent
    if turbulence:
        return STORM_RULES.turbulence_damage_bonus_percent
    return 0


def _resolved_damage(actor, target, move, battle, *, discharge=None, storm_bonus=None, follow_up=None):
    state = battle.combat_state
    actor_context = resolver._capture_passive_context(actor, target, move, state)
    target_context = resolver._capture_passive_context(target, actor, move, state)
    if follow_up is None:
        follow_up = (
            state.brace_follow_up_damage_bonus_percent(actor, move.mechanic)
            if move.mechanic == "heavy_attack"
            else 0
        )
    if discharge is None and move.is_spell:
        discharge = _arcane_discharge(battle, actor, target)
    if storm_bonus is None:
        storm_bonus = _storm_bonus(battle, actor, target, move)
    damage = resolver._landed_damage(
        actor,
        target,
        move,
        combat_state=state,
        follow_up_damage_bonus_percent=follow_up,
        arcane_discharge=discharge,
        storm_damage_bonus_percent=storm_bonus,
        actor_effect_context=actor_context,
        target_effect_context=target_context,
    )
    hit_percent = resolver._final_hit_chance(
        actor,
        target,
        move,
        actor_effect_context=actor_context,
        target_effect_context=target_context,
        combat_state=state,
    )
    crit_percent = resolver._final_crit_chance(
        actor,
        move,
        target,
        state,
        actor_context,
    )
    effective_crit_percent = max(0, crit_percent)
    expected = damage * hit_percent / 100 * (
        1 + effective_crit_percent / 100 * EXPECTED_CRIT_DAMAGE_FACTOR
    )
    return {
        "expected_damage": min(float(target.health.current), expected),
        "hit_percent": hit_percent,
        "critical_percent": crit_percent,
        "on_hit_damage": damage,
    }


def _eligible_enemy_moves(enemy):
    return tuple(
        move
        for move in enemy.combat_moves
        if move.resource_type is ResourceType.NONE
        or (
            move.resource_type is ResourceType.MANA
            and enemy.mana_resource.can_afford(move.resource_cost)
        )
    )


def _scaled_incoming(amount):
    if _SURFACE_DAMAGE_PERCENT >= 100:
        return amount
    return max(1, amount * _SURFACE_DAMAGE_PERCENT // 100) if amount else 0


def _enemy_action_profile(battle, enemy):
    actor = battle.player_state
    state = battle.combat_state
    eligible = _eligible_enemy_moves(enemy)
    if not eligible or state.frozen_active(enemy) or state.stun_active(enemy):
        return {"total": 0.0, "physical": 0.0, "magical": 0.0, "other": 0.0}
    totals = Counter()
    for move in eligible:
        if move.kind is not MoveKind.DAMAGE:
            continue
        result = _resolved_damage(enemy, actor, move, battle)
        hit = result["hit_percent"] / 100
        crit = max(0, result["critical_percent"]) / 100
        # The diagnostic damage setting is applied at the same post-resolution
        # boundary as the established B2.2F scope, including its integer floor.
        normal = _scaled_incoming(result["on_hit_damage"])
        critical = _scaled_incoming(
            max(1, result["on_hit_damage"] * resolver.CRITICAL_DAMAGE_MULTIPLIER_PERCENT // 100)
        )
        expected = hit * (normal * (1 - crit) + critical * crit)
        damage_type = move.damage_type
        if damage_type is DamageType.PHYSICAL:
            totals["physical"] += expected
        elif damage_type is DamageType.MAGICAL:
            totals["magical"] += expected
        elif damage_type is DamageType.HYBRID:
            totals["physical"] += expected / 2
            totals["magical"] += expected / 2
        else:
            totals["other"] += expected
    denominator = len(eligible)
    by_type = {
        key: value / denominator
        for key, value in totals.items()
    }
    for key in ("physical", "magical", "other"):
        by_type.setdefault(key, 0.0)
    by_type["total"] = sum(by_type.values())
    return by_type


def incoming_pressure(battle):
    profiles = [_enemy_action_profile(battle, enemy) for _, enemy in _enemy_pairs(battle)]
    return {
        key: sum(profile[key] for profile in profiles)
        for key in ("total", "physical", "magical", "other")
    }


def _dot_increment(battle, move, target, infusion_kind):
    actor = battle.player_state
    combat = battle.combat_state
    status_kind = "burn" if infusion_kind == InfusionKind.FIRE.value else "poison"
    if status_kind == "burn":
        from app.combat.status_state import _apply_status_potency

        base = burn_damage_per_tick(actor)
        duration = BURN_DURATION_TICKS
        active = combat.burn_status(target)
    else:
        from app.combat.status_state import _apply_status_potency

        base = poison_damage_per_tick(actor)
        duration = POISON_DURATION_TICKS
        active = combat.poison_status(target)
    context = resolver._capture_passive_context(actor, target, move, combat)
    bonus = resolver._status_potency_bonus_bps(actor, target, move, combat, context)
    new_tick = _apply_status_potency(base, bonus)
    current_value = 0
    if active is not None:
        current_value = min(
            target.health.current,
            active.damage_per_tick * active.remaining_ticks,
        )
        new_tick = max(new_tick, active.damage_per_tick)
    new_value = min(target.health.current, new_tick * duration)
    return max(0.0, new_value - current_value), {
        "kind": status_kind,
        "new_damage_per_tick": new_tick,
        "duration_ticks": duration,
        "existing_remaining_damage": current_value,
        "new_total_damage": new_value,
    }


def _status_value(battle, move, target, hit_percent):
    actor = battle.player_state
    state = battle.combat_state
    mechanic = move.mechanic
    if mechanic == FROST_ATTACK_MECHANIC:
        if state.frozen_active(target):
            return 0.0, "frost_target_already_frozen"
        charges = state.frost_charge_count(actor, target)
        threat = _enemy_action_profile(battle, target)["total"]
        frostbite = min(
            max(0, target.health.current - 1),
            FROST_RULES.frostbite_damage_per_tick * FROST_RULES.frostbite_duration_ticks,
        )
        completion = hit_percent / 100 * (threat + frostbite * 0.75)
        if charges >= 2:
            return completion, "complete_frost_control"
        if charges == 1:
            return completion * 0.48, "advance_frost_control"
        return completion * 0.22, "start_frost_control"
    if mechanic == "infused_barb":
        prepared = actor.character_run_state.prepared_infusion()
        if prepared is None:
            return 0.0, "infusion_not_prepared"
        infusion_kind = prepared.value if hasattr(prepared, "value") else str(prepared)
        increment, status = _dot_increment(battle, move, target, infusion_kind)
        return hit_percent / 100 * increment * 0.75, f"apply_{status['kind']}_for_incremental_damage"
    return 0.0, "direct_damage"


def _unused_arcane_break_value(battle, move, candidate_target):
    actor = battle.player_state
    state = battle.combat_state
    if not move.is_spell or not state.arcane_overcharge_active(actor):
        return 0.0
    broken_target = next(
        (
            enemy
            for enemy in battle.enemies
            if enemy is not candidate_target and state.gravemantle_break_active(enemy)
        ),
        None,
    )
    if broken_target is None:
        return 0.0
    instability = state.arcane_instability_active(actor)
    without_break = ArcaneDischarge(
        GRAVEMANTLE_RULES.overcharge_bonus_percent,
        None,
        0,
        instability,
    )
    with_break = ArcaneDischarge(
        GRAVEMANTLE_RULES.overcharge_bonus_percent,
        broken_target,
        GRAVEMANTLE_RULES.break_mitigation_reduction_percent,
        instability,
    )
    baseline = _resolved_damage(actor, broken_target, move, battle, discharge=without_break)
    preserved = _resolved_damage(actor, broken_target, move, battle, discharge=with_break)
    return max(0.0, preserved["expected_damage"] - baseline["expected_damage"])


def _next_arcane_value(battle, target, rupture_hit_percent, rupture_damage):
    actor = battle.player_state
    rupture_move = next(
        move for move in actor.combat_moves if move.mechanic == "gravemantle_rupture"
    )
    mana_after_rupture = max(
        0,
        actor.mana_resource.current - _resource_cost(
            actor,
            target,
            rupture_move,
            battle.combat_state,
        ),
    )
    spells = [
        move
        for move in actor.combat_moves
        if move.is_spell
        and move.kind is MoveKind.DAMAGE
        and move.mechanic != "gravemantle_rupture"
        and (
            move.resource_type is not ResourceType.MANA
            or mana_after_rupture
            >= _resource_cost(actor, target, move, battle.combat_state)
        )
    ]
    if not spells:
        return 0.0
    base = max(_resolved_damage(actor, target, move, battle)["expected_damage"] for move in spells)
    no_break = ArcaneDischarge(
        GRAVEMANTLE_RULES.overcharge_bonus_percent,
        None,
        0,
        battle.combat_state.arcane_instability_active(actor),
    )
    broken = ArcaneDischarge(
        GRAVEMANTLE_RULES.overcharge_bonus_percent,
        target,
        GRAVEMANTLE_RULES.break_mitigation_reduction_percent,
        battle.combat_state.arcane_instability_active(actor),
    )
    p = rupture_hit_percent / 100
    remaining_after_hit = max(0, target.health.current - rupture_damage)
    hit_value = max(
        _resolved_damage(actor, target, move, battle, discharge=broken)["expected_damage"]
        for move in spells
    )
    miss_value = max(
        _resolved_damage(actor, target, move, battle, discharge=no_break)["expected_damage"]
        for move in spells
    )
    hit_value = min(remaining_after_hit, hit_value)
    miss_value = min(target.health.current, miss_value)
    return max(0.0, (p * hit_value + (1 - p) * miss_value - base) * 0.6)


def _storm_sequence_score(battle, move, target, current_damage, hit_percent):
    mechanic = move.mechanic
    if mechanic not in {HYDRO_WHIP_MECHANIC, TEMPEST_SURGE_MECHANIC}:
        return None
    actor = battle.player_state
    state = battle.combat_state
    conductive = state.conductive_active(actor, target)
    turbulence = state.turbulence_active(actor, target)
    if mechanic == HYDRO_WHIP_MECHANIC and conductive:
        return None
    if mechanic == TEMPEST_SURGE_MECHANIC and turbulence:
        return None
    other_mechanic = TEMPEST_SURGE_MECHANIC if mechanic == HYDRO_WHIP_MECHANIC else HYDRO_WHIP_MECHANIC
    payoff = next(
        (candidate for candidate in actor.combat_moves if candidate.mechanic == LIGHTNING_PALM_MECHANIC),
        None,
    )
    other_setup = next(
        (candidate for candidate in actor.combat_moves if candidate.mechanic == other_mechanic),
        None,
    )
    if payoff is None:
        return None
    current_mana = actor.mana_resource.current
    setup_mana_cost = (
        _resource_cost(actor, target, move, state)
        if move.resource_type is ResourceType.MANA
        else 0
    )
    if current_mana < setup_mana_cost:
        return None
    mana_after_setup = current_mana - setup_mana_cost
    payoff_mana_cost = (
        _resource_cost(actor, target, payoff, state)
        if payoff.resource_type is ResourceType.MANA
        else 0
    )
    if mana_after_setup < payoff_mana_cost:
        return None
    current_hit = hit_percent / 100
    pay_cost = _resource_penalty(
        actor,
        target,
        payoff,
        state,
        mana_current=mana_after_setup,
    )
    current_cost = _resource_penalty(
        actor,
        target,
        move,
        state,
        mana_current=current_mana,
    )
    pressure = incoming_pressure(battle)["total"]
    if conductive or turbulence:
        # One matching setup effect already exists, so this completes the pair.
        full_payoff = _resolved_damage(
            actor,
            target,
            payoff,
            battle,
            storm_bonus=STORM_RULES.lightning_storm_damage_bonus_percent,
        )["expected_damage"]
        return (
            current_damage
            - current_cost
            + current_hit * (full_payoff - pay_cost)
        ) / 2 - pressure * 0.2

    bonus_for_current = (
        STORM_RULES.conductive_damage_bonus_percent
        if mechanic == HYDRO_WHIP_MECHANIC
        else STORM_RULES.turbulence_damage_bonus_percent
    )
    partial = _resolved_damage(
        actor,
        target,
        payoff,
        battle,
        storm_bonus=bonus_for_current,
    )["expected_damage"]
    partial_score = (current_damage - current_cost + current_hit * (partial - pay_cost)) / 2
    partial_score -= pressure * 0.2

    if other_setup is None:
        return partial_score
    other_mana_cost = (
        _resource_cost(actor, target, other_setup, state)
        if other_setup.resource_type is ResourceType.MANA
        else 0
    )
    mana_after_other_setup = mana_after_setup - other_mana_cost
    if mana_after_setup < other_mana_cost or mana_after_other_setup < payoff_mana_cost:
        return partial_score
    other_damage = _resolved_damage(actor, target, other_setup, battle)["expected_damage"]
    other_hit = _resolved_damage(actor, target, other_setup, battle)["hit_percent"] / 100
    other_cost = _resource_penalty(
        actor,
        target,
        other_setup,
        state,
        mana_current=mana_after_setup,
    )
    full_pay_cost = _resource_penalty(
        actor,
        target,
        payoff,
        state,
        mana_current=mana_after_other_setup,
    )
    full_payoff = _resolved_damage(
        actor,
        target,
        payoff,
        battle,
        storm_bonus=STORM_RULES.lightning_storm_damage_bonus_percent,
    )["expected_damage"]
    full_score = (
        current_damage
        - current_cost
        + current_hit * (other_damage - other_cost + other_hit * (full_payoff - full_pay_cost))
    ) / 3
    full_score -= pressure * 0.35
    return max(partial_score, full_score)


def _brace_value(battle, move):
    actor = battle.player_state
    state = battle.combat_state
    threat = incoming_pressure(battle)
    protection = 0.0
    if not state.brace_incoming_protection_active(actor):
        protection = threat["physical"] * 0.40
    survival_value = 0.0
    hp = actor.health.current
    if protection and hp <= threat["total"] and hp > threat["total"] - protection:
        survival_value = 14.0
    follow_up = 0.0
    if not state.brace_follow_up_damage_bonus_percent(actor, "heavy_attack"):
        heavy = next(
            (candidate for candidate in actor.combat_moves if candidate.mechanic == "heavy_attack"),
            None,
        )
        if heavy is not None:
            base = _resolved_damage(actor, _enemy_pairs(battle)[0][1], heavy, battle, follow_up=0)["expected_damage"]
            paid = _resolved_damage(
                actor,
                _enemy_pairs(battle)[0][1],
                heavy,
                battle,
                follow_up=30,
            )["expected_damage"]
            follow_up = max(0.0, paid - base) * 0.65
    cost = _resource_penalty(actor, actor, move, state)
    # Brace also occupies one action; pressure and a useful heavy payoff must
    # justify that opportunity cost rather than availability alone.
    score = protection + survival_value + follow_up - cost - threat["total"] * 0.12
    return max(0.0, score), {
        "physical_pressure": round(threat["physical"], 4),
        "magical_pressure": round(threat["magical"], 4),
        "protection_value": round(protection, 4),
        "expected_survival_value": round(survival_value, 4),
        "heavy_payoff_value": round(follow_up, 4),
        "mana_cost_penalty": round(cost, 4),
    }


def evaluate_move_target(battle, move, target):
    actor = battle.player_state
    if move.kind is MoveKind.UTILITY and move.mechanic == "brace":
        score, components = _brace_value(battle, move)
        return {
            "move": move.name,
            "target_id": None,
            "score": round(score, 6),
            "reason": "Brace reduces expected physical pressure and enables heavy payoff",
            "score_components": components,
            "expected_damage": 0.0,
            "hit_percent": 100,
        }
    result = _resolved_damage(actor, target, move, battle)
    threat = _enemy_action_profile(battle, target)["total"]
    expected_damage = result["expected_damage"]
    kill_value = (
        threat * result["hit_percent"] / 100
        if result["on_hit_damage"] >= target.health.current
        else 0.0
    )
    status_value, status_reason = _status_value(
        battle,
        move,
        target,
        result["hit_percent"],
    )
    cost = _resource_penalty(actor, target, move, battle.combat_state)
    unused_arcane_break_value = _unused_arcane_break_value(
        battle,
        move,
        target,
    )
    setup_value = 0.0
    sequence_value = None
    reason = "best_expected_resolved_outcome"
    if move.mechanic == "gravemantle_rupture":
        setup_value = _next_arcane_value(
            battle,
            target,
            result["hit_percent"],
            result["on_hit_damage"],
        )
        backlash_cost = (
            GRAVEMANTLE_RULES.backlash_chance_percent
            / 100
            * (GRAVEMANTLE_RULES.backlash_damage_min + GRAVEMANTLE_RULES.backlash_damage_max)
            / 2
        )
        setup_value -= backlash_cost
        reason = "evaluate_arcane_overcharge_and_break_payoff"
    if actor.drifter_id == "joruun":
        sequence = _storm_sequence_score(
            battle,
            move,
            target,
            expected_damage,
            result["hit_percent"],
        )
        direct_score = expected_damage + kill_value + status_value - cost
        if (
            sequence is not None
            and kill_value == 0
            and result["on_hit_damage"] < target.health.current
            and sequence > direct_score
        ):
            setup_value = sequence - expected_damage
            sequence_value = sequence
            reason = "storm_setup_same_target"
        elif move.mechanic == LIGHTNING_PALM_MECHANIC and (
            battle.combat_state.conductive_active(actor, target)
            or battle.combat_state.turbulence_active(actor, target)
        ):
            reason = "storm_payoff_on_setup_target"
            if battle.combat_state.conductive_active(actor, target):
                setup_value += (
                    result["hit_percent"] / 100
                    * STORM_RULES.stun_chance_percent / 100
                    * threat
                )
    if status_reason == "complete_frost_control":
        reason = status_reason
    elif move.mechanic == "infused_barb" and status_value:
        reason = status_reason
    elif unused_arcane_break_value:
        reason = "preserve_arcane_break_target"
    score = (
        sequence_value
        if sequence_value is not None
        else expected_damage + kill_value + status_value + setup_value - cost - unused_arcane_break_value
    )
    if kill_value:
        reason = "reliable_immediate_elimination"
    discharge = _arcane_discharge(battle, actor, target) if move.is_spell else None
    return {
        "move": move.name,
        "target_id": _target_id(battle.enemies.index(target)),
        "score": round(score, 6),
        "reason": reason,
        "score_components": {
            "expected_damage": round(expected_damage, 4),
            "enemy_action_denial": round(kill_value, 4),
            "status_value": round(status_value, 4),
            "setup_value": round(setup_value, 4),
            "resource_cost_penalty": round(cost, 4),
            "unused_arcane_break_value": round(unused_arcane_break_value, 4),
            "expected_enemy_pressure": round(threat, 4),
            "sequence_value": None if sequence_value is None else round(sequence_value, 4),
        },
        "expected_damage": round(expected_damage, 4),
        "hit_percent": result["hit_percent"],
        "estimated_damage": result["on_hit_damage"],
        "arcane_overcharge": bool(discharge),
        "gravemantle_break": bool(discharge and discharge.broken_target is target),
        "statuses": {
            "frost_charges": battle.combat_state.frost_charge_count(actor, target),
            "frozen": battle.combat_state.frozen_active(target),
            "burn": battle.combat_state.burn_active(target),
            "poison": battle.combat_state.poison_active(target),
            "conductive": battle.combat_state.conductive_active(actor, target),
            "turbulence": battle.combat_state.turbulence_active(actor, target),
        },
    }


def rank_move_options(battle, move_options):
    enabled = {option.selection_key for option in move_options if option.enabled}
    moves = {move.name: move for move in battle.player_state.combat_moves}
    candidates = []
    for name in sorted(enabled):
        move = moves.get(name)
        if move is None:
            continue
        if move.kind is MoveKind.UTILITY and move.mechanic == "brace":
            candidates.append(evaluate_move_target(battle, move, battle.player_state))
            continue
        if move.kind is not MoveKind.DAMAGE or move.target is not TargetType.ENEMY:
            continue
        for _target, enemy in _enemy_pairs(battle):
            candidates.append(evaluate_move_target(battle, move, enemy))
    return sorted(
        candidates,
        key=lambda row: (-row["score"], row["move"], row["target_id"] or ""),
    )


def choose_move(battle, move_options):
    ranked = rank_move_options(battle, move_options)
    if not ranked:
        raise RuntimeError("tactical policy received no enabled legal move")
    return ranked[0], ranked[:5]


def choose_target(battle, view, planned_move):
    options = [option for option in view.target_options if option.enabled]
    if planned_move is not None:
        target_id = planned_move.get("target_id")
        if target_id and any(option.target_id == target_id for option in options):
            return target_id, "preserve_scored_move_target_pair"
    if not options:
        raise RuntimeError("tactical policy received no enabled target")
    return min(options, key=lambda option: option.target_id).target_id, "stable_legal_target_fallback"


def choose_infusion(battle):
    actor = battle.player_state
    run_state = actor.character_run_state
    if not run_state.supports_payload(PreparedPayloadId.INFUSED_BARB):
        return None, {}
    if run_state.prepared_infusion() is not None:
        return None, {}
    recipes = {
        "fire": {"ember_shard": 1, "deep_coal": 1},
        "poison": {"night_berry": 1, "deep_coal": 1},
    }
    enabled = {
        kind: recipe
        for kind, recipe in recipes.items()
        if run_state.has_items(recipe)
    }
    if not enabled:
        return None, {}
    infused_move = next(
        (move for move in actor.combat_moves if move.mechanic == "infused_barb"),
        None,
    )
    if infused_move is None:
        return None, {}
    scores = {}
    for kind, recipe in enabled.items():
        best = None
        for target_id, enemy in _enemy_pairs(battle):
            damage = _resolved_damage(actor, enemy, infused_move, battle)
            increment, status = _dot_increment(
                battle,
                infused_move,
                enemy,
                InfusionKind(kind),
            )
            expected_status = damage["hit_percent"] / 100 * increment * 0.75
            # Preparation consumes one action; only prepare when the follow-up
            # wins against two direct-action alternatives after both resource
            # and intervening-pressure costs are accounted for.
            mana_penalty = _resource_penalty(actor, enemy, infused_move, battle.combat_state)
            follow_up = damage["expected_damage"] + expected_status - mana_penalty
            direct = max(
                (
                    evaluate_move_target(battle, move, enemy)["score"]
                    for move in actor.combat_moves
                    if move.kind is MoveKind.DAMAGE
                    and move.resource_type is not ResourceType.SUPER
                    and move.mechanic != "infused_barb"
                    and (move.resource_type is not ResourceType.MANA or actor.mana_resource.can_afford(move.resource_cost))
                ),
                default=0,
            )
            pressure = incoming_pressure(battle)["total"]
            value = follow_up - direct * 1.25 - pressure * 0.3
            row = {
                "expected_status_damage": round(expected_status, 4),
                "expected_direct_damage": round(damage["expected_damage"], 4),
                "mana_cost_penalty": round(mana_penalty, 4),
                "two_action_net_advantage": round(value, 4),
                "target_id": target_id,
                "target_archetype": enemy.archetype_id,
                "status_projection": status,
                "ingredients": recipe,
            }
            if best is None or (row["two_action_net_advantage"], target_id) > (
                best["two_action_net_advantage"], best["target_id"]
            ):
                best = row
        scores[kind] = best
    chosen = max(
        scores,
        key=lambda kind: (scores[kind]["two_action_net_advantage"], kind),
    )
    if scores[chosen]["two_action_net_advantage"] <= 0:
        return None, scores
    return chosen, scores


def _action_options(view):
    return {
        option.intent: option
        for option in view.action_options
        if option.enabled
    }


def _best_available_moves(battle, *, super_only):
    moves = []
    for move in battle.player_state.combat_moves:
        is_super = move.resource_type is ResourceType.SUPER
        if is_super != super_only:
            continue
        if move.resource_type is ResourceType.MANA and not battle.player_state.mana_resource.can_afford(
            _resource_cost(battle.player_state, battle.player_state, move, battle.combat_state)
        ):
            continue
        if move.resource_type is ResourceType.SUPER and not battle.player_state.super_resource.can_afford(move.resource_cost):
            continue
        if move.kind is MoveKind.DAMAGE or (move.kind is MoveKind.UTILITY and move.mechanic == "brace"):
            moves.append(SimpleMoveOption(move.name))
    return tuple(moves)


class SimpleMoveOption:
    def __init__(self, selection_key):
        self.selection_key = selection_key
        self.enabled = True


def _expected_heal(actor):
    return min(
        actor.health.maximum - actor.health.current,
        13 + actor.effective_stat("constitution"),
    )


def _potion_restore(battle, item_id):
    party_state = getattr(battle, "_party_state", None)
    if party_state is None:
        return 0
    if party_state.carried_items.get(item_id, 0) <= 0:
        return 0
    supply = get_supply_item(item_id)
    if supply is None:
        return 0
    actor = battle.player_state
    if item_id == "healing_potion":
        return min(
            actor.health.maximum - actor.health.current,
            actor.health.maximum * supply.healing_percent // 100,
        )
    return min(
        actor.mana_resource.maximum - actor.mana_resource.current,
        actor.mana_resource.maximum * supply.mana_restore_percent // 100,
    )


def _best_offense(battle, *, super_only=False):
    return rank_move_options(
        battle,
        _best_available_moves(battle, super_only=super_only),
    )


def choose_action(battle, view):
    actor = battle.player_state
    options = _action_options(view)
    pressure = incoming_pressure(battle)
    best_regular = _best_offense(battle)
    attack_score = max(
        (row["score"] for row in best_regular if row["target_id"] is not None),
        default=0.0,
    )
    hp = actor.health.current
    max_hp = max(1, actor.health.maximum)
    missing_hp = max_hp - hp
    heal_value = _expected_heal(actor)
    potion_value = _potion_restore(battle, "healing_potion")
    emergency = hp <= pressure["total"] or hp <= max_hp * 0.25

    if emergency:
        if ActionIntent.HEAL in options and heal_value > 0:
            if hp + heal_value > pressure["total"] or ActionIntent.HEALING_POTION not in options:
                return ActionIntent.HEAL, {
                    "action": "heal",
                    "reason": "survival_before_preparation",
                    "expected_healing": heal_value,
                    "expected_enemy_pressure": round(pressure["total"], 4),
                }
        if ActionIntent.HEALING_POTION in options and potion_value > 0:
            if ActionIntent.HEAL not in options or potion_value > heal_value or hp + potion_value <= pressure["total"]:
                return ActionIntent.HEALING_POTION, {
                    "action": "healing_potion",
                    "reason": "restore_enough_to_survive_expected_enemy_phase",
                    "expected_healing": potion_value,
                    "expected_enemy_pressure": round(pressure["total"], 4),
                }
        if ActionIntent.HEAL in options and heal_value > 0:
            return ActionIntent.HEAL, {
                "action": "heal",
                "reason": "survival_before_preparation",
                "expected_healing": heal_value,
                "expected_enemy_pressure": round(pressure["total"], 4),
            }

    if (
        ActionIntent.DEFEND in options
        and hp <= pressure["total"]
        and actor.can_defend
    ):
        prevented = sum(
            pressure[key]
            * actor.defend_reduction_percent(
                DamageType.PHYSICAL if key == "physical" else DamageType.MAGICAL
            )
            / 100
            for key in ("physical", "magical")
        )
        if prevented > 0 and (hp > pressure["total"] - prevented or prevented >= attack_score * 0.65):
            return ActionIntent.DEFEND, {
                "action": "defend",
                "reason": "defend_prevents_expected_lethal_pressure",
                "expected_damage_prevented": round(prevented, 4),
                "expected_enemy_pressure": round(pressure["total"], 4),
            }

    if actor.drifter_id == "zhaivra" and ActionIntent.ITEMS in options:
        infusion, scores = choose_infusion(battle)
        if infusion is not None:
            return ActionIntent.ITEMS, {
                "action": "prepare_infusion",
                "reason": "authored_infusion_outperforms_two_direct_actions",
                "infusion": infusion,
                "infusion_scores": scores,
                "expected_enemy_pressure": round(pressure["total"], 4),
            }

    mana_ratio = actor.mana_resource.current / max(1, actor.mana_resource.maximum)
    if (
        ActionIntent.MANA_POTION in options
        and mana_ratio <= 0.20
        and _potion_restore(battle, "mana_potion") > 0
        and not emergency
        and any(
            move.resource_type is ResourceType.MANA
            and actor.mana_resource.can_afford(
                _resource_cost(actor, actor, move, battle.combat_state)
            )
            for move in actor.combat_moves
        )
    ):
        return ActionIntent.MANA_POTION, {
            "action": "mana_potion",
            "reason": "low_mana_and_useful_affordable_spell_available",
            "mana_restored": _potion_restore(battle, "mana_potion"),
        }

    super_rows = _best_offense(battle, super_only=True)
    best_super = max((row["score"] for row in super_rows if row["target_id"]), default=0.0)
    if (
        ActionIntent.SUPER in options
        and getattr(view.super_meter, "activation_offered", False)
        and best_super > attack_score
    ):
        return ActionIntent.SUPER, {
            "action": "super",
            "reason": "offered_super_has_highest_expected_tactical_value",
            "best_super_score": round(best_super, 4),
            "best_regular_score": round(attack_score, 4),
        }

    if ActionIntent.HEAL in options and hp <= max_hp * 0.38 and heal_value >= attack_score * 0.75:
        return ActionIntent.HEAL, {
            "action": "heal",
            "reason": "recovery_value_matches_current_enemy_pressure",
            "expected_healing": heal_value,
            "expected_enemy_pressure": round(pressure["total"], 4),
        }
    if ActionIntent.ATTACK in options:
        return ActionIntent.ATTACK, {
            "action": "attack",
            "reason": "best_legal_move_target_value",
            "best_moves": best_regular[:5],
            "expected_enemy_pressure": round(pressure["total"], 4),
        }
    if ActionIntent.HEAL in options and missing_hp:
        return ActionIntent.HEAL, {"action": "heal", "reason": "only_recovery_action_available"}
    if ActionIntent.DEFEND in options:
        return ActionIntent.DEFEND, {"action": "defend", "reason": "only_defensive_action_available"}
    raise RuntimeError("tactical policy received no enabled action")


def _inventory_item_order(kind):
    if kind == "poison":
        return "deep_coal", "night_berry"
    return "ember_shard", "deep_coal"


@contextmanager
def tactical_policy_scope(damage_percent=100):
    """Inject only the new diagnostic policies and restore every global on exit."""
    if damage_percent not in (65, 75, 100):
        raise ValueError("B2.3D policy scope accepts only 65%, 75%, or behavior-test 100% damage")
    global _SURFACE_DAMAGE_PERCENT
    original_percent = _SURFACE_DAMAGE_PERCENT
    original_input = viability._choose_input
    original_strategies = {key: viability.STRATEGIES[key] for key in DRIFTER_IDS}
    original_plans = {key: encounter_pressure.CHARACTER_PLANS[key] for key in DRIFTER_IDS}
    _SURFACE_DAMAGE_PERCENT = damage_percent
    for drifter_id in DRIFTER_IDS:
        viability.STRATEGIES[drifter_id] = original_strategies[drifter_id] + (STRATEGY_IDS[drifter_id],)
        encounter_pressure.CHARACTER_PLANS[drifter_id] = (
            STRATEGY_IDS[drifter_id],
            "tactical_resolved_value",
            "state_aware",
        )
    pending_moves = {}
    prepared_infusions = {}

    def choose_input(view, battle, drifter_id, strategy_id, target_policy, action_policy, move_counts):
        if strategy_id not in STRATEGY_IDS.values():
            return original_input(
                view, battle, drifter_id, strategy_id, target_policy, action_policy, move_counts
            )
        battle_key = id(battle)
        phase = view.interaction_phase
        if phase is InteractionPhase.ACTIONS:
            intent, decision = choose_action(battle, view)
            if decision.get("infusion"):
                prepared_infusions[battle_key] = decision["infusion"]
            if intent is not ActionIntent.ATTACK:
                pending_moves.pop(battle_key, None)
            return ChooseAction(intent), decision
        if phase in {InteractionPhase.REGULAR_MOVES, InteractionPhase.SUPER_MOVES}:
            candidate, alternatives = choose_move(battle, view.move_options)
            pending_moves[battle_key] = candidate
            return ChooseMove(candidate["move"]), {
                "move": candidate["move"],
                "reason": candidate["reason"],
                "target_id": candidate["target_id"],
                "mana_before": battle.player_state.mana_resource.current,
                "candidate": candidate,
                "alternatives": alternatives,
            }
        if phase is InteractionPhase.TARGETS:
            target, reason = choose_target(battle, view, pending_moves.pop(battle_key, None))
            return ChooseTarget(target), {"target": target, "reason": reason}
        if phase is InteractionPhase.HEALING_TARGETS:
            target = min(
                view.healing_target_options,
                key=lambda option: (
                    option.hp_current * 100 // max(1, option.hp_maximum),
                    option.target_id,
                ),
            )
            return ChooseHealingTarget(target.target_id, item_id=view.healing_item_id), {
                "healing_target": target.target_id,
                "action": view.healing_item_id,
                "reason": "restore_the_most_depleted_eligible_target",
            }
        if phase is InteractionPhase.INVENTORY:
            kind = prepared_infusions.get(battle_key)
            if kind is None:
                raise RuntimeError("inventory preparation lacks an approved infusion choice")
            desired = _inventory_item_order(kind)[0]
            item = next(
                (option for option in view.inventory_items if option.item_id == desired and option.enabled),
                None,
            )
            if item is None:
                raise RuntimeError("chosen infusion ingredient is not available in the actual inventory view")
            return ChooseInventoryItem(item.item_id), {
                "inventory_item": item.item_id,
                "infusion_selected": kind,
                "reason": "select_scored_authored_infusion_recipe",
            }
        if phase is InteractionPhase.INVENTORY_ITEM:
            option = next(
                (row for row in view.inventory_commands if row.command is InventoryCommand.USE and row.enabled),
                None,
            )
            if option is None:
                raise RuntimeError("authored infusion cannot be used in the current inventory state")
            return ChooseInventoryCommand(InventoryCommand.USE), {
                "inventory_command": "use",
                "reason": "use_scored_authored_infusion_recipe",
            }
        if phase is InteractionPhase.INVENTORY_COMBINATION:
            kind = prepared_infusions.get(battle_key)
            if kind is None:
                raise RuntimeError("inventory combination lacks its scored infusion")
            desired = _inventory_item_order(kind)[1]
            item = next(
                (option for option in view.inventory_companions if option.item_id == desired and option.enabled),
                None,
            )
            if item is None:
                raise RuntimeError("scored infusion's companion ingredient is unavailable")
            return ChooseInventoryCompanion(item.item_id), {
                "inventory_companion": item.item_id,
                "infusion_selected": kind,
            }
        if phase is InteractionPhase.INVENTORY_CONFIRMATION:
            kind = prepared_infusions.pop(battle_key, None)
            return ConfirmInventoryUse(True), {
                "inventory_confirmed": True,
                "infusion_selected": kind,
                "reason": "confirm_scored_recipe_once",
            }
        raise RuntimeError(f"unsupported B2.3D tactical policy phase: {phase.value}")

    viability._choose_input = choose_input
    try:
        yield
    finally:
        viability._choose_input = original_input
        for key in DRIFTER_IDS:
            viability.STRATEGIES[key] = original_strategies[key]
            encounter_pressure.CHARACTER_PLANS[key] = original_plans[key]
        _SURFACE_DAMAGE_PERCENT = original_percent


def _scenario_metrics(trace, captured_battles):
    battles = trace["battles"]
    if len(battles) != len(captured_battles):
        raise RuntimeError("capture count differs from authoritative battle trace")
    bridge = {
        "battle_trace": trace,
        "battle_metrics": [
            {"casts": [], "winner": battle["winner"]} for battle in battles
        ],
    }
    azh_study.enrich_scenario(bridge, captured_battles)
    rows = []
    for row, battle in zip(bridge["battle_metrics"], battles):
        metrics = sensitivity._combat_metrics(battle)
        commands = [
            command
            for turn in battle.get("turns", ())
            for command in turn.get("commands", ())
        ]
        events = [
            event
            for turn in battle.get("turns", ())
            for event in turn.get("events", ())
        ]
        enemy_names = set(battle["battle_start"].get("enemy_labels", ()))
        enemy_names.update(
            enemy.get("name") for enemy in battle["battle_start"].get("enemies", ())
        )
        move_counts = Counter(command.get("move") for command in commands if command.get("move"))
        action_counts = Counter(command.get("action") for command in commands if command.get("action"))
        action_count_by_command = sum(action_counts.values())
        status_outcomes = Counter(
            outcome.get("type")
            for event in events
            for outcome in event.get("outcomes", ())
        )
        player_events = [
            event
            for event in events
            if event.get("actor") not in enemy_names
        ]
        player_damage_events = [
            event
            for event in player_events
            if event.get("type") == "damage" and event.get("target") in enemy_names
        ]
        damage_by_move = Counter(
            event.get("action") or "unknown" for event in player_damage_events
        )
        damage_amount_by_move = Counter()
        mana_spent_by_move = Counter()
        for event in player_events:
            if event.get("type") == "damage" and event.get("target") in enemy_names:
                damage_amount_by_move[event.get("action") or "unknown"] += event.get("amount", 0)
            if event.get("mana_spent"):
                mana_spent_by_move[event.get("action") or "unknown"] += event["mana_spent"]
        first_enemy = row["elimination"]["enemies"]
        super_turns = [
            turn
            for turn in battle.get("turns", ())
            if any(command.get("action") == "super" for command in turn.get("commands", ()))
        ]
        status_tick_damage = {
            outcome_type: sum(
                outcome.get("amount", 0)
                for event in events
                for outcome in event.get("outcomes", ())
                if outcome.get("type") == outcome_type
            )
            for outcome_type in ("burn_tick", "poison_tick", "frostbite_tick")
        }
        rows.append({
            "node_id": battle["node_id"],
            "encounter_id": battle["encounter_id"],
            "attempt": battle["attempt"],
            "winner": battle["winner"],
            "combat_metrics": metrics,
            "damage_dealt": row["elimination"]["total_net_hp_removed_from_enemy_snapshots"],
            "player_attack_damage": sum(event.get("amount", 0) for event in player_damage_events),
            "player_actions": action_count_by_command,
            "first_enemy_defeat_attack_actions": metrics["actions_to_first_enemy_defeat"],
            "healing_amount": metrics["healing_amount"],
            "outcome_hp": row["hp_at_outcome"],
            "outcome_mana": row["mana_at_outcome"],
            "enemy_eliminations": first_enemy,
            "mana_spent": row["mana_spent_from_commands"],
            "mana_depletion_events": row["mana_depletion_events"],
            "insufficient_mana_events": row["insufficient_mana_events"],
            "healing_actions": metrics["healing_actions"],
            "healing_commands": action_counts["heal"] + action_counts["healing_potion"],
            "healing_potion_actions": action_counts["healing_potion"],
            "mana_potion_actions": action_counts["mana_potion"],
            "super_actions": action_counts["super"],
            "super_damage": sum(
                event.get("amount", 0)
                for turn in super_turns
                for event in turn.get("events", ())
                if event.get("type") == "damage" and event.get("target") in enemy_names
            ),
            "enemy_action_opportunities_prevented_by_frost": row[
                "enemy_action_opportunities_prevented_by_frost"
            ],
            "defend_actions": action_counts["defend"],
            "preparation_actions": sum(command.get("action") == "prepare_infusion" for command in commands),
            "move_counts": dict(sorted(move_counts.items())),
            "damage_events_by_move": dict(sorted(damage_by_move.items())),
            "damage_by_move": dict(sorted(damage_amount_by_move.items())),
            "mana_spent_by_move": dict(sorted(mana_spent_by_move.items())),
            "status_outcomes": dict(sorted(status_outcomes.items())),
            "infusion_selections": dict(sorted(Counter(
                command.get("infusion")
                for command in commands
                if command.get("action") == "prepare_infusion" and command.get("infusion")
            ).items())),
            "burn_tick_damage": status_tick_damage["burn_tick"],
            "poison_tick_damage": status_tick_damage["poison_tick"],
            "frostbite_tick_damage": status_tick_damage["frostbite_tick"],
            "commands": commands,
            "decisions_and_alternatives": [
                command
                for command in commands
                if command.get("candidate") or command.get("best_moves") or command.get("infusion_scores")
            ],
        })
    return rows


def run_case(drifter_id, damage_percent, seed, *, storage_root):
    if drifter_id not in DRIFTER_IDS or damage_percent not in DAMAGE_PERCENTAGES or seed not in SEEDS:
        raise ValueError("B2.3D case must belong to the fixed 24-journey matrix")
    scenario_id = f"b2-3d-{drifter_id}-d{damage_percent}-s{seed}"
    strategy_id = STRATEGY_IDS[drifter_id]
    with tactical_policy_scope(damage_percent):
        with azh_study.capture_battle_outcomes() as captured:
            with calibration.resolved_surface_damage_scope(damage_percent) as damage_evidence:
                trace = viability.run_surface_viability_scenario(
                    drifter_id,
                    strategy_id,
                    seed=seed,
                    growth_profile="balanced",
                    advancement_policy="skills_first",
                    target_policy="tactical_resolved_value",
                    action_policy="state_aware",
                    surface_momentum_enabled=False,
                    mana_cost_profile="current",
                    surface_relic="none",
                    surface_enemy_hp_percent=100,
                    max_failures_per_encounter=FAILURE_CAP,
                    storage_root=Path(storage_root) / scenario_id,
                )
    battle_metrics = _scenario_metrics(trace, captured)
    return {
        "case_id": scenario_id,
        "drifter_id": drifter_id,
        "damage_percent": damage_percent,
        "seed": seed,
        "strategy_id": strategy_id,
        "growth_profile": "balanced",
        "advancement_policy": "skills_first",
        "surface_momentum_enabled": False,
        "enemy_hp_percent": 100,
        "failure_cap_per_encounter": FAILURE_CAP,
        "mana_cost_profile": "current",
        "stop_reason": trace["stop_reason"],
        "hub_arrived": trace["stop_reason"] == "hub_reached",
        "defeats": sum(battle["winner"] == "enemy" for battle in trace["battles"]),
        "stopping_encounter": (
            trace["stop_reason"].split(":", 1)[1]
            if trace["stop_reason"].startswith("retry_cap:")
            else None
        ),
        "first_recruitment": trace["first_recruitment"],
        "start": trace["start"],
        "end": trace["end"],
        "progression_events": trace["progression_events"],
        "rests": trace["rests"],
        "spell_usage": trace["spell_usage"],
        "level_events": trace["level_events"],
        "battle_metrics": battle_metrics,
        "incoming_damage_evidence": damage_evidence,
        "journey_trace": trace,
    }


def build_matrix():
    return [
        {"drifter_id": drifter_id, "damage_percent": damage_percent, "seed": seed}
        for damage_percent in DAMAGE_PERCENTAGES
        for drifter_id in DRIFTER_IDS
        for seed in SEEDS
    ]


def matched_historical_comparisons(current_scenarios, b2_3c_scenarios, b2_2g_rows):
    comparisons = []
    for current in current_scenarios:
        common = {
            "drifter_id": current["drifter_id"],
            "damage_percent": current["damage_percent"],
            "seed": current["seed"],
            "current": {
                "hub_arrived": current["hub_arrived"],
                "defeats": current["defeats"],
                "stop_reason": current["stop_reason"],
                "recruitment_affordable": current["first_recruitment"]["affordable"],
                "mana_spent": sum(battle["mana_spent"] for battle in current["battle_metrics"]),
                "healing_actions": sum(battle["healing_actions"] for battle in current["battle_metrics"]),
                "damage_received": sum(
                    battle["combat_metrics"]["damage_received"]
                    for battle in current["battle_metrics"]
                ),
            },
        }
        if current["drifter_id"] == "azhvielle":
            matches = [
                row
                for row in b2_3c_scenarios
                if row["profile_id"] == "control"
                and row["surface_damage_percent"] == current["damage_percent"]
                and row["seed"] == current["seed"]
            ]
            if len(matches) != 1:
                raise RuntimeError(f"expected one matched B2.3C Control row for {current['case_id']}")
            prior = matches[0]
            common.update({
                "reference": "B2.3C single-target Control",
                "reference_case_id": prior["case_id"],
                "prior_policy_id": prior["strategy_id"],
                "prior": {
                    "hub_arrived": prior["hub_arrived"],
                    "defeats": prior["defeats"],
                    "stop_reason": prior["stop_reason"],
                    "mana_spent": prior["mana_spent"],
                    "healing_actions": prior["healing_actions"],
                    "frost_applications": prior["primary_frost_applications"],
                    "frost_triggers": prior["primary_frost_triggers"],
                    "peak_simultaneously_frozen": prior["frozen_enemies_peak"],
                    "hp_at_hub_or_stop": prior["end_resources"]["hp"],
                    "mana_at_hub_or_stop": prior["end_resources"]["mana"],
                },
            })
        else:
            matches = [
                row
                for row in b2_2g_rows
                if row["case_group"] == "core"
                and row["drifter_id"] == current["drifter_id"]
                and row["surface_damage_percent"] == current["damage_percent"]
                and row["surface_enemy_hp_percent"] == 100
                and row["surface_momentum_enabled"] is False
                and row["mana_cost_profile"] == "current"
                and row["advancement_policy"] == "skills_first"
                and row["growth_profile"] == "balanced"
                and row["seed"] == current["seed"]
            ]
            if len(matches) != 1:
                raise RuntimeError(f"expected one matched B2.2G core row for {current['case_id']}")
            prior = matches[0]
            common.update({
                "reference": "B2.2G matched core scenario",
                "reference_case_id": prior["case_id"],
                "prior_policy_id": prior["strategy_id"],
                "prior": {
                    "hub_arrived": prior["hub_access"],
                    "defeats": prior["total_defeats"],
                    "stop_reason": prior["stop_reason"],
                    "recruitment_affordable": prior["recruitment_affordable"],
                    "healing_actions": prior["healing_actions"],
                    "healing_amount": prior["healing_amount"],
                    "damage_received": prior["enemy_damage_received"],
                    "hp_at_hub_or_stop": prior["ending_hp"],
                    "mana_at_hub_or_stop": prior["ending_mana"],
                },
            })
        common["interpretation"] = (
            "Matched seeds, Surface damage, progression policy, HP, Momentum, and content; "
            "combat policy differs, so this is a historical policy comparison, not an isolated causal estimate."
        )
        comparisons.append(common)
    return comparisons


def summarize(scenarios):
    summaries = []
    for drifter_id in DRIFTER_IDS:
        for damage_percent in DAMAGE_PERCENTAGES:
            group = [
                row
                for row in scenarios
                if row["drifter_id"] == drifter_id and row["damage_percent"] == damage_percent
            ]
            battles = [battle for row in group for battle in row["battle_metrics"]]
            commands = [
                command
                for battle in battles
                for command in battle["commands"]
            ]
            defeats = [row for row in group if not row["hub_arrived"]]
            lord = [battle for battle in battles if battle["node_id"] == "surface_goblin_lord"]
            status_outcomes = Counter()
            damage_by_move = Counter()
            damage_events_by_move = Counter()
            mana_spent_by_move = Counter()
            infusion_selections = Counter()
            tactical_reasons = Counter()
            move_target_counts = Counter()
            for battle in battles:
                status_outcomes.update(battle["status_outcomes"])
                damage_by_move.update(battle["damage_by_move"])
                damage_events_by_move.update(battle["damage_events_by_move"])
                mana_spent_by_move.update(battle["mana_spent_by_move"])
                infusion_selections.update(battle["infusion_selections"])
                tactical_reasons.update(
                    command.get("reason")
                    for command in battle["commands"]
                    if command.get("reason")
                )
                move_target_counts.update(
                    f"{command['move']} -> {command['target_id']}"
                    for command in battle["commands"]
                    if command.get("move") and command.get("target_id")
                )
            damage_dealt = sum(battle["damage_dealt"] for battle in battles)
            player_attack_damage = sum(battle["player_attack_damage"] for battle in battles)
            damage_received = sum(battle["combat_metrics"]["damage_received"] for battle in battles)
            player_actions = sum(battle["player_actions"] for battle in battles)
            player_attack_actions = sum(
                battle["combat_metrics"]["player_attack_actions"] for battle in battles
            )
            summaries.append({
                "drifter_id": drifter_id,
                "damage_percent": damage_percent,
                "journeys": len(group),
                "hub_arrivals": sum(row["hub_arrived"] for row in group),
                "affordable_recruitment": sum(row["first_recruitment"]["affordable"] for row in group),
                "total_defeats": sum(row["defeats"] for row in group),
                "stop_reasons": dict(sorted(Counter(row["stop_reason"] for row in group).items())),
                "lord_attempts": len(lord),
                "lord_victories": sum(battle["winner"] == "player" for battle in lord),
                "encounters_completed": sum(battle["winner"] == "player" for battle in battles),
                "enemy_action_phases": sum(battle["combat_metrics"]["enemy_action_phases"] for battle in battles),
                "enemy_actions": sum(battle["combat_metrics"]["enemy_actions"] for battle in battles),
                "player_actions": player_actions,
                "player_attack_actions": player_attack_actions,
                "enemy_hp_removed": damage_dealt,
                "player_damage_dealt": player_attack_damage,
                "damage_per_player_action": damage_dealt / player_actions if player_actions else 0,
                "damage_per_player_attack_action": (
                    player_attack_damage / player_attack_actions if player_attack_actions else 0
                ),
                "damage_received": damage_received,
                "damage_received_per_enemy_action_phase": (
                    damage_received / sum(
                        battle["combat_metrics"]["enemy_action_phases"] for battle in battles
                    )
                    if any(battle["combat_metrics"]["enemy_action_phases"] for battle in battles)
                    else 0
                ),
                "healing_amount": sum(battle["healing_amount"] for battle in battles),
                "mana_spent": sum(battle["mana_spent"] for battle in battles),
                "mana_depletion_events": sum(battle["mana_depletion_events"] for battle in battles),
                "insufficient_mana_events": sum(battle["insufficient_mana_events"] for battle in battles),
                "healing_actions": sum(battle["healing_actions"] for battle in battles),
                "healing_potion_actions": sum(battle["healing_potion_actions"] for battle in battles),
                "mana_potion_actions": sum(battle["mana_potion_actions"] for battle in battles),
                "super_actions": sum(battle["super_actions"] for battle in battles),
                "super_damage": sum(battle["super_damage"] for battle in battles),
                "defend_actions": sum(battle["defend_actions"] for battle in battles),
                "preparation_actions": sum(battle["preparation_actions"] for battle in battles),
                "infusion_selections": dict(sorted(infusion_selections.items())),
                "burn_tick_damage": sum(battle["burn_tick_damage"] for battle in battles),
                "poison_tick_damage": sum(battle["poison_tick_damage"] for battle in battles),
                "frostbite_tick_damage": sum(battle["frostbite_tick_damage"] for battle in battles),
                "enemy_action_opportunities_prevented_by_frost": sum(
                    battle["enemy_action_opportunities_prevented_by_frost"]
                    for battle in battles
                ),
                "remaining_hp_at_outcome": [battle["outcome_hp"] for battle in battles],
                "remaining_mana_at_outcome": [battle["outcome_mana"] for battle in battles],
                "first_enemy_defeat_attack_actions": [
                    battle["first_enemy_defeat_attack_actions"]
                    for battle in battles
                    if battle["first_enemy_defeat_attack_actions"] is not None
                ],
                "move_counts": dict(sorted(Counter(command.get("move") for command in commands if command.get("move")).items())),
                "selected_action_counts": dict(sorted(Counter(command.get("action") for command in commands if command.get("action")).items())),
                "status_outcomes": dict(sorted(status_outcomes.items())),
                "damage_events_by_move": dict(sorted(damage_events_by_move.items())),
                "damage_by_move": dict(sorted(damage_by_move.items())),
                "mana_spent_by_move": dict(sorted(mana_spent_by_move.items())),
                "move_target_counts": dict(sorted(move_target_counts.items())),
                "tactical_reasons": dict(sorted(tactical_reasons.items())),
                "lord_hp_mana_outcomes": [
                    {"winner": battle["winner"], "hp": battle["outcome_hp"], "mana": battle["outcome_mana"]}
                    for battle in lord
                ],
                "per_seed": [
                    {
                        "seed": row["seed"],
                        "hub_arrived": row["hub_arrived"],
                        "defeats": row["defeats"],
                        "stop_reason": row["stop_reason"],
                        "recruitment_affordable": row["first_recruitment"]["affordable"],
                        "encounters_completed": sum(battle["winner"] == "player" for battle in row["battle_metrics"]),
                    }
                    for row in group
                ],
            })
    return summaries


def build_evidence(*, storage_root):
    scenarios = [
        run_case(case["drifter_id"], case["damage_percent"], case["seed"], storage_root=storage_root)
        for case in build_matrix()
    ]
    if len(scenarios) != 24:
        raise RuntimeError("B2.3D must produce exactly 24 journeys")
    historical_dir = REPO_DIR / "docs/current/milestones"
    b2_3c_path = historical_dir / "b2-3c-mournglass-policy-reassessment.json.gz"
    b2_2g_path = historical_dir / "b2-2g-surface-difficulty-refinement.json.gz"
    b2_3c = json.loads(gzip.decompress(b2_3c_path.read_bytes()))
    b2_2g = json.loads(gzip.decompress(b2_2g_path.read_bytes()))
    if b2_3c.get("format") != "dd-b2-3c-mournglass-policy-reassessment-v1":
        raise RuntimeError("unexpected B2.3C historical reference format")
    if b2_2g.get("format") != "dd-b2-2g-surface-difficulty-refinement-v1":
        raise RuntimeError("unexpected B2.2G historical reference format")
    source_paths = {
        Path(__file__),
        Path(viability.__file__),
        Path(azh_study.__file__),
        Path(encounter_pressure.__file__),
        Path(calibration.__file__),
        Path(sensitivity.__file__),
        ROOT_DIR / "tests/test_b2_3d_tactical_policy_reassessment.py",
        ROOT_DIR / "src/app/commands/battle.py",
        ROOT_DIR / "src/app/presentation/battle_models.py",
        ROOT_DIR / "src/app/player/character_run_state.py",
        ROOT_DIR / "src/app/player/run_items.py",
    }
    source_paths.update((ROOT_DIR / "src/app/combat").rglob("*.py"))
    source_paths.update((ROOT_DIR / "src/app/content").rglob("*.py"))
    return {
        "format": "dd-b2-3d-combat-policy-reassessment-v1",
        "baseline_sha": BASELINE_SHA,
        "scope": "Diagnostic-only tactical-policy correction and fixed 24-journey Surface reassessment.",
        "runtime": sys.version,
        "policy_audit": POLICY_AUDIT,
        "policies": {
            "shared_decision_rules": SCORING_ASSUMPTIONS,
            "character_strategy_ids": STRATEGY_IDS,
            "seed_order": list(SEEDS),
            "damage_order": list(DAMAGE_PERCENTAGES),
        },
        "journey_design": {
            "drifters": list(DRIFTER_IDS),
            "retained_enemy_damage_percent": list(DAMAGE_PERCENTAGES),
            "seeds": list(SEEDS),
            "journey_count": len(scenarios),
            "surface_momentum": "disabled for both factions",
            "enemy_hp": "authored 100%",
            "encounters_and_rewards": "authored",
            "advancement": {"policy": "skills_first", "growth_profile": "balanced"},
            "failure_cap_per_encounter": FAILURE_CAP,
            "azhvielle_mana_costs": {"Gloamweight Sepulcher": 4, "Mournglass Bloom": 3, "Gravemantle Rupture": 6},
            "experimental_aoe": "disabled",
            "relics": "none",
        },
        "summary": summarize(scenarios),
        "scenarios": scenarios,
        "matched_historical_comparisons": matched_historical_comparisons(
            scenarios,
            b2_3c["phase_one_scenarios"],
            b2_2g["summary"],
        ),
        "historical_references": {
            "b2_3c_policy": "Only exact matched-seed, same-damage, single-target Control rows are compared for Azhvielle; B2.3B AoE results are not treated as equivalent.",
            "b2_2g_other_drifters": "Only exact matched-seed, same-damage B2.2G core rows are compared for Branoc, Zhaivra, and Joruun.",
            "archive_sha256": {
                "b2_3c": hashlib.sha256(b2_3c_path.read_bytes()).hexdigest().upper(),
                "b2_2g": hashlib.sha256(b2_2g_path.read_bytes()).hexdigest().upper(),
            },
            "azh_cost_context": "B2.2G predates the approved B2.3A Azhvielle Mana correction; do not compare its Mana economy with B2.3D.",
            "unmatched_sample_sizes": "Do not compare three-seed B2.3D results directly to twelve-seed aggregates as though equivalent.",
            "causality": "Prior combat strategies differ; matched comparisons describe observed policy outcomes and are not isolated causal estimates.",
        },
        "source_sha256": {
            str(path.relative_to(REPO_DIR)): hashlib.sha256(path.read_bytes()).hexdigest().upper()
            for path in sorted(source_paths, key=str)
        },
        "command": list(sys.argv),
    }


def write_archive(evidence, output):
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode("utf-8")
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", compresslevel=9, mtime=0) as stream:
        stream.write(payload)
    encoded = buffer.getvalue()
    path.write_bytes(encoded)
    return {
        "path": str(path),
        "bytes": len(encoded),
        "sha256": hashlib.sha256(encoded).hexdigest().upper(),
        "journeys": len(evidence["scenarios"]),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        default=str(REPO_DIR / "docs/current/milestones/b2-3d-combat-policy-reassessment.json.gz"),
    )
    parser.add_argument("--storage-root", default=None)
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory(prefix="dd-b2-3d-") as temporary:
        storage_root = Path(args.storage_root or temporary)
        evidence = build_evidence(storage_root=storage_root)
    print(json.dumps(write_archive(evidence, args.output), indent=2))


if __name__ == "__main__":
    main()
