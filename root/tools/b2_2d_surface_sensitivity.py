"""Reproducible B2.2D advancement and temporary-relic measurements."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import sys
import tempfile
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import b2_starting_viability_audit as viability
import b2_chronological_campaign_audit as chronological


TOOL_PATH = Path(__file__).resolve()
BASELINE_SHA = "fdfa0a9b3ddc9dcf1ef41680ce411c35e4b1ff92"
SEEDS = (20261201, 20261202, 20261203)
SURFACE_TARGETS = (
    "surface_warrior_pair",
    "surface_shaman_pair",
    "surface_elite_patrol",
    "surface_goblin_lord",
)
RELICS_BY_DRIFTER = {
    "branoc": ("vitality", "protection"),
    "azhvielle": ("vitality", "protection", "arcane_reserve"),
    "zhaivra": ("vitality", "protection"),
    "joruun": ("vitality", "protection", "arcane_reserve"),
}
COMBINED_RELIC_CASES = {"azhvielle": ("vitality_protection",)}
PROTECTION_FOLLOWUP_CASES = {
    "branoc": ("C1",),
    "azhvielle": ("C2", "C3"),
    "joruun": ("C1",),
    "zhaivra": ("C1",),
}
ALTERNATE_PROTECTION_POLICIES = {
    ("azhvielle", "C1"): {
        "advancement_policy": "constitution_only",
        "growth_profile": "specialist",
        "strategy_id": "arcane_loop",
    },
}
PROTECTION_POLICY_PLANS = {
    "branoc": ("brace_ironwake", "threat_rank", "guarded"),
    "azhvielle": ("arcane_loop", "boss_adds_first", "control_first"),
    "zhaivra": ("prepared_poison", "boss_adds_first", "boss_pressure"),
    "joruun": ("storm_full", "boss_lord_first", "control_first"),
}
PROTECTION_ADVANCEMENT_POLICIES = {
    "skills_first": "specialist",
    "constitution_only": "specialist",
    "attributes_first_specialist": "specialist",
    "attributes_first_balanced": "balanced",
}
POLICIES = chronological.ADVANCEMENT_POLICY_IDS


def _case_id(
    config_id,
    drifter_id,
    policy,
    seed,
    relic="none",
    cap=8,
    growth_profile="specialist",
    strategy_id="default",
):
    return "{}-{}-{}-{}-{}-{}-{}-losses{}".format(
        config_id,
        drifter_id,
        strategy_id,
        policy,
        growth_profile,
        relic,
        seed,
        cap,
    )


def _enemy_names(battle):
    labels = battle["battle_start"].get("enemy_labels")
    return set(labels or (enemy["name"] for enemy in battle["battle_start"]["enemies"]))


def _combat_metrics(battle):
    enemy_names = _enemy_names(battle)
    player_damage = 0
    received_damage = 0
    enemy_action_count = 0
    enemy_action_phases = 0
    player_attack_actions = 0
    healing = 0
    healing_actions = 0
    mana_spent = 0
    rejected_player_actions = 0
    insufficient_mana_actions = 0
    insufficient_super_actions = 0
    zero_mana_turns = 0
    mana_depleted_turns = 0
    statuses_applied = {}
    move_counts = {}
    longest_defend_streak = 0
    current_defend_streak = 0
    first_enemy_actions = 0
    first_enemy_cleared = False

    opening_events = battle.get("driver_start", {}).get("opening_events", ())
    opening_enemy_actions = [
        event
        for event in opening_events
        if event.get("actor") in enemy_names
        and event.get("type") in {"damage", "miss", "utility", "defend"}
    ]
    if opening_enemy_actions:
        enemy_action_phases += 1
        enemy_action_count += len(opening_enemy_actions)
    received_damage += sum(
        event.get("amount", 0)
        for event in opening_events
        if event.get("actor") in enemy_names and event.get("type") == "damage"
    )
    received_damage += sum(
        outcome.get("amount", 0)
        for event in opening_events
        if event.get("type") == "status" and event.get("actor") not in enemy_names
        for outcome in event.get("outcomes", ())
        if outcome.get("type") in {"burn_tick", "poison_tick", "frostbite_tick"}
    )
    for event in opening_events:
        for status in event.get("statuses", ()):
            statuses_applied[status] = statuses_applied.get(status, 0) + 1

    for turn in battle["turns"]:
        mana_before = turn.get("before", {}).get("player", {}).get("mana")
        mana_after = turn.get("after", {}).get("player", {}).get("mana")
        if mana_before == 0 and turn.get("commands"):
            zero_mana_turns += 1
        if mana_before is not None and mana_before > 0 and mana_after == 0:
            mana_depleted_turns += 1
        events = turn.get("events", ())
        enemy_events = [
            event
            for event in events
            if event.get("actor") in enemy_names
            and event.get("type") in {"damage", "miss", "utility", "defend"}
        ]
        if enemy_events:
            enemy_action_phases += 1
            enemy_action_count += len(enemy_events)
        received_damage += sum(
            event.get("amount", 0)
            for event in events
            if event.get("actor") in enemy_names
            and event.get("type") == "damage"
        )
        received_damage += sum(
            outcome.get("amount", 0)
            for event in events
            if event.get("type") == "status"
            and event.get("actor") not in enemy_names
            for outcome in event.get("outcomes", ())
            if outcome.get("type") in {
                "burn_tick",
                "poison_tick",
                "frostbite_tick",
            }
        )
        player_damage += sum(
            event.get("amount", 0)
            for event in events
            if event.get("target") in enemy_names
            and event.get("type") == "damage"
        )
        for event in events:
            if event.get("type") == "healing":
                healing += event.get("amount", 0)
                healing_actions += 1
            if event.get("actor") not in enemy_names:
                mana_spent += event.get("mana_spent", 0)
                if event.get("accepted") is False:
                    rejected_player_actions += 1
                insufficient_mana_actions += event.get("reason") == "insufficient_mana"
                insufficient_super_actions += event.get("reason") == "insufficient_super"
            for status in event.get("statuses", ()):
                statuses_applied[status] = statuses_applied.get(status, 0) + 1
        for command in turn.get("commands", ()):
            action = command.get("action")
            if action == "attack":
                player_attack_actions += 1
            if action == "defend":
                current_defend_streak += 1
                longest_defend_streak = max(
                    longest_defend_streak,
                    current_defend_streak,
                )
            else:
                current_defend_streak = 0
            move = command.get("move")
            if move is not None:
                move_counts[move] = move_counts.get(move, 0) + 1

        if not first_enemy_cleared:
            before_hp = turn.get("before", {}).get("enemies", [{}])[0].get("hp", 0)
            after_hp = turn.get("after", {}).get("enemies", [{}])[0].get("hp", 0)
            if before_hp > 0:
                first_enemy_actions += sum(
                    command.get("action") == "attack"
                    for command in turn.get("commands", ())
                )
            if before_hp > 0 and after_hp == 0:
                first_enemy_cleared = True

    attempts = battle["advancement_at_entry"]
    first_enemy_hp = battle["battle_start"]["enemies"][0]["hp"]["current"]
    final_enemy_hp = first_enemy_hp
    if battle["turns"]:
        final_enemy_hp = battle["turns"][-1].get("after", {}).get("enemies", [{}])[0].get("hp", first_enemy_hp)
    return {
        "node_id": battle["node_id"],
        "attempt": battle["attempt"],
        "winner": battle["winner"],
        "entry": {
            "level": attempts["level"],
            "growth_points_unspent": attempts["growth_points"],
            "attributes": dict(attempts["attributes"]),
            "purchased_stat_points": dict(attempts["purchased_stat_points"]),
            "active_skill_ids": list(attempts["active_skill_ids"]),
            "passive_skill_ids": list(attempts["passive_skill_ids"]),
        },
        "hp_entry": battle["state_before"]["health"],
        "hp_exit": battle["state_after"]["health"],
        "mana_entry": battle["state_before"]["mana"],
        "mana_exit": battle["state_after"]["mana"],
        "enemy_action_phases": enemy_action_phases,
        "enemy_actions": enemy_action_count,
        "damage_received": received_damage,
        "damage_received_per_enemy_phase": (
            received_damage / enemy_action_phases if enemy_action_phases else 0
        ),
        "damage_received_per_enemy_action": (
            received_damage / enemy_action_count if enemy_action_count else 0
        ),
        "player_attack_actions": player_attack_actions,
        "damage_per_player_attack_action": (
            player_damage / player_attack_actions if player_attack_actions else 0
        ),
        "actions_to_first_enemy_defeat": (
            first_enemy_actions if first_enemy_cleared else None
        ),
        "first_enemy_defeated": first_enemy_cleared,
        "first_enemy_hp_remaining": final_enemy_hp,
        "first_enemy_hp_fraction_remaining": (
            final_enemy_hp / first_enemy_hp if first_enemy_hp else 0
        ),
        "healing_actions": healing_actions,
        "healing_amount": healing,
        "longest_consecutive_defend_actions": longest_defend_streak,
        "mana_spent": mana_spent,
        "rejected_player_actions": rejected_player_actions,
        "insufficient_mana_actions": insufficient_mana_actions,
        "insufficient_super_actions": insufficient_super_actions,
        "zero_mana_turns": zero_mana_turns,
        "mana_depleted_turns": mana_depleted_turns,
        "move_counts": move_counts,
        "statuses_applied": statuses_applied,
        "setup_and_payoff": {
            "commands": move_counts,
            "status_applications": statuses_applied,
            "result": battle["winner"],
        },
    }


def summarize_scenario(scenario):
    battles = [_combat_metrics(battle) for battle in scenario["battles"]]
    target_clears = {
        row["node_id"]
        for row in battles
        if row["node_id"] in SURFACE_TARGETS and row["winner"] == "player"
    }
    defeated = sum(row["winner"] == "enemy" for row in battles)
    return {
        "scenario_id": scenario["scenario_id"],
        "experiment_id": scenario["experiment_id"],
        "drifter_id": scenario["drifter_id"],
        "strategy_id": scenario["strategy_id"],
        "advancement_policy": scenario["advancement_policy"],
        "growth_profile": scenario["growth_profile"],
        "surface_relic": scenario["surface_relic"],
        "seed": scenario["seed"],
        "stop_reason": scenario["stop_reason"],
        "hub_reached": scenario["stop_reason"] == "hub_reached",
        "target_encounters_cleared": sorted(target_clears),
        "target_encounter_clear_count": len(target_clears),
        "defeat_count": defeated,
        "end_hp": scenario["end_member"]["hp"],
        "end_mana": scenario["end_member"]["mana"],
        "rest_events": scenario["rests"],
        "progression_events": scenario["progression_events"],
        "spell_usage": scenario["spell_usage"],
        "spell_costs_seen": scenario["spell_costs_seen"],
        "relic_evidence": scenario["surface_relic_evidence"],
        "target_battles": [row for row in battles if row["node_id"] in SURFACE_TARGETS],
    }


def _policy_rank(summaries):
    target_clears = sum(row["target_encounter_clear_count"] for row in summaries)
    victories = sum(
        battle["winner"] == "player"
        for row in summaries
        for battle in row["target_battles"]
    )
    defeats = sum(row["defeat_count"] for row in summaries)
    remaining = sum(row["end_hp"]["current"] + row["end_mana"]["current"] for row in summaries)
    return (
        sum(row["hub_reached"] for row in summaries),
        target_clears,
        victories,
        -defeats,
        remaining,
    )


def _select_relic_policy(c0_summaries):
    selected = {}
    for drifter_id in chronological.DRIFTER_IDS:
        combinations = {
            (
                row["advancement_policy"],
                row["growth_profile"],
                row["strategy_id"],
            )
            for row in c0_summaries
            if row["drifter_id"] == drifter_id
        }
        if not combinations:
            continue
        rows_by_combination = {
            combination: [
                row
                for row in c0_summaries
                if row["drifter_id"] == drifter_id
                and (
                    row["advancement_policy"],
                    row["growth_profile"],
                    row["strategy_id"],
                ) == combination
            ]
            for combination in combinations
        }
        strategy_order = {
            plan[0]: index
            for index, plan in enumerate(
                (
                    (viability.EXPERIMENT_STRATEGY_PLANS[drifter_id],)
                    if isinstance(viability.EXPERIMENT_STRATEGY_PLANS[drifter_id][0], str)
                    else viability.EXPERIMENT_STRATEGY_PLANS[drifter_id]
                )
            )
        }
        growth_order = tuple(viability.EXPERIMENT_GROWTH_PROFILES) + ("specialist", "balanced")
        selected_key = max(
            combinations,
            key=lambda key: (
                _policy_rank(rows_by_combination[key]),
                -POLICIES.index(key[0]),
                -growth_order.index(key[1]),
                -strategy_order.get(key[2], 0),
            ),
        )
        selected[drifter_id] = {
            "advancement_policy": selected_key[0],
            "growth_profile": selected_key[1],
            "strategy_id": selected_key[2],
        }
    return selected


def _is_promising_retry_cap(summary):
    if not summary["stop_reason"].startswith("retry_cap:"):
        return False
    current_node = summary["stop_reason"].split(":", 1)[1]
    prior_target_clears = set(summary["target_encounters_cleared"])
    if current_node not in SURFACE_TARGETS or len(prior_target_clears) < 2:
        return False
    if current_node == "surface_goblin_lord" and len(prior_target_clears) >= 3:
        return True
    current_attempts = [
        battle
        for battle in summary["target_battles"]
        if battle["node_id"] == current_node
    ]
    return any(
        battle["first_enemy_defeated"]
        or battle["first_enemy_hp_fraction_remaining"] <= 0.15
        for battle in current_attempts
    )


def _retry_extension_options(summary, source, storage_root):
    return {
        "drifter_id": summary["drifter_id"],
        "strategy_id": summary["strategy_id"],
        "seed": source["seed"],
        "growth_profile": summary["growth_profile"],
        "advancement_policy": summary["advancement_policy"],
        "target_policy": source["target_policy"],
        "action_policy": source["action_policy"],
        "experiment_id": source["experiment_id"],
        "surface_momentum_enabled": source["surface_momentum_enabled"],
        "mana_cost_profile": source["mana_cost_profile"],
        "surface_relic": source["surface_relic"],
        "max_failures_per_encounter": 50,
        "storage_root": Path(storage_root) / (summary["case_id"] + "-losses50"),
    }


def run_combined_relic_followup(
    source_archive_path,
    *,
    seeds=SEEDS,
    max_failures_per_encounter=8,
    extend_promising=True,
    storage_root,
):
    source_archive_path = Path(source_archive_path)
    source_bytes = source_archive_path.read_bytes()
    source_archive_sha256 = hashlib.sha256(source_bytes).hexdigest()
    with gzip.open(io.BytesIO(source_bytes), "rt", encoding="utf-8") as stream:
        source_data = json.load(stream)
    if source_data.get("baseline_sha") != BASELINE_SHA:
        raise ValueError("source archive does not match the qualified B1 baseline")
    seeds = tuple(seeds)
    if not seeds:
        raise ValueError("at least one paired seed is required")

    drifter_id = "azhvielle"
    source_summaries = source_data.get("advancement_and_combat_summaries", ())
    if not source_summaries:
        raise ValueError("source archive lacks advancement-policy measurements")
    traces = []
    summaries = []
    selected_policies_by_config = {
        config_id: _select_relic_policy(
            [row for row in source_summaries if row["experiment_id"] == config_id]
        )
        for config_id in viability.EXPERIMENT_CONFIGS
    }
    selected_policy_by_config = {
        config_id: policies.get(drifter_id)
        for config_id, policies in selected_policies_by_config.items()
    }
    for config_id, config in viability.EXPERIMENT_CONFIGS.items():
        selected = selected_policy_by_config[config_id]
        if selected is None:
            raise ValueError(f"source archive lacks Azhvielle {config_id} measurements")
        strategy_id = selected["strategy_id"]
        policy = selected["advancement_policy"]
        growth_profile = selected["growth_profile"]
        strategy_plan = next(
            plan
            for plan in viability.EXPERIMENT_STRATEGY_PLANS[drifter_id]
            if plan[0] == strategy_id
        )
        _, target_policy, action_policy = strategy_plan
        for relic_id in COMBINED_RELIC_CASES[drifter_id]:
            for seed in seeds:
                case_id = _case_id(
                    config_id,
                    drifter_id,
                    policy,
                    seed,
                    relic=relic_id,
                    growth_profile=growth_profile,
                    strategy_id=strategy_id,
                )
                trace = viability.run_surface_viability_scenario(
                    drifter_id,
                    strategy_id,
                    seed=seed,
                    growth_profile=growth_profile,
                    advancement_policy=policy,
                    target_policy=target_policy,
                    action_policy=action_policy,
                    experiment_id=config_id,
                    surface_momentum_enabled=config["surface_momentum_enabled"],
                    mana_cost_profile=config["mana_cost_profile"],
                    surface_relic=relic_id,
                    max_failures_per_encounter=max_failures_per_encounter,
                    storage_root=Path(storage_root) / case_id,
                )
                trace["measurement_case_id"] = case_id
                summary = summarize_scenario(trace)
                summary["case_id"] = case_id
                summary["failure_cap"] = max_failures_per_encounter
                traces.append(trace)
                summaries.append(summary)

    protection_traces = []
    protection_summaries = []
    for protection_drifter, config_ids in PROTECTION_FOLLOWUP_CASES.items():
        for config_id in config_ids:
            config = viability.EXPERIMENT_CONFIGS[config_id]
            selected = selected_policies_by_config[config_id].get(protection_drifter)
            if selected is None:
                raise ValueError(
                    f"source archive lacks {protection_drifter} {config_id} measurements"
                )
            strategy_id = selected["strategy_id"]
            policy = selected["advancement_policy"]
            growth_profile = selected["growth_profile"]
            strategy_plans = viability.EXPERIMENT_STRATEGY_PLANS[protection_drifter]
            if isinstance(strategy_plans[0], str):
                strategy_plans = (strategy_plans,)
            strategy_plan = next(
                plan
                for plan in strategy_plans
                if plan[0] == strategy_id
            )
            _, target_policy, action_policy = strategy_plan
            for seed in seeds:
                case_id = _case_id(
                    config_id,
                    protection_drifter,
                    policy,
                    seed,
                    relic="protection",
                    growth_profile=growth_profile,
                    strategy_id=strategy_id,
                )
                trace = viability.run_surface_viability_scenario(
                    protection_drifter,
                    strategy_id,
                    seed=seed,
                    growth_profile=growth_profile,
                    advancement_policy=policy,
                    target_policy=target_policy,
                    action_policy=action_policy,
                    experiment_id=config_id,
                    surface_momentum_enabled=config["surface_momentum_enabled"],
                    mana_cost_profile=config["mana_cost_profile"],
                    surface_relic="protection",
                    max_failures_per_encounter=max_failures_per_encounter,
                    storage_root=Path(storage_root) / case_id,
                )
                trace["measurement_case_id"] = case_id
                summary = summarize_scenario(trace)
                summary["case_id"] = case_id
                summary["failure_cap"] = max_failures_per_encounter
                protection_traces.append(trace)
                protection_summaries.append(summary)

    for (protection_drifter, config_id), selected in ALTERNATE_PROTECTION_POLICIES.items():
        config = viability.EXPERIMENT_CONFIGS[config_id]
        strategy_plans = viability.EXPERIMENT_STRATEGY_PLANS[protection_drifter]
        if isinstance(strategy_plans[0], str):
            strategy_plans = (strategy_plans,)
        strategy_id = selected["strategy_id"]
        strategy_plan = next(plan for plan in strategy_plans if plan[0] == strategy_id)
        _, target_policy, action_policy = strategy_plan
        for seed in seeds:
            case_id = _case_id(
                config_id,
                protection_drifter,
                selected["advancement_policy"],
                seed,
                relic="protection",
                growth_profile=selected["growth_profile"],
                strategy_id=strategy_id,
            )
            trace = viability.run_surface_viability_scenario(
                protection_drifter,
                strategy_id,
                seed=seed,
                growth_profile=selected["growth_profile"],
                advancement_policy=selected["advancement_policy"],
                target_policy=target_policy,
                action_policy=action_policy,
                experiment_id=config_id,
                surface_momentum_enabled=config["surface_momentum_enabled"],
                mana_cost_profile=config["mana_cost_profile"],
                surface_relic="protection",
                max_failures_per_encounter=max_failures_per_encounter,
                storage_root=Path(storage_root) / case_id,
            )
            trace["measurement_case_id"] = case_id
            summary = summarize_scenario(trace)
            summary["case_id"] = case_id
            summary["failure_cap"] = max_failures_per_encounter
            protection_traces.append(trace)
            protection_summaries.append(summary)

    branoc_brace_traces = []
    branoc_brace_summaries = []
    brace_config_id = "C1"
    brace_config = viability.EXPERIMENT_CONFIGS[brace_config_id]
    for relic_id in ("none", "protection"):
        for seed in seeds:
            case_id = _case_id(
                brace_config_id,
                "branoc",
                "constitution_only",
                seed,
                relic=relic_id,
                growth_profile="specialist",
                strategy_id="brace_ironwake",
            )
            trace = viability.run_surface_viability_scenario(
                "branoc",
                "brace_ironwake",
                seed=seed,
                growth_profile="specialist",
                advancement_policy="constitution_only",
                target_policy="threat_rank",
                action_policy="guarded",
                experiment_id=brace_config_id,
                surface_momentum_enabled=brace_config["surface_momentum_enabled"],
                mana_cost_profile=brace_config["mana_cost_profile"],
                surface_relic=relic_id,
                max_failures_per_encounter=max_failures_per_encounter,
                storage_root=Path(storage_root) / case_id,
            )
            trace["measurement_case_id"] = case_id
            summary = summarize_scenario(trace)
            summary.update({
                "case_id": case_id,
                "failure_cap": max_failures_per_encounter,
            })
            branoc_brace_traces.append(trace)
            branoc_brace_summaries.append(summary)

    policy_matrix_traces = []
    policy_matrix_summaries = []
    for policy_drifter, (strategy_id, target_policy, action_policy) in PROTECTION_POLICY_PLANS.items():
        for advancement_policy, growth_profile in PROTECTION_ADVANCEMENT_POLICIES.items():
            for seed in seeds:
                case_id = _case_id(
                    "C1",
                    policy_drifter,
                    advancement_policy,
                    seed,
                    relic="protection",
                    growth_profile=growth_profile,
                    strategy_id=strategy_id,
                )
                trace = viability.run_surface_viability_scenario(
                    policy_drifter,
                    strategy_id,
                    seed=seed,
                    growth_profile=growth_profile,
                    advancement_policy=advancement_policy,
                    target_policy=target_policy,
                    action_policy=action_policy,
                    experiment_id="C1",
                    surface_momentum_enabled=False,
                    mana_cost_profile="current",
                    surface_relic="protection",
                    max_failures_per_encounter=max_failures_per_encounter,
                    storage_root=Path(storage_root) / case_id,
                )
                trace["measurement_case_id"] = case_id
                summary = summarize_scenario(trace)
                summary.update({
                    "case_id": case_id,
                    "failure_cap": max_failures_per_encounter,
                })
                policy_matrix_traces.append(trace)
                policy_matrix_summaries.append(summary)

    azh_c0_traces = []
    azh_c0_summaries = []
    for seed in seeds:
        case_id = _case_id(
            "C0",
            "azhvielle",
            "constitution_only",
            seed,
            relic="protection",
            growth_profile="specialist",
            strategy_id="arcane_loop",
        )
        trace = viability.run_surface_viability_scenario(
            "azhvielle",
            "arcane_loop",
            seed=seed,
            growth_profile="specialist",
            advancement_policy="constitution_only",
            target_policy="boss_adds_first",
            action_policy="control_first",
            experiment_id="C0",
            surface_momentum_enabled=True,
            mana_cost_profile="current",
            surface_relic="protection",
            max_failures_per_encounter=max_failures_per_encounter,
            storage_root=Path(storage_root) / case_id,
        )
        trace["measurement_case_id"] = case_id
        summary = summarize_scenario(trace)
        summary.update({
            "case_id": case_id,
            "failure_cap": max_failures_per_encounter,
        })
        azh_c0_traces.append(trace)
        azh_c0_summaries.append(summary)

    azh_cost_traces = []
    azh_cost_summaries = []
    for config_id in ("C2", "C3"):
        config = viability.EXPERIMENT_CONFIGS[config_id]
        for seed in seeds:
            case_id = _case_id(
                config_id,
                "azhvielle",
                "skills_first",
                seed,
                relic="protection",
                growth_profile="specialist",
                strategy_id="arcane_loop",
            )
            trace = viability.run_surface_viability_scenario(
                "azhvielle",
                "arcane_loop",
                seed=seed,
                growth_profile="specialist",
                advancement_policy="skills_first",
                target_policy="boss_adds_first",
                action_policy="control_first",
                experiment_id=config_id,
                surface_momentum_enabled=config["surface_momentum_enabled"],
                mana_cost_profile=config["mana_cost_profile"],
                surface_relic="protection",
                max_failures_per_encounter=max_failures_per_encounter,
                storage_root=Path(storage_root) / case_id,
            )
            trace["measurement_case_id"] = case_id
            summary = summarize_scenario(trace)
            summary.update({
                "case_id": case_id,
                "failure_cap": max_failures_per_encounter,
            })
            azh_cost_traces.append(trace)
            azh_cost_summaries.append(summary)

    extended_traces = []
    extended_summaries = []
    if extend_promising and max_failures_per_encounter < 50:
        paired_cases = list(zip(summaries, traces)) + list(
            zip(protection_summaries, protection_traces)
        ) + list(
            zip(policy_matrix_summaries, policy_matrix_traces)
        ) + list(
            zip(azh_c0_summaries, azh_c0_traces)
        ) + list(
            zip(azh_cost_summaries, azh_cost_traces)
        )
        for previous, source in paired_cases:
            if not _is_promising_retry_cap(previous):
                continue
            case_id = previous["case_id"] + "-losses50"
            trace = viability.run_surface_viability_scenario(
                **_retry_extension_options(previous, source, storage_root),
            )
            trace["measurement_case_id"] = case_id
            summary = summarize_scenario(trace)
            summary.update({
                "case_id": case_id,
                "failure_cap": 50,
                "extended_from_case_id": previous["case_id"],
            })
            extended_traces.append(trace)
            extended_summaries.append(summary)

    return {
        "format": "dd-b2-2d-combined-relic-followup-v1",
        "baseline_sha": BASELINE_SHA,
        "source_archive_sha256": source_archive_sha256,
        "source_archive_path": str(source_archive_path),
        "paired_seeds": list(seeds),
        "selected_policy_by_config": selected_policy_by_config,
        "combined_relic": "vitality_protection",
        "combined_relic_values": viability.SURFACE_RELICS["vitality_protection"],
        "alternate_protection_policies": {
            "{}: {}".format(drifter, config): policy
            for (drifter, config), policy in ALTERNATE_PROTECTION_POLICIES.items()
        },
        "combat_configurations": viability.EXPERIMENT_CONFIGS,
        "measurement_code_sha256": hashlib.sha256(TOOL_PATH.read_bytes()).hexdigest(),
        "viability_harness_sha256": hashlib.sha256(Path(viability.__file__).read_bytes()).hexdigest(),
        "chronological_harness_sha256": hashlib.sha256(Path(chronological.__file__).read_bytes()).hexdigest(),
        "python_runtime": sys.version,
        "counts": {
            "combined_relic_scenarios": len(traces),
            "protection_followup_scenarios": len(protection_traces),
            "branoc_brace_followup_scenarios": len(branoc_brace_traces),
            "protection_policy_matrix_scenarios": len(policy_matrix_traces),
            "azh_c0_protection_scenarios": len(azh_c0_traces),
            "azh_skillfirst_cost_sensitivity_scenarios": len(azh_cost_traces),
            "extended_50_defeat_scenarios": len(extended_traces),
        },
        "combined_relic_summaries": summaries,
        "protection_followup_summaries": protection_summaries,
        "branoc_brace_followup_summaries": branoc_brace_summaries,
        "protection_policy_matrix_summaries": policy_matrix_summaries,
        "azh_c0_protection_summaries": azh_c0_summaries,
        "azh_skillfirst_cost_sensitivity_summaries": azh_cost_summaries,
        "combined_relic_traces": traces,
        "protection_followup_traces": protection_traces,
        "branoc_brace_followup_traces": branoc_brace_traces,
        "protection_policy_matrix_traces": policy_matrix_traces,
        "azh_c0_protection_traces": azh_c0_traces,
        "azh_skillfirst_cost_sensitivity_traces": azh_cost_traces,
        "extended_summaries": extended_summaries,
        "extended_traces": extended_traces,
    }


def run_b2_2d_study(
    *,
    seeds=SEEDS,
    max_failures_per_encounter=8,
    extend_promising=True,
    storage_root,
):
    seeds = tuple(seeds)
    if not seeds:
        raise ValueError("at least one paired seed is required")

    full_traces = []
    summaries = []
    strategy_by_drifter = viability.EXPERIMENT_STRATEGY_PLANS
    for config_id, config in viability.EXPERIMENT_CONFIGS.items():
        for drifter_id, plan_set in strategy_by_drifter.items():
            if isinstance(plan_set[0], str):
                plan_set = (plan_set,)
            for strategy_id, target_policy, action_policy in plan_set:
                for advancement_policy in POLICIES:
                    growth_profiles = (
                        viability.EXPERIMENT_GROWTH_PROFILES
                        if advancement_policy == "skills_first"
                        else (
                            "balanced"
                            if advancement_policy == "attributes_first_balanced"
                            else "specialist",
                        )
                    )
                    for growth_profile in growth_profiles:
                        for seed in seeds:
                            case_id = _case_id(
                                config_id,
                                drifter_id,
                                advancement_policy,
                                seed,
                                growth_profile=growth_profile,
                                strategy_id=strategy_id,
                            )
                            trace = viability.run_surface_viability_scenario(
                                drifter_id,
                                strategy_id,
                                seed=seed,
                                growth_profile=growth_profile,
                                advancement_policy=advancement_policy,
                                target_policy=target_policy,
                                action_policy=action_policy,
                                experiment_id=config_id,
                                surface_momentum_enabled=config["surface_momentum_enabled"],
                                mana_cost_profile=config["mana_cost_profile"],
                                max_failures_per_encounter=max_failures_per_encounter,
                                storage_root=Path(storage_root) / case_id,
                            )
                            trace["measurement_case_id"] = case_id
                            summary = summarize_scenario(trace)
                            summary["case_id"] = case_id
                            summary["failure_cap"] = max_failures_per_encounter
                            full_traces.append(trace)
                            summaries.append(summary)

    c0_summaries = [row for row in summaries if row["experiment_id"] == "C0"]
    selected_policies = _select_relic_policy(c0_summaries)
    relic_summaries = []
    relic_traces = []
    for drifter_id, relic_ids in RELICS_BY_DRIFTER.items():
        selected = selected_policies[drifter_id]
        strategy_id = selected["strategy_id"]
        policy = selected["advancement_policy"]
        growth_profile = selected["growth_profile"]
        strategy_plan = next(
            plan
            for plan in (
                (strategy_by_drifter[drifter_id],)
                if isinstance(strategy_by_drifter[drifter_id][0], str)
                else strategy_by_drifter[drifter_id]
            )
            if plan[0] == strategy_id
        )
        _, target_policy, action_policy = strategy_plan
        for relic_id in relic_ids:
            for seed in seeds:
                case_id = _case_id(
                    "C0",
                    drifter_id,
                    policy,
                    seed,
                    relic=relic_id,
                    growth_profile=growth_profile,
                    strategy_id=strategy_id,
                )
                trace = viability.run_surface_viability_scenario(
                    drifter_id,
                    strategy_id,
                    seed=seed,
                    growth_profile=growth_profile,
                    advancement_policy=policy,
                    target_policy=target_policy,
                    action_policy=action_policy,
                    experiment_id="C0",
                    surface_momentum_enabled=True,
                    mana_cost_profile="current",
                    surface_relic=relic_id,
                    max_failures_per_encounter=max_failures_per_encounter,
                    storage_root=Path(storage_root) / case_id,
                )
                trace["measurement_case_id"] = case_id
                summary = summarize_scenario(trace)
                summary["case_id"] = case_id
                summary["failure_cap"] = max_failures_per_encounter
                relic_traces.append(trace)
                relic_summaries.append(summary)

    combined_relic_summaries = []
    combined_relic_traces = []
    for drifter_id, relic_ids in COMBINED_RELIC_CASES.items():
        selected = selected_policies[drifter_id]
        strategy_id = selected["strategy_id"]
        policy = selected["advancement_policy"]
        growth_profile = selected["growth_profile"]
        strategy_plan = next(
            plan
            for plan in (
                (strategy_by_drifter[drifter_id],)
                if isinstance(strategy_by_drifter[drifter_id][0], str)
                else strategy_by_drifter[drifter_id]
            )
            if plan[0] == strategy_id
        )
        _, target_policy, action_policy = strategy_plan
        for config_id, config in viability.EXPERIMENT_CONFIGS.items():
            for relic_id in relic_ids:
                for seed in seeds:
                    case_id = _case_id(
                        config_id,
                        drifter_id,
                        policy,
                        seed,
                        relic=relic_id,
                        growth_profile=growth_profile,
                        strategy_id=strategy_id,
                    )
                    trace = viability.run_surface_viability_scenario(
                        drifter_id,
                        strategy_id,
                        seed=seed,
                        growth_profile=growth_profile,
                        advancement_policy=policy,
                        target_policy=target_policy,
                        action_policy=action_policy,
                        experiment_id=config_id,
                        surface_momentum_enabled=config["surface_momentum_enabled"],
                        mana_cost_profile=config["mana_cost_profile"],
                        surface_relic=relic_id,
                        max_failures_per_encounter=max_failures_per_encounter,
                        storage_root=Path(storage_root) / case_id,
                    )
                    trace["measurement_case_id"] = case_id
                    summary = summarize_scenario(trace)
                    summary["case_id"] = case_id
                    summary["failure_cap"] = max_failures_per_encounter
                    combined_relic_traces.append(trace)
                    combined_relic_summaries.append(summary)

    extension_cases = [
        row
        for row in summaries + relic_summaries + combined_relic_summaries
        if row["failure_cap"] == max_failures_per_encounter
        and _is_promising_retry_cap(row)
    ]
    extended_summaries = []
    extended_traces = []
    if extend_promising and max_failures_per_encounter < 50:
        for previous in extension_cases:
            source = next(
                trace
                for trace in full_traces + relic_traces + combined_relic_traces
                if trace["measurement_case_id"] == previous["case_id"]
            )
            case_id = previous["case_id"] + "-losses50"
            drifter_id = source["drifter_id"]
            strategy_id = source["strategy_id"]
            config_id = source["experiment_id"]
            config = viability.EXPERIMENT_CONFIGS[config_id]
            trace = viability.run_surface_viability_scenario(
                drifter_id,
                strategy_id,
                seed=source["seed"],
                growth_profile=source["growth_profile"],
                advancement_policy=source["advancement_policy"],
                target_policy=source["target_policy"],
                action_policy=source["action_policy"],
                experiment_id=config_id,
                surface_momentum_enabled=config["surface_momentum_enabled"],
                mana_cost_profile=config["mana_cost_profile"],
                surface_relic=source["surface_relic"],
                max_failures_per_encounter=50,
                storage_root=Path(storage_root) / case_id,
            )
            trace["measurement_case_id"] = case_id
            summary = summarize_scenario(trace)
            summary.update({
                "case_id": case_id,
                "failure_cap": 50,
                "extended_from_case_id": previous["case_id"],
            })
            extended_summaries.append(summary)
            extended_traces.append(trace)

    return {
        "format": "dd-b2-2d-surface-sensitivity-v1",
        "baseline_sha": BASELINE_SHA,
        "measurement_source_head": BASELINE_SHA,
        "measurement_runtime": "New Game + authoritative OverworldSession, Battle, resolver, progression, and settlement",
        "scope": "B2.2D diagnostic measurement only; no production gameplay or authored values changed",
        "paired_seeds": list(seeds),
        "advancement_policies": list(POLICIES),
        "surface_targets": list(SURFACE_TARGETS),
        "combat_configurations": viability.EXPERIMENT_CONFIGS,
        "relic_values": viability.SURFACE_RELICS,
        "combined_relic_values": {
            drifter_id: list(relic_ids)
            for drifter_id, relic_ids in COMBINED_RELIC_CASES.items()
        },
        "relic_policy_selection": {
            "policy_by_drifter": selected_policies,
            "ranking": [
                "Hub arrivals",
                "unique target encounter clears",
                "target encounter victories",
                "fewer defeats",
                "remaining HP plus Mana",
            ],
            "selection_scope": "paired C0 no-relic runs only",
        },
        "extension_rule": "Extend only a retry-cap case that has already cleared at least two of the four target encounters; repeat it from New Game with the same seed and a 50-defeat cap.",
        "promising_cases_extended": bool(extend_promising),
        "measurement_code_sha256": hashlib.sha256(TOOL_PATH.read_bytes()).hexdigest(),
        "viability_harness_sha256": hashlib.sha256(Path(viability.__file__).read_bytes()).hexdigest(),
        "chronological_harness_sha256": hashlib.sha256(Path(chronological.__file__).read_bytes()).hexdigest(),
        "python_runtime": sys.version,
        "command": list(sys.argv),
        "counts": {
            "advancement_and_c0_c3_scenarios": len(full_traces),
            "independent_relic_scenarios": len(relic_traces),
            "combined_relic_scenarios": len(combined_relic_traces),
            "extended_50_defeat_scenarios": len(extended_traces),
        },
        "advancement_and_combat_summaries": summaries,
        "relic_summaries": relic_summaries,
        "combined_relic_summaries": combined_relic_summaries,
        "extended_summaries": extended_summaries,
        "full_traces": full_traces,
        "relic_traces": relic_traces,
        "combined_relic_traces": combined_relic_traces,
        "extended_traces": extended_traces,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", default=",".join(map(str, SEEDS)))
    parser.add_argument("--retry-cap", type=int, default=8)
    parser.add_argument("--combined-followup-from", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    seeds = tuple(int(part.strip()) for part in args.seeds.split(","))
    with tempfile.TemporaryDirectory(prefix="dd-b2-2d-sensitivity-") as temp_root:
        if args.combined_followup_from is None:
            result = run_b2_2d_study(
                seeds=seeds,
                max_failures_per_encounter=args.retry_cap,
                storage_root=temp_root,
            )
        else:
            result = run_combined_relic_followup(
                args.combined_followup_from,
                seeds=seeds,
                max_failures_per_encounter=args.retry_cap,
                storage_root=temp_root,
            )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("wb") as raw_output:
        with gzip.GzipFile(fileobj=raw_output, mode="wb", compresslevel=9, mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8") as stream:
                json.dump(result, stream, indent=2, sort_keys=True)
                stream.write("\n")


if __name__ == "__main__":
    main()
