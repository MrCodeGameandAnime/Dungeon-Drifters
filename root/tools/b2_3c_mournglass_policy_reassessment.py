"""Repeat the B2.3B Surface matrix with a resource-aware Frost policy.

This is a diagnostic-only harness adapter. It changes no gameplay modules or
authored values and keeps the historical ``freeze_budgeted`` policy intact.
"""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
import gzip
import hashlib
import io
import json
import statistics
import sys
import tempfile
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
ROOT_DIR = TOOL_DIR.parent
SOURCE_ROOT = ROOT_DIR / "src"
for path in (TOOL_DIR, SOURCE_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from app.commands.battle import ChooseMove, ChooseTarget
from app.combat import resolver as combat_resolver
from app.presentation.battle_models import InteractionPhase
import b2_2e_surface_encounter_pressure as encounter_pressure
import b2_3b_mournglass_aoe_feasibility as prior_study
import b2_starting_viability_audit as viability


RESOURCE_AWARE_STRATEGY = "freeze_resource_aware"
TARGET_POLICY = "boss_adds_first"
ACTION_POLICY = "control_first"
MOURNGLASS = "Mournglass Bloom"
SCEPTER_SWEEP = "Scepter Sweep"
BASELINE_SHA = "8a170b987f4b3e1425017dd5e8fad59b420e7ccb"
REFERENCE_B2_3B_SHA = "25db2b8216e4b0c8fff02f4372dd518edb9731be"
REFERENCE_B2_3B_ARCHIVE_SHA256 = "98E3D04F8E28DE149A846CD2088C771E14B38B8A5CBF6BBAE0F13237B10CD9F6"
REFERENCE_B2_3B_ARCHIVE = (
    ROOT_DIR.parent
    / "docs"
    / "current"
    / "milestones"
    / "b2-3b-mournglass-aoe-feasibility.json.gz"
)

DECISION_RULES = (
    "Action phase: retain control_first ordering and thresholds: Healing Potion "
    "at or below 45% HP, Mana Potion at or below 25% Mana, use an offered Super, "
    "Heal at or below 52% HP, Defend at or below 38% HP, otherwise Attack. "
    "Move phase: if exactly one enemy remains and its HP is no greater than "
    "Scepter Sweep's canonical noncritical scaled damage after base defense, "
    "use Scepter to finish without Mana. Otherwise use Scepter while every "
    "living enemy is Frozen. If Mournglass is enabled and an unfrozen target "
    "has at least two Frost charges, cast Mournglass to complete that sequence; "
    "if not, cast it to advance Frost on an unfrozen target. There is no cast "
    "count or Mana reserve. If Mournglass is unavailable, choose the best "
    "enabled Mana attack by the existing authored power/accuracy per-Mana "
    "heuristic; if none is enabled, choose the best enabled non-Mana move. "
    "Target an unfrozen enemy with the most existing Frost charges first, "
    "breaking ties by existing threat rank and HP; with no charged target, use "
    "boss-adds-first, lowest HP, then threat rank. Decisions use current HP/Mana, "
    "enemy HP, Frost/Frozen state, and authored move data only; no future RNG, "
    "enemy intent, or AoE-profile identity is consulted."
)


def _living_enemy_pairs(battle):
    return [
        (f"enemy_{index}", enemy)
        for index, enemy in enumerate(battle.enemies, start=1)
        if enemy.is_alive()
    ]


def _estimated_scepter_damage(actor, enemy, move):
    scaled = combat_resolver._scaled_damage_power(actor, move)
    mitigation = combat_resolver._mitigation(enemy, move.damage_type)
    return max(1, scaled - mitigation)


def choose_resource_aware_move(battle, move_options):
    """Return the selected authored move and a traceable tactical reason."""
    player = battle.player_state
    moves = {move.name: move for move in player.combat_moves}
    enabled = {
        option.selection_key
        for option in move_options
        if option.enabled
    }
    living = _living_enemy_pairs(battle)
    if not living:
        raise RuntimeError("resource-aware policy received no living enemy")

    sweep = moves.get(SCEPTER_SWEEP)
    if len(living) == 1 and sweep is not None and SCEPTER_SWEEP in enabled:
        _, enemy = living[0]
        if enemy.health.current <= _estimated_scepter_damage(player, enemy, sweep):
            return SCEPTER_SWEEP, "finish_last_enemy_without_spending_mana"

    unfrozen = [
        pair
        for pair in living
        if not battle.combat_state.frozen_active(pair[1])
    ]
    if MOURNGLASS in enabled:
        pending = [
            enemy
            for _, enemy in unfrozen
            if battle.combat_state.frost_charge_count(player, enemy) >= 2
        ]
        if pending:
            return MOURNGLASS, "complete_frost_sequence"
        if unfrozen:
            return MOURNGLASS, "advance_frost_sequence"

    if not unfrozen and SCEPTER_SWEEP in enabled:
        return SCEPTER_SWEEP, "conserve_mana_while_all_enemies_frozen"

    mana_moves = [
        option
        for option in move_options
        if option.enabled
        and moves.get(option.selection_key) is not None
        and moves[option.selection_key].resource_type.value == "mana"
    ]
    if mana_moves:
        return (
            viability._highest_value_move(mana_moves, moves),
            "use_best_affordable_mana_attack",
        )

    fallback = [option for option in move_options if option.enabled]
    if not fallback:
        raise RuntimeError("resource-aware policy received no enabled move")
    return (
        viability._highest_value_move(fallback, moves, favor_damage=True),
        "mana_attacks_unaffordable",
    )


def choose_resource_aware_target(battle, target_options, *, target_policy):
    options = [option for option in target_options if option.enabled]
    if not options:
        raise RuntimeError("resource-aware policy received no enabled target")
    candidates = []
    for option in options:
        index = int(option.target_id.rsplit("_", 1)[1]) - 1
        enemy = battle.enemies[index]
        if enemy.is_alive():
            candidates.append((option, enemy))
    if not candidates:
        raise RuntimeError("resource-aware policy received no living target")

    player = battle.player_state
    unfrozen = [
        pair
        for pair in candidates
        if not battle.combat_state.frozen_active(pair[1])
    ]
    if unfrozen:
        candidates = unfrozen
    charged = [
        pair
        for pair in candidates
        if battle.combat_state.frost_charge_count(player, pair[1]) > 0
    ]
    if charged:
        chosen = min(
            charged,
            key=lambda pair: (
                -battle.combat_state.frost_charge_count(player, pair[1]),
                viability._threat_rank(pair[1]),
                pair[1].health.current,
                pair[0].target_id,
            ),
        )
        return chosen[0].target_id, "complete_highest_charge_frost_sequence"

    lord_present = any(enemy.archetype_id == "goblin_lord" for _, enemy in candidates)
    if lord_present and target_policy == "boss_adds_first":
        adds = [pair for pair in candidates if pair[1].archetype_id != "goblin_lord"]
        if adds:
            candidates = adds
    chosen = min(
        candidates,
        key=lambda pair: (
            pair[1].health.current,
            viability._threat_rank(pair[1]),
            pair[0].target_id,
        ),
    )
    return chosen[0].target_id, "lowest_hp_eligible_enemy"


@contextmanager
def capture_battle_outcomes():
    """Capture exact combat-end resources before retry restoration can run."""
    original_battle = viability.Battle
    battles = []

    def build_battle(player, enemies, **kwargs):
        battle = original_battle(player, enemies, **kwargs)
        finish = battle._finish

        def finish_and_capture(winner):
            view = finish(winner)
            battle._b2_3c_outcome = {
                "winner": winner,
                "player": {
                    "hp": battle.player_state.health.current,
                    "mana": battle.player_state.mana_resource.current,
                    "super": battle.player_state.super_resource.current,
                },
                "enemies": [
                    {
                        "target_id": f"enemy_{index}",
                        "hp": enemy.health.current,
                        "statuses": {
                            "frozen": battle.combat_state.frozen_active(enemy),
                            "frost_charges": battle.combat_state.frost_charge_count(
                                battle.player_state,
                                enemy,
                            ),
                        },
                    }
                    for index, enemy in enumerate(battle.enemies, start=1)
                ],
            }
            return view

        battle._finish = finish_and_capture
        battles.append(battle)
        return battle

    viability.Battle = build_battle
    try:
        yield battles
    finally:
        viability.Battle = original_battle


@contextmanager
def resource_aware_policy_scope():
    """Inject the new policy for one run and restore all harness globals."""
    original_input = viability._choose_input
    original_strategies = viability.STRATEGIES["azhvielle"]
    original_plan = encounter_pressure.CHARACTER_PLANS["azhvielle"]

    def choose_input(view, battle, drifter_id, strategy_id, target_policy, action_policy, move_counts):
        if strategy_id != RESOURCE_AWARE_STRATEGY:
            return original_input(
                view,
                battle,
                drifter_id,
                strategy_id,
                target_policy,
                action_policy,
                move_counts,
            )

        if view.interaction_phase in {
            InteractionPhase.REGULAR_MOVES,
            InteractionPhase.SUPER_MOVES,
            InteractionPhase.HEALING_MOVES,
        }:
            move, reason = choose_resource_aware_move(battle, view.move_options)
            return ChooseMove(move), {
                "move": move,
                "reason": reason,
                "mana_before": battle.player_state.mana_resource.current,
                "mournglass_cost": next(
                    move.resource_cost
                    for move in battle.player_state.combat_moves
                    if move.name == MOURNGLASS
                ),
                "living_enemy_count": len(_living_enemy_pairs(battle)),
                "frozen_enemy_count": sum(
                    battle.combat_state.frozen_active(enemy)
                    for _, enemy in _living_enemy_pairs(battle)
                ),
            }
        if view.interaction_phase is InteractionPhase.TARGETS:
            target, reason = choose_resource_aware_target(
                battle,
                view.target_options,
                target_policy=target_policy,
            )
            return ChooseTarget(target), {"target": target, "reason": reason}

        # Existing action, item, healing and Super handling remains authoritative.
        return original_input(
            view,
            battle,
            drifter_id,
            "freeze_budgeted",
            target_policy,
            action_policy,
            move_counts,
        )

    viability._choose_input = choose_input
    viability.STRATEGIES["azhvielle"] = original_strategies + (RESOURCE_AWARE_STRATEGY,)
    encounter_pressure.CHARACTER_PLANS["azhvielle"] = (
        RESOURCE_AWARE_STRATEGY,
        TARGET_POLICY,
        ACTION_POLICY,
    )
    try:
        yield
    finally:
        viability._choose_input = original_input
        viability.STRATEGIES["azhvielle"] = original_strategies
        encounter_pressure.CHARACTER_PLANS["azhvielle"] = original_plan


def _turn_commands(battle):
    return [
        command
        for turn in battle.get("turns", ())
        for command in turn.get("commands", ())
    ]


def _mana_flow_metrics(battle):
    start = battle.get("driver_start", {}).get("player", {}).get("mana", {})
    current = start.get("current", 0)
    maximum = start.get("maximum", current)
    enemy_names = {
        enemy.get("name")
        for enemy in battle.get("battle_start", {}).get("enemies", ())
    }
    enemy_names.update(battle.get("battle_start", {}).get("enemy_labels", ()))
    mana_moves = {
        move.get("name"): move.get("resource_cost", 0)
        for move in battle.get("battle_start", {}).get("player", {}).get("moves", ())
        if move.get("resource_type") == "mana"
    }
    events = list(battle.get("driver_start", {}).get("opening_events", ()))
    events.extend(
        event
        for turn in battle.get("turns", ())
        for event in turn.get("events", ())
    )
    depletion_events = 0
    insufficient_events = 0
    total_spent = 0
    total_restored = 0
    for event in battle.get("driver_start", {}).get("opening_events", ()):
        if event.get("actor") not in enemy_names and event.get("type") == "mana_restoration":
            restored = event.get("amount", 0) or 0
            current = min(maximum, current + restored)
            total_restored += restored
    for turn in battle.get("turns", ()):
        for command in turn.get("commands", ()):
            spent = mana_moves.get(command.get("move"), 0)
            if spent:
                previous = current
                current = max(0, current - spent)
                total_spent += spent
                depletion_events += int(previous > 0 and current == 0)
        for event in turn.get("events", ()):
            if event.get("actor") in enemy_names:
                continue
            if event.get("type") == "mana_restoration":
                restored = event.get("amount", 0) or 0
                current = min(maximum, current + restored)
                total_restored += restored
    for event in events:
        if event.get("actor") in enemy_names:
            continue
        insufficient_events += int(
            event.get("reason") == "insufficient_mana"
            or event.get("rejection_reason") == "insufficient_mana"
        )
    return {
        "mana_spent_from_commands": total_spent,
        "mana_restored_from_events": total_restored,
        "event_flow_mana_at_outcome": current,
        "mana_depletion_events": depletion_events,
        "insufficient_mana_events": insufficient_events,
    }


def _enemy_action_suppressions(battle):
    enemy_names = {
        enemy.get("name")
        for enemy in battle.get("battle_start", {}).get("enemies", ())
    }
    enemy_names.update(battle.get("battle_start", {}).get("enemy_labels", ()))
    events = list(battle.get("driver_start", {}).get("opening_events", ()))
    events.extend(
        event
        for turn in battle.get("turns", ())
        for event in turn.get("events", ())
    )
    return sum(
        event.get("actor") in enemy_names
        and event.get("type") == "status"
        and any(
            outcome.get("type") == "frozen_triggered"
            for outcome in event.get("outcomes", ())
        )
        for event in events
    )


def _enemy_elimination_metrics(battle, outcome_snapshot):
    starts = battle.get("battle_start", {}).get("enemies", ())
    health_by_id = {
        enemy.get("target_id"): enemy.get("hp", {}).get("current", 0)
        for enemy in starts
    }
    eliminated_on = {}
    offensive_actions = 0
    total_attack_damage = 0
    turns = battle.get("turns", ())
    for turn_index, turn in enumerate(turns):
        commands = turn.get("commands", ())
        if any(command.get("action") in {"attack", "super"} for command in commands):
            offensive_actions += 1
        before = {
            enemy.get("target_id"): enemy.get("hp", 0)
            for enemy in turn.get("before", {}).get("enemies", ())
        }
        after = {
            enemy.get("target_id"): enemy.get("hp", 0)
            for enemy in turn.get("after", {}).get("enemies", ())
        }
        if turn_index == len(turns) - 1:
            after = {
                enemy.get("target_id"): enemy.get("hp", 0)
                for enemy in outcome_snapshot.get("enemies", ())
            }
        total_attack_damage += sum(
            max(0, before.get(target_id, 0) - after.get(target_id, 0))
            for target_id in health_by_id
        )
        for target_id in health_by_id:
            if (
                target_id not in eliminated_on
                and before.get(target_id, health_by_id[target_id]) > 0
                and after.get(target_id, before.get(target_id, 0)) <= 0
            ):
                eliminated_on[target_id] = offensive_actions

    exact_end = {
        enemy.get("target_id"): enemy.get("hp", 0)
        for enemy in outcome_snapshot.get("enemies", ())
    }
    enemy_rows = []
    for enemy in starts:
        target_id = enemy.get("target_id")
        start_hp = enemy.get("hp", {}).get("current", 0)
        remaining_hp = exact_end.get(target_id, start_hp)
        enemy_rows.append({
            "target_id": target_id,
            "archetype_id": enemy.get("archetype_id"),
            "starting_hp": start_hp,
            "ending_hp": remaining_hp,
            "net_hp_removed": max(0, start_hp - remaining_hp),
            "actions_to_elimination": eliminated_on.get(target_id),
        })
    eliminated_actions = [
        count for count in eliminated_on.values()
    ]
    return {
        "enemies": enemy_rows,
        "total_net_hp_removed_from_enemy_snapshots": total_attack_damage,
        "offensive_actions_to_first_elimination": min(eliminated_actions, default=None),
    }


def enrich_scenario(scenario, captured_battles):
    battles = scenario["battle_trace"]["battles"]
    if len(captured_battles) != len(battles):
        raise RuntimeError("captured diagnostic battles differ from the scenario trace")
    for index, (row, battle, captured) in enumerate(
        zip(scenario["battle_metrics"], battles, captured_battles)
    ):
        outcome_snapshot = getattr(captured, "_b2_3c_outcome", None)
        if outcome_snapshot is None:
            raise RuntimeError("battle outcome was not captured before session recovery")
        commands = _turn_commands(battle)
        action_counts = Counter(
            command.get("action")
            for command in commands
            if command.get("action") is not None
        )
        move_commands = [command for command in commands if command.get("move")]
        scepter_while_mourn_affordable = [
            command
            for command in move_commands
            if command["move"] == SCEPTER_SWEEP
            and command.get("mana_before", 0) >= command.get("mournglass_cost", 3)
        ]
        mana_flow = _mana_flow_metrics(battle)
        actual_mana = outcome_snapshot["player"]["mana"]
        if mana_flow["event_flow_mana_at_outcome"] != actual_mana:
            raise RuntimeError(
                "Mana flow does not match the captured combat outcome for "
                f"{scenario['case_id']} battle {index}: "
                f"flow={mana_flow['event_flow_mana_at_outcome']} actual={actual_mana}"
            )
        row.update({
            "mournglass_casts": sum(cast["mana_spent"] > 0 for cast in row["casts"]),
            "mournglass_casts_while_affordable": sum(
                cast["mana_spent"] > 0 for cast in row["casts"]
            ),
            "scepter_while_mournglass_affordable": len(scepter_while_mourn_affordable),
            "scepter_tactical_reasons": dict(Counter(
                command.get("reason", "unspecified")
                for command in scepter_while_mourn_affordable
            )),
            "mana_at_outcome": actual_mana,
            "hp_at_outcome": outcome_snapshot["player"]["hp"],
            "mana_flow_matches_actual_outcome": (
                mana_flow["event_flow_mana_at_outcome"] == outcome_snapshot["player"]["mana"]
            ),
            "outcome": row["winner"],
            **mana_flow,
            "offensive_actions": action_counts["attack"] + action_counts["super"],
            "healing_actions": action_counts["heal"] + action_counts["healing_potion"],
            "mana_potion_actions": action_counts["mana_potion"],
            "defend_actions": action_counts["defend"],
            "enemy_action_opportunities_prevented_by_frost": _enemy_action_suppressions(battle),
            "elimination": _enemy_elimination_metrics(battle, outcome_snapshot),
            "trace_index": index,
        })
    return scenario


def run_phase_one(*, storage_root):
    scenarios = []
    with resource_aware_policy_scope():
        for case in prior_study.build_cases():
            with capture_battle_outcomes() as captured_battles:
                scenario = prior_study.run_surface_case(
                    case["profile_id"],
                    damage_percent=case["damage_percent"],
                    seed=case["seed"],
                    storage_root=Path(storage_root) / "b2-3c-resource-aware",
                )
            scenarios.append(enrich_scenario(scenario, captured_battles))
    return scenarios


def summarize(scenarios):
    summaries = prior_study.summarize(scenarios)
    additions = []
    for row in summaries:
        group = [
            scenario
            for scenario in scenarios
            if scenario["profile_id"] == row["profile_id"]
            and scenario["surface_damage_percent"] == row["surface_damage_percent"]
        ]
        battles = [battle for scenario in group for battle in scenario["battle_metrics"]]
        lord = [battle for battle in battles if battle["node_id"] == "surface_goblin_lord"]
        encounter_cast_counts = {}
        for encounter_id in sorted({battle["encounter_id"] for battle in battles}):
            encounter_battles = [
                battle for battle in battles if battle["encounter_id"] == encounter_id
            ]
            encounter_cast_counts[encounter_id] = {
                "attempts": len(encounter_battles),
                "total_casts": sum(battle["mournglass_casts"] for battle in encounter_battles),
                "mean_casts_per_attempt": statistics.mean(
                    battle["mournglass_casts"] for battle in encounter_battles
                ),
            }
        victories = [battle for battle in battles if battle["outcome"] == "player"]
        defeats = [battle for battle in battles if battle["outcome"] == "enemy"]
        first_eliminations = [
            battle["elimination"]["offensive_actions_to_first_elimination"]
            for battle in battles
            if battle["elimination"]["offensive_actions_to_first_elimination"] is not None
        ]
        total_offense = sum(battle["offensive_actions"] for battle in battles)
        total_support = sum(
            battle["healing_actions"] + battle["defend_actions"] for battle in battles
        )
        additions.append({
            "profile_id": row["profile_id"],
            "surface_damage_percent": row["surface_damage_percent"],
            "total_mournglass_casts": sum(battle["mournglass_casts"] for battle in battles),
            "mean_mournglass_casts_per_battle": (
                statistics.mean(battle["mournglass_casts"] for battle in battles)
                if battles else 0
            ),
            "goblin_lord_mournglass_casts": sum(battle["mournglass_casts"] for battle in lord),
            "scepter_while_mournglass_affordable": sum(
                battle["scepter_while_mournglass_affordable"] for battle in battles
            ),
            "scepter_tactical_reasons": dict(Counter(
                reason
                for battle in battles
                for reason, count in battle["scepter_tactical_reasons"].items()
                for _ in range(count)
            )),
            "mana_depletion_events": sum(battle["mana_depletion_events"] for battle in battles),
            "insufficient_mana_events": sum(battle["insufficient_mana_events"] for battle in battles),
            "mean_mana_at_victory": statistics.mean(
                battle["mana_at_outcome"] for battle in victories
            ) if victories else None,
            "mean_hp_at_victory": statistics.mean(
                battle["hp_at_outcome"] for battle in victories
            ) if victories else None,
            "mean_mana_at_defeat": statistics.mean(
                battle["mana_at_outcome"] for battle in defeats
            ) if defeats else None,
            "mean_hp_at_defeat": statistics.mean(
                battle["hp_at_outcome"] for battle in defeats
            ) if defeats else None,
            "mean_unused_mana_at_defeat": statistics.mean(
                battle["mana_at_outcome"] for battle in defeats
            ) if defeats else None,
            "enemy_action_opportunities_prevented_by_frost": sum(
                battle["enemy_action_opportunities_prevented_by_frost"] for battle in battles
            ),
            "mean_offensive_actions": statistics.mean(battle["offensive_actions"] for battle in battles),
            "mean_healing_actions": statistics.mean(battle["healing_actions"] for battle in battles),
            "mean_defend_actions": statistics.mean(battle["defend_actions"] for battle in battles),
            "support_actions_per_offensive_action": total_support / max(1, total_offense),
            "mean_offensive_actions_to_first_elimination": (
                statistics.mean(first_eliminations) if first_eliminations else None
            ),
            "encounter_mournglass_cast_counts": encounter_cast_counts,
            "goblin_lord_attempts": len(lord),
            "goblin_lord_wins": sum(battle["winner"] == "player" for battle in lord),
            "goblin_lord_mournglass_casts": sum(battle["mournglass_casts"] for battle in lord),
            "goblin_lord_mean_mournglass_casts_per_attempt": (
                statistics.mean(battle["mournglass_casts"] for battle in lord)
                if lord else 0
            ),
            "goblin_lord_mean_mana_at_defeat": statistics.mean(
                battle["mana_at_outcome"] for battle in lord if battle["outcome"] == "enemy"
            ) if any(battle["outcome"] == "enemy" for battle in lord) else None,
            "goblin_lord_mean_mana_at_victory": statistics.mean(
                battle["mana_at_outcome"] for battle in lord if battle["outcome"] == "player"
            ) if any(battle["outcome"] == "player" for battle in lord) else None,
            "goblin_lord_enemy_action_opportunities_prevented_by_frost": sum(
                battle["enemy_action_opportunities_prevented_by_frost"] for battle in lord
            ),
            "secondary_frost_attempts": row["secondary_frost_attempts"],
            "secondary_frost_applications": row["secondary_frost_applications"],
            "secondary_frost_freezes": row["secondary_frost_triggers"],
            "maximum_simultaneously_frozen_enemies": row["max_simultaneous_frozen"],
        })
    return {
        "resource_aware_policy_metrics": summaries,
        "resource_aware_policy_additional_metrics": additions,
    }


def load_reference_b2_3b_summary():
    """Read the frozen B2.3B aggregates without rerunning historical scenarios."""
    archive_bytes = REFERENCE_B2_3B_ARCHIVE.read_bytes()
    digest = hashlib.sha256(archive_bytes).hexdigest().upper()
    if digest != REFERENCE_B2_3B_ARCHIVE_SHA256:
        raise ValueError("B2.3B reference archive digest does not match the approved evidence")
    with gzip.GzipFile(fileobj=io.BytesIO(archive_bytes), mode="rb") as stream:
        archive = json.loads(stream.read().decode("utf-8"))
    if archive.get("format") != "dd-b2-3b-mournglass-aoe-evidence-v1":
        raise ValueError("B2.3B reference archive has an unexpected format")
    if archive.get("baseline_sha") != BASELINE_SHA:
        raise ValueError("B2.3B reference archive uses an unexpected gameplay baseline")
    summary = archive.get("phase_one_summary")
    if not isinstance(summary, list) or len(summary) != 6:
        raise ValueError("B2.3B reference archive has an incomplete phase-one summary")
    return summary, digest


def reconcile_summary_from_traces(evidence):
    """Recompute report aggregates from saved journeys without replaying them."""
    if evidence.get("format") != "dd-b2-3c-mournglass-policy-reassessment-v1":
        raise ValueError("cannot reconcile an unexpected B2.3C evidence format")
    scenarios = evidence.get("phase_one_scenarios")
    if not isinstance(scenarios, list) or len(scenarios) != 18:
        raise ValueError("B2.3C evidence must contain the authorized 18 stored journeys")
    historical_summary, historical_digest = load_reference_b2_3b_summary()
    evidence["summary"] = {
        **summarize(scenarios),
        "b2_3b_reference_metrics": historical_summary,
        "b2_3b_reference_archive_sha256": historical_digest,
    }
    evidence["summary_reconciliation"] = {
        "method": "recomputed aggregates from stored phase_one_scenarios; no journeys rerun",
        "journeys_rerun": 0,
        "aggregation_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest().upper(),
    }
    return evidence


def build_evidence(*, storage_root):
    scenarios = run_phase_one(storage_root=storage_root)
    b2_3b_reference_summary, b2_3b_reference_digest = load_reference_b2_3b_summary()
    source_files = (
        Path(__file__),
        Path(prior_study.__file__),
        Path(viability.__file__),
        Path(encounter_pressure.__file__),
        ROOT_DIR / "src" / "app" / "combat" / "resolver.py",
        ROOT_DIR / "src" / "app" / "combat" / "battle.py",
        ROOT_DIR / "src" / "app" / "content" / "drifters" / "azhvielle" / "drifter.py",
    )
    return {
        "format": "dd-b2-3c-mournglass-policy-reassessment-v1",
        "baseline_b2_3a_sha": BASELINE_SHA,
        "reference_b2_3b_sha": REFERENCE_B2_3B_SHA,
        "scope": "Diagnostic-only resource-aware Frost policy and repeat of the authorized B2.3B 18-journey Surface matrix.",
        "runtime": sys.version,
        "phase_one_design": {
            "profiles": prior_study.PROFILES,
            "surface_damage_percentages": list(prior_study.DAMAGE_PERCENTAGES),
            "surface_momentum": "disabled for both factions",
            "advancement_policy": prior_study.ADVANCEMENT_POLICY,
            "growth_profile": prior_study.GROWTH_PROFILE,
            "strategy": [RESOURCE_AWARE_STRATEGY, TARGET_POLICY, ACTION_POLICY],
            "decision_rules": DECISION_RULES,
            "seeds": list(prior_study.SEEDS),
            "journey_count": len(scenarios),
            "failure_cap_per_encounter": prior_study.FAILURE_CAP,
            "mana_costs": {"Gloamweight Sepulcher": 4, MOURNGLASS: 3, "Gravemantle Rupture": 6},
            "secondary_frost_randomness": (
                "The existing B2.3B deterministic isolated secondary stream, paired by scenario, cast, target, and purpose."
            ),
        },
        "summary": {
            **summarize(scenarios),
            "b2_3b_reference_metrics": b2_3b_reference_summary,
            "b2_3b_reference_archive_sha256": b2_3b_reference_digest,
        },
        "phase_one_scenarios": scenarios,
        "preserved_phase_two_reference": {
            "source": "B2.3B phase-two measurements remain unchanged and are not rerun.",
            "reference_archive_sha256": hashlib.sha256(
                (ROOT_DIR.parent / "docs/current/milestones/b2-3b-mournglass-aoe-feasibility.json.gz").read_bytes()
            ).hexdigest().upper(),
        },
        "source_sha256": {
            str(path.relative_to(ROOT_DIR.parent)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in source_files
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
    path.write_bytes(buffer.getvalue())
    return {
        "path": str(path),
        "bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest().upper(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--storage-root", type=Path)
    parser.add_argument(
        "--reconcile-summary-from",
        type=Path,
        help="rebuild aggregates from an existing 18-journey archive without rerunning journeys",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT_DIR.parent / "docs/current/milestones/b2-3c-mournglass-policy-reassessment.json.gz",
    )
    args = parser.parse_args(argv)
    if args.reconcile_summary_from is not None:
        with gzip.open(args.reconcile_summary_from, "rt", encoding="utf-8") as stream:
            evidence = json.load(stream)
        evidence = reconcile_summary_from_traces(evidence)
    elif args.storage_root is not None:
        evidence = build_evidence(storage_root=args.storage_root)
    else:
        with tempfile.TemporaryDirectory(prefix="dd-b2-3c-policy-") as temporary:
            evidence = build_evidence(storage_root=Path(temporary))
    print(json.dumps(write_archive(evidence, args.output), indent=2))
    print(json.dumps(evidence["summary"], indent=2))


if __name__ == "__main__":
    main()
