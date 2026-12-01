"""Measure bounded Surface encounter-composition counterfactuals on live sessions."""

from __future__ import annotations

import argparse
from collections import Counter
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

import b2_2d_surface_sensitivity as sensitivity
import b2_chronological_campaign_audit as chronological
import b2_starting_viability_audit as viability
from app.content.catalog import get_encounter_spec, get_enemy_spec


TOOL_PATH = Path(__file__).resolve()
BASELINE_SHA = "8ceb955dc6b11e925a27f686cbe2942156b24fc4"
B2_2D_ARCHIVE_PATH = Path("docs/current/milestones/b2-2d-surface-advancement-relic-experiment.json.gz")
B2_2D_ARCHIVE_SHA256 = "D42D6A0EAFB17F4B868F91B130E6BA09413CA6DDDA11A913FA28B121C38BCEA5"
SEEDS = (20261201, 20261202, 20261203)
RELICS = ("none", "protection")
COMPOSITION_VARIANTS = {
    "authored": {},
    "warrior_pair_one_goblin": {
        "surface_warrior_pair": ("goblin", "goblin_warrior"),
    },
    "shaman_pair_one_goblin": {
        "surface_shaman_pair": ("goblin", "goblin_shaman"),
    },
    "lord_without_warrior": {
        "surface_goblin_lord": ("goblin_lord", "goblin"),
    },
    "combined": {
        "surface_warrior_pair": ("goblin", "goblin_warrior"),
        "surface_shaman_pair": ("goblin", "goblin_shaman"),
        "surface_goblin_lord": ("goblin_lord", "goblin"),
    },
}
CHARACTER_PLANS = {
    "branoc": ("brace_ironwake", "threat_rank", "guarded"),
    "azhvielle": ("freeze_budgeted", "boss_adds_first", "control_first"),
    "zhaivra": ("prepared_poison", "boss_adds_first", "boss_pressure"),
    "joruun": ("storm_full", "boss_lord_first", "control_first"),
}
AZH_ARCANE_TARGET_CASES = (
    ("authored", "boss_adds_first"),
    ("authored", "boss_lord_first"),
    ("lord_without_warrior", "boss_adds_first"),
    ("lord_without_warrior", "boss_lord_first"),
)
AZHVIELLE_MOVE_NAMES = (
    "Gravemantle Rupture",
    "Gloamweight Sepulcher",
    "Mournglass Bloom",
    "Causality Nullwake",
)


def composition_overrides(variant_id):
    try:
        return {
            encounter_id: tuple(enemy_ids)
            for encounter_id, enemy_ids in COMPOSITION_VARIANTS[variant_id].items()
        }
    except KeyError as error:
        raise ValueError(f"unknown Surface composition variant: {variant_id!r}") from error


def _base_reward_profile(archetype_ids):
    items = Counter()
    experience = 0
    gold = 0
    for archetype_id in archetype_ids:
        enemy = get_enemy_spec(archetype_id)
        experience += enemy.exp_reward
        gold += enemy.gold_reward
        items.update(dict(enemy.item_drops))
    return {"experience": experience, "gold": gold, "items": dict(items)}


def _reward_profile_delta(before, after):
    before_items = before["items"]
    after_items = after["items"]
    item_delta = {
        item_id: after_items.get(item_id, 0) - before_items.get(item_id, 0)
        for item_id in sorted(set(before_items) | set(after_items))
        if after_items.get(item_id, 0) != before_items.get(item_id, 0)
    }
    return {
        "experience": after["experience"] - before["experience"],
        "gold": after["gold"] - before["gold"],
        "items": item_delta,
    }


def composition_reward_delta(variant_id):
    total = {"experience": 0, "gold": 0, "items": Counter()}
    for encounter_id, after_ids in composition_overrides(variant_id).items():
        before_ids = get_encounter_spec(encounter_id).enemy_archetype_ids
        delta = _reward_profile_delta(
            _base_reward_profile(before_ids),
            _base_reward_profile(after_ids),
        )
        total["experience"] += delta["experience"]
        total["gold"] += delta["gold"]
        total["items"].update(delta["items"])
    return {
        "experience": total["experience"],
        "gold": total["gold"],
        "items": {
            item_id: quantity
            for item_id, quantity in sorted(total["items"].items())
            if quantity
        },
    }


def composition_reward_consequences():
    consequences = {}
    for variant_id in COMPOSITION_VARIANTS:
        rows = []
        for encounter_id, after_ids in composition_overrides(variant_id).items():
            before_ids = get_encounter_spec(encounter_id).enemy_archetype_ids
            before = _base_reward_profile(before_ids)
            after = _base_reward_profile(after_ids)
            rows.append({
                "encounter_id": encounter_id,
                "before_enemy_ids": list(before_ids),
                "after_enemy_ids": list(after_ids),
                "before_base_rewards": before,
                "after_base_rewards": after,
                "delta": _reward_profile_delta(before, after),
            })
        consequences[variant_id] = {
            "per_encounter": rows,
            "total_delta": composition_reward_delta(variant_id),
        }
    return consequences


def _outcome_types(event):
    return {
        outcome.get("type")
        for outcome in event.get("outcomes", ())
        if isinstance(outcome, dict)
    }


def summarize_azh_lord_attempt(attempt):
    enemies = attempt.get("battle_start", {}).get("enemies", ())
    lord = next(
        (enemy for enemy in enemies if enemy.get("archetype_id") == "goblin_lord"),
        None,
    )
    if lord is None:
        raise ValueError("Azhvielle boss audit requires the Goblin Lord")

    constitution = lord["attributes"]["constitution"]
    spirit = lord["attributes"]["spirit"]
    player_events = []
    commands = []
    for turn in attempt.get("turns", ()):
        commands.extend(turn.get("commands", ()))
        player_events.extend(
            event
            for event in turn.get("events", ())
            if event.get("actor", "").startswith("Azhvielle")
        )

    move_names = set(AZHVIELLE_MOVE_NAMES)
    move_events = [event for event in player_events if event.get("action") in move_names]
    move_counts = Counter(
        command.get("move")
        for command in commands
        if command.get("move") in move_names
    )
    move_damage = Counter()
    move_hits = Counter()
    move_misses = Counter()
    arcane_setup_count = 0
    arcane_payoff_count = 0
    arcane_payoff_same_target_count = 0
    pending_broken_target = None

    for event in player_events:
        action = event.get("action")
        if action in move_names:
            if event.get("hit") is True:
                move_hits[action] += 1
            elif event.get("hit") is False:
                move_misses[action] += 1
            if event.get("type") == "damage":
                move_damage[action] += event.get("amount", 0)

        outcomes = _outcome_types(event)
        if "overcharge_gained" in outcomes:
            arcane_setup_count += 1
            pending_broken_target = (
                event.get("target") if "break_applied" in outcomes else None
            )
        if "overcharge_consumed" in outcomes:
            arcane_payoff_count += 1
            arcane_payoff_same_target_count += (
                event.get("target") == pending_broken_target
            )
            pending_broken_target = None

    command_counts = Counter(command.get("action") for command in commands)
    healing_events = [
        event for event in player_events if event.get("type") == "healing"
    ]
    moves = attempt.get("battle_start", {}).get("player", {}).get("moves", ())
    authored_moves = [
        move for move in moves if move.get("name") in AZHVIELLE_MOVE_NAMES
    ]
    return {
        "node_id": attempt.get("node_id"),
        "attempt": attempt.get("attempt"),
        "winner": attempt.get("winner"),
        "entry_level": attempt.get("advancement_at_entry", {}).get("level"),
        "entry_attributes": attempt.get("advancement_at_entry", {}).get("attributes"),
        "lord_hp": lord.get("hp"),
        "lord_attributes": lord.get("attributes"),
        "enemy_base_mitigation": {
            "physical": constitution // 4,
            "magical": spirit // 4,
            "hybrid": ((constitution + spirit) // 2) // 4,
        },
        "authored_moves": authored_moves,
        "move_counts": dict(sorted(move_counts.items())),
        "move_hits": dict(sorted(move_hits.items())),
        "move_misses": dict(sorted(move_misses.items())),
        "move_damage": dict(sorted(move_damage.items())),
        "arcane_setup_count": arcane_setup_count,
        "arcane_payoff_count": arcane_payoff_count,
        "arcane_payoff_same_target_count": arcane_payoff_same_target_count,
        "healing_actions": sum(
            command_counts[action]
            for action in ("heal", "healing_potion", "mana_potion")
        ),
        "healing_hp_restored": sum(event.get("amount", 0) for event in healing_events),
        "defend_actions": command_counts["defend"],
        "damage_per_player_attack_action": sum(move_damage.values())
        / max(1, sum(move_counts.values())),
    }


def _items_delta(before, after):
    return {
        key: after.get(key, 0) - before.get(key, 0)
        for key in sorted(set(before) | set(after))
        if after.get(key, 0) != before.get(key, 0)
    }


def actual_gold_delta(before, after):
    before_total = before.get("player_gold", 0) + before.get("shared_gold", 0)
    after_total = after.get("player_gold", 0) + after.get("shared_gold", 0)
    return after_total - before_total


def summarize_scenario(trace, *, composition_id, mana_cost_profile, action_policy):
    summary = sensitivity.summarize_scenario(trace)
    reward_rows = []
    for battle in trace["battles"]:
        before = battle["state_before"]
        after = battle["state_after"]
        reward_rows.append({
            "node_id": battle["node_id"],
            "encounter_id": battle["encounter_id"],
            "winner": battle["winner"],
            "attempt": battle["attempt"],
            "enemy_archetype_ids": [
                enemy["archetype_id"]
                for enemy in battle["battle_start"]["enemies"]
            ],
            "experience_delta": battle["xp_delta"],
            "gold_delta": actual_gold_delta(before, after),
            "player_gold_delta": (
                after.get("player_gold", 0) - before.get("player_gold", 0)
            ),
            "shared_gold_delta": (
                after.get("shared_gold", 0) - before.get("shared_gold", 0)
            ),
            "shared_items_delta": _items_delta(
                before.get("shared_items", {}),
                after.get("shared_items", {}),
            ),
        })
    summary.update({
        "composition_id": composition_id,
        "composition_overrides": composition_overrides(composition_id),
        "mana_cost_profile": mana_cost_profile,
        "action_policy": action_policy,
        "first_recruitment": trace["first_recruitment"],
        "end_shared_gold": trace["end"]["shared_gold"],
        "end_shared_items": trace["end"]["shared_items"],
        "end_level": trace["end"]["level"],
        "encounter_rewards": reward_rows,
    })
    return summary


def _run_case(
    *,
    composition_id,
    drifter_id,
    seed,
    relic_id,
    mana_cost_profile,
    action_policy,
    target_policy,
    storage_root,
    case_group,
    max_failures_per_encounter,
    strategy_id=None,
):
    planned_strategy, plan_target_policy, plan_action_policy = CHARACTER_PLANS[drifter_id]
    strategy_id = strategy_id or planned_strategy
    resolved_target_policy = target_policy or plan_target_policy
    resolved_action_policy = action_policy or plan_action_policy
    overrides = composition_overrides(composition_id)
    case_id = "{}-{}-{}-{}-{}-{}-{}-{}-{}".format(
        case_group,
        composition_id,
        drifter_id,
        strategy_id,
        relic_id,
        mana_cost_profile,
        resolved_action_policy,
        resolved_target_policy,
        seed,
    )
    trace = viability.run_surface_viability_scenario(
        drifter_id,
        strategy_id,
        seed=seed,
        growth_profile="specialist",
        advancement_policy="skills_first",
        target_policy=resolved_target_policy,
        action_policy=resolved_action_policy,
        experiment_id=viability._resolve_experiment_id(
            False,
            mana_cost_profile,
        ),
        surface_momentum_enabled=False,
        mana_cost_profile=mana_cost_profile,
        surface_relic=relic_id,
        encounter_composition_overrides=overrides,
        max_failures_per_encounter=max_failures_per_encounter,
        storage_root=Path(storage_root) / case_id,
    )
    trace["measurement_case_id"] = case_id
    trace["composition_id"] = composition_id
    trace["case_group"] = case_group
    trace["action_policy_requested"] = resolved_action_policy
    summary = summarize_scenario(
        trace,
        composition_id=composition_id,
        mana_cost_profile=mana_cost_profile,
        action_policy=resolved_action_policy,
    )
    summary.update({
        "case_id": case_id,
        "case_group": case_group,
        "failure_cap_per_encounter": max_failures_per_encounter,
        "target_policy": resolved_target_policy,
        "strategy_id": strategy_id,
    })
    return summary, trace


def _append_case(group, summary, trace, traces, summaries, azh_lord_attempts):
    summaries.append(summary)
    traces.append(trace)
    if trace["drifter_id"] == "azhvielle":
        for battle in trace["battles"]:
            if battle["node_id"] == "surface_goblin_lord":
                azh_lord_attempts.append({
                    "case_id": summary["case_id"],
                    "case_group": group,
                    "composition_id": summary["composition_id"],
                    "surface_relic": trace["surface_relic"],
                    "mana_cost_profile": trace["mana_cost_profile"],
                    "action_policy": trace["action_policy_requested"],
                    "target_policy": trace["target_policy"],
                    "strategy_id": trace["strategy_id"],
                    "seed": trace["seed"],
                    **summarize_azh_lord_attempt(battle),
                })


def run_b2_2e_study(
    *,
    seeds=SEEDS,
    max_failures_per_encounter=8,
    storage_root,
):
    seeds = tuple(seeds)
    if not seeds:
        raise ValueError("at least one paired seed is required")
    if max_failures_per_encounter < 1:
        raise ValueError("retry cap must be positive")

    traces = []
    summaries = []
    azh_lord_attempts = []
    composition_ids = tuple(COMPOSITION_VARIANTS)

    for composition_id in composition_ids:
        for drifter_id in chronological.DRIFTER_IDS:
            for relic_id in RELICS:
                for seed in seeds:
                    summary, trace = _run_case(
                        composition_id=composition_id,
                        drifter_id=drifter_id,
                        seed=seed,
                        relic_id=relic_id,
                        mana_cost_profile="current",
                        action_policy=None,
                        target_policy=None,
                        storage_root=storage_root,
                        case_group="main_current_cost",
                        max_failures_per_encounter=max_failures_per_encounter,
                    )
                    _append_case(
                        "main_current_cost",
                        summary,
                        trace,
                        traces,
                        summaries,
                        azh_lord_attempts,
                    )

    for composition_id in composition_ids:
        for relic_id in RELICS:
            for seed in seeds:
                summary, trace = _run_case(
                    composition_id=composition_id,
                    drifter_id="azhvielle",
                    seed=seed,
                    relic_id=relic_id,
                    mana_cost_profile="experimental",
                    action_policy=None,
                    target_policy=None,
                    storage_root=storage_root,
                    case_group="azh_experimental_cost",
                    max_failures_per_encounter=max_failures_per_encounter,
                )
                _append_case(
                    "azh_experimental_cost",
                    summary,
                    trace,
                    traces,
                    summaries,
                    azh_lord_attempts,
                )

    for composition_id in composition_ids:
        for relic_id in RELICS:
            for mana_cost_profile in ("current", "experimental"):
                for seed in seeds:
                    summary, trace = _run_case(
                        composition_id=composition_id,
                        drifter_id="azhvielle",
                        seed=seed,
                        relic_id=relic_id,
                        mana_cost_profile=mana_cost_profile,
                        action_policy="boss_pressure",
                        target_policy="boss_adds_first",
                        storage_root=storage_root,
                        case_group="azh_boss_pressure",
                        max_failures_per_encounter=max_failures_per_encounter,
                        strategy_id="arcane_loop",
                    )
                    _append_case(
                        "azh_boss_pressure",
                        summary,
                        trace,
                        traces,
                        summaries,
                        azh_lord_attempts,
                    )

    for composition_id, target_policy in AZH_ARCANE_TARGET_CASES:
        for relic_id in RELICS:
            for action_policy in ("control_first", "boss_pressure"):
                for seed in seeds:
                    summary, trace = _run_case(
                        composition_id=composition_id,
                        drifter_id="azhvielle",
                        seed=seed,
                        relic_id=relic_id,
                        mana_cost_profile="current",
                        action_policy=action_policy,
                        target_policy=target_policy,
                        storage_root=storage_root,
                        case_group="azh_arcane_targeting",
                        max_failures_per_encounter=max_failures_per_encounter,
                        strategy_id="arcane_loop",
                    )
                    _append_case(
                        "azh_arcane_targeting",
                        summary,
                        trace,
                        traces,
                        summaries,
                        azh_lord_attempts,
                    )

    return {
        "format": "dd-b2-2e-surface-encounter-pressure-v1",
        "baseline_sha": BASELINE_SHA,
        "measurement_source_head": BASELINE_SHA,
        "scope": "B2.2E diagnostic-only Surface encounter composition and Azhvielle damage audit",
        "runtime": "New Game and authoritative OverworldSession, Battle, resolver, progression, encounter rewards, and recruitment eligibility",
        "seeds": list(seeds),
        "advancement_policy": "skills_first",
        "growth_profile": "specialist",
        "character_policies": {
            "azhvielle_primary": "freeze_budgeted with control_first; matching the earlier character-specific viability policy",
            "azhvielle_arcane_audit": "arcane_loop, comparing adds-first and Lord-first targeting plus guarded and pressure actions",
        },
        "failure_cap_per_encounter": max_failures_per_encounter,
        "surface_momentum": "disabled for both factions on Surface; normal M7 resumes on Floor I",
        "mana_cost_profiles": {
            "current": "authored values",
            "experimental": dict(viability.AZHVIELLE_EXPERIMENTAL_MANA_COSTS),
        },
        "surface_protection_candidate": {
            "value_percent": 20,
            "surface_only": True,
            "persistent": False,
        },
        "composition_variants": composition_reward_consequences(),
        "reward_accounting_note": (
            "Composition reward deltas are per-enemy catalog projections. "
            "The live session settles by authored encounter identity; actual "
            "XP, total gold across player/shared ownership, and item changes "
            "are recorded per battle in encounter_rewards."
        ),
        "scenario_counts": {
            "main_current_cost": len([
                row for row in summaries if row["case_group"] == "main_current_cost"
            ]),
            "azh_experimental_cost": len([
                row for row in summaries if row["case_group"] == "azh_experimental_cost"
            ]),
            "azh_boss_pressure": len([
                row for row in summaries if row["case_group"] == "azh_boss_pressure"
            ]),
            "azh_arcane_targeting": len([
                row for row in summaries if row["case_group"] == "azh_arcane_targeting"
            ]),
            "total": len(summaries),
        },
        "scenarios": summaries,
        "azh_lord_attempts": azh_lord_attempts,
        "full_traces": traces,
        "metadata": {
            "b2_2d_archive_path": str(B2_2D_ARCHIVE_PATH),
            "b2_2d_archive_sha256": B2_2D_ARCHIVE_SHA256,
            "measurement_code_sha256": hashlib.sha256(TOOL_PATH.read_bytes()).hexdigest(),
            "viability_harness_sha256": hashlib.sha256(
                Path(viability.__file__).read_bytes()
            ).hexdigest(),
            "surface_sensitivity_harness_sha256": hashlib.sha256(
                Path(sensitivity.__file__).read_bytes()
            ).hexdigest(),
            "chronological_harness_sha256": hashlib.sha256(
                Path(chronological.__file__).read_bytes()
            ).hexdigest(),
            "python_runtime": sys.version,
            "command": list(sys.argv),
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", default=",".join(map(str, SEEDS)))
    parser.add_argument("--retry-cap", type=int, default=8)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    seeds = tuple(int(part.strip()) for part in args.seeds.split(","))
    with tempfile.TemporaryDirectory(prefix="dd-b2-2e-surface-pressure-") as temp_root:
        result = run_b2_2e_study(
            seeds=seeds,
            max_failures_per_encounter=args.retry_cap,
            storage_root=temp_root,
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("wb") as raw_output:
        with gzip.GzipFile(
            fileobj=raw_output,
            mode="wb",
            compresslevel=9,
            mtime=0,
        ) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8") as stream:
                json.dump(result, stream, indent=2, sort_keys=True)
                stream.write("\n")


if __name__ == "__main__":
    main()
