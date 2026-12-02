"""Measure Surface-only incoming-damage and enemy-HP counterfactuals."""

from __future__ import annotations

import argparse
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

import b2_2e_surface_encounter_pressure as encounter_pressure
import b2_starting_viability_audit as viability
import b2_chronological_campaign_audit as chronological
from app.combat import resolver
from app.combat.combatant import is_enemy_combatant
from app.combat.status_state import StatusState


TOOL_PATH = Path(__file__).resolve()
BASELINE_SHA = viability.BASELINE_SHA
MEASUREMENT_SOURCE_HEAD = "39f34505704bfb29e8550418f014bc0553fb333c"
SEEDS = (20261201, 20261202, 20261203)
DAMAGE_PERCENTAGES = (100, 80, 65, 50)
HP_PERCENTAGES = (80, 65, 50)
ADVANCEMENT_PROFILES = {
    "skills_first": ("skills_first", "specialist"),
    "balanced": ("attributes_first_balanced", "balanced"),
    "constitution_first": ("constitution_only", "constitution_first"),
}
NON_CONSTITUTION_POLICIES = ("skills_first", "balanced")
REASONABLE_DEFEATS_PER_ENCOUNTER = 3
PROTECTION_DAMAGE_PERCENT = (
    100 - viability.SURFACE_RELICS["protection"]["damage_reduction_percent"]
)
STATUS_TICK_METHODS = {
    "_advance_burn": "_find_burn",
    "_advance_poison": "_find_poison",
    "_advance_frostbite": "_find_frostbite",
}


def scale_resolved_damage(amount, percent):
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
        raise ValueError("resolved damage must be a nonnegative integer")
    if isinstance(percent, bool) or not isinstance(percent, int) or not 1 <= percent <= 100:
        raise ValueError("damage percent must be an integer from 1 to 100")
    if amount == 0:
        return 0
    return max(1, amount * percent // 100)


@contextmanager
def resolved_surface_damage_scope(percent):
    """Scale enemy-caused damage after combat resolution, only during a scenario."""
    scale_resolved_damage(0, percent)
    original_apply_damage = resolver._apply_damage
    original_status_methods = {
        name: getattr(StatusState, name)
        for name in STATUS_TICK_METHODS
    }
    evidence = {
        "damage_percent": percent,
        "application_point": "after resolver hit/defense/critical calculation, before HP removal",
        "direct": {"hits": 0, "resolved_damage": 0, "scaled_damage": 0, "hp_removed": 0},
        "status": {"ticks": 0, "resolved_damage": 0, "scaled_damage": 0, "hp_removed": 0},
    }

    def attributed_apply_damage(actor, target, move, *args, **kwargs):
        if not is_enemy_combatant(actor) or is_enemy_combatant(target):
            return original_apply_damage(actor, target, move, *args, **kwargs)

        health = target.health
        original_take_damage = health.take_damage
        had_override = "take_damage" in getattr(health, "__dict__", {})

        def scaled_take_damage(amount):
            scaled = scale_resolved_damage(amount, percent)
            before = health.current
            evidence["direct"]["resolved_damage"] += amount
            evidence["direct"]["scaled_damage"] += scaled
            evidence["direct"]["hits"] += 1
            result = original_take_damage(scaled)
            evidence["direct"]["hp_removed"] += before - health.current
            return result

        health.take_damage = scaled_take_damage
        try:
            return original_apply_damage(actor, target, move, *args, **kwargs)
        finally:
            if had_override:
                health.take_damage = original_take_damage
            else:
                del health.take_damage

    resolver._apply_damage = attributed_apply_damage

    for method_name, finder_name in STATUS_TICK_METHODS.items():
        original = original_status_methods[method_name]

        def scaled_status_tick(
            status_state,
            actor,
            *,
            _finder_name=finder_name,
            _original=original,
        ):
            status = getattr(status_state, _finder_name)(actor)
            if (
                status is None
                or is_enemy_combatant(actor)
                or not is_enemy_combatant(status.source)
            ):
                return _original(status_state, actor)

            health = actor.health
            original_take_damage = health.take_damage
            had_override = "take_damage" in getattr(health, "__dict__", {})

            def scaled_take_damage(amount):
                scaled = scale_resolved_damage(amount, percent)
                before = health.current
                evidence["status"]["resolved_damage"] += amount
                evidence["status"]["scaled_damage"] += scaled
                evidence["status"]["ticks"] += 1
                result = original_take_damage(scaled)
                evidence["status"]["hp_removed"] += before - health.current
                return result

            health.take_damage = scaled_take_damage
            try:
                return _original(status_state, actor)
            finally:
                if had_override:
                    health.take_damage = original_take_damage
                else:
                    del health.take_damage

        setattr(StatusState, method_name, scaled_status_tick)

    try:
        yield evidence
    finally:
        resolver._apply_damage = original_apply_damage
        for method_name, original in original_status_methods.items():
            setattr(StatusState, method_name, original)


def damage_profile_source(percent):
    if percent == 100:
        return "authored resolved damage"
    if percent == PROTECTION_DAMAGE_PERCENT:
        return "existing 20% diagnostic Protection value"
    return "Surface-local diagnostic scaling"


def _scenario_id(group, damage_percent, hp_percent, drifter_id, policy_id, seed):
    return (
        f"{group}-damage{damage_percent}-hp{hp_percent}-"
        f"{drifter_id}-{policy_id}-{seed}"
    )


def _case_summary(trace, *, group, damage_percent, hp_percent, policy_id, damage_evidence):
    battles = trace["battles"]
    defeat_counts = {}
    attempts = {}
    for battle in battles:
        node_id = battle["node_id"]
        attempts[node_id] = attempts.get(node_id, 0) + 1
        if battle["winner"] == "enemy":
            defeat_counts[node_id] = defeat_counts.get(node_id, 0) + 1

    recruitment = trace["first_recruitment"]
    return {
        "case_id": trace["measurement_case_id"],
        "case_group": group,
        "drifter_id": trace["drifter_id"],
        "strategy_id": trace["strategy_id"],
        "target_policy": trace["target_policy"],
        "action_policy": trace["action_policy_requested"],
        "advancement_policy": trace["advancement_policy"],
        "growth_profile": trace["growth_profile"],
        "seed": trace["seed"],
        "surface_momentum_enabled": False,
        "enemy_resolved_damage_percent": damage_percent,
        "enemy_hp_percent": hp_percent,
        "damage_profile_source": damage_profile_source(damage_percent),
        "stop_reason": trace["stop_reason"],
        "hub_reached": trace["stop_reason"] == "hub_reached",
        "recruitment_offered": recruitment["offered"],
        "recruitment_cost": recruitment["cost"],
        "shared_gold_at_hub": recruitment["shared_gold"],
        "recruitment_affordable": recruitment["affordable"],
        "total_attempts": len(battles),
        "total_defeats": sum(defeat_counts.values()),
        "defeats_by_encounter": defeat_counts,
        "attempts_by_encounter": attempts,
        "max_defeats_per_encounter": max(defeat_counts.values(), default=0),
        "retry_cap_reached": trace["stop_reason"].startswith("retry_cap:"),
        "end_level": trace["end"]["level"],
        "end_hp": trace["end"]["health"],
        "end_mana": trace["end"]["mana"],
        "end_shared_gold": trace["end"]["shared_gold"],
        "end_shared_items": trace["end"]["shared_items"],
        "progression_events": trace["progression_events"],
        "rest_events": trace["rests"],
        "encounter_settlements": [
            {
                "node_id": battle["node_id"],
                "winner": battle["winner"],
                "xp_delta": battle["xp_delta"],
                "gold_delta": battle["gold_delta"],
            }
            for battle in battles
        ],
        "damage_application_evidence": damage_evidence,
        "battle_entry_hp_profiles": [
            {
                "node_id": battle["node_id"],
                "enemies": battle["battle_start"]["enemies"],
                "hp_scale": battle["battle_start"]["surface_enemy_hp_percent"],
                "hp_scale_evidence": battle["battle_start"]["enemy_hp_scale"],
            }
            for battle in battles
        ],
    }


def _run_case(
    *,
    group,
    damage_percent,
    hp_percent,
    drifter_id,
    policy_id,
    seed,
    failure_cap,
    storage_root,
):
    advancement_policy, growth_profile = ADVANCEMENT_PROFILES[policy_id]
    strategy_id, target_policy, action_policy = encounter_pressure.CHARACTER_PLANS[drifter_id]
    case_id = _scenario_id(
        group, damage_percent, hp_percent, drifter_id, policy_id, seed
    )
    with resolved_surface_damage_scope(damage_percent) as damage_evidence:
        trace = viability.run_surface_viability_scenario(
            drifter_id,
            strategy_id,
            seed=seed,
            growth_profile=growth_profile,
            advancement_policy=advancement_policy,
            target_policy=target_policy,
            action_policy=action_policy,
            surface_momentum_enabled=False,
            mana_cost_profile="current",
            surface_relic="none",
            surface_enemy_hp_percent=hp_percent,
            max_failures_per_encounter=failure_cap,
            storage_root=Path(storage_root) / case_id,
        )
    trace["measurement_case_id"] = case_id
    trace["case_group"] = group
    trace["action_policy_requested"] = action_policy
    summary = _case_summary(
        trace,
        group=group,
        damage_percent=damage_percent,
        hp_percent=hp_percent,
        policy_id=policy_id,
        damage_evidence=damage_evidence,
    )
    return summary, trace


def _profile_matrix(summaries, *, group, axis_name, axis_values):
    rows = []
    for axis_value in axis_values:
        for drifter_id in chronological.DRIFTER_IDS:
            for policy_id in ADVANCEMENT_PROFILES:
                cases = [
                    row for row in summaries
                    if row["case_group"] == group
                    and row[axis_name] == axis_value
                    and row["drifter_id"] == drifter_id
                    and row["advancement_policy"] == ADVANCEMENT_PROFILES[policy_id][0]
                ]
                successful = [row for row in cases if row["recruitment_affordable"]]
                rows.append({
                    axis_name: axis_value,
                    "drifter_id": drifter_id,
                    "policy_id": policy_id,
                    "paired_seeds": len(cases),
                    "affordable_hub_arrivals": len(successful),
                    "arrival_seeds": [row["seed"] for row in successful],
                    "total_defeats_by_seed": {
                        str(row["seed"]): row["total_defeats"] for row in cases
                    },
                    "max_encounter_defeats_by_seed": {
                        str(row["seed"]): row["max_defeats_per_encounter"]
                        for row in cases
                    },
                    "median_defeats_among_arrivals": (
                        statistics.median(row["total_defeats"] for row in successful)
                        if successful else None
                    ),
                    "retry_cap_seeds": [
                        row["seed"] for row in cases if row["retry_cap_reached"]
                    ],
                })
    return rows


def _passes_all_starter_screen(summaries, *, group, damage_percent, hp_percent):
    for drifter_id in chronological.DRIFTER_IDS:
        for policy_id in NON_CONSTITUTION_POLICIES:
            advancement_policy = ADVANCEMENT_PROFILES[policy_id][0]
            cases = [
                row for row in summaries
                if row["case_group"] == group
                and row["enemy_resolved_damage_percent"] == damage_percent
                and row["enemy_hp_percent"] == hp_percent
                and row["drifter_id"] == drifter_id
                and row["advancement_policy"] == advancement_policy
            ]
            credible = [
                row for row in cases
                if row["recruitment_affordable"]
                and row["max_defeats_per_encounter"] <= REASONABLE_DEFEATS_PER_ENCOUNTER
            ]
            if len(credible) < 2:
                return False
    return True


def run_b2_2f_study(*, seeds=SEEDS, failure_cap=8, storage_root):
    seeds = tuple(seeds)
    if not seeds:
        raise ValueError("at least one paired seed is required")
    if isinstance(failure_cap, bool) or not isinstance(failure_cap, int) or failure_cap < 1:
        raise ValueError("failure cap must be a positive integer")

    summaries = []
    traces = []
    for damage_percent in DAMAGE_PERCENTAGES:
        for policy_id in ADVANCEMENT_PROFILES:
            for drifter_id in chronological.DRIFTER_IDS:
                for seed in seeds:
                    summary, trace = _run_case(
                        group="damage_only",
                        damage_percent=damage_percent,
                        hp_percent=100,
                        drifter_id=drifter_id,
                        policy_id=policy_id,
                        seed=seed,
                        failure_cap=failure_cap,
                        storage_root=storage_root,
                    )
                    summaries.append(summary)
                    traces.append(trace)

    damage_candidates = [
        percent for percent in DAMAGE_PERCENTAGES
        if _passes_all_starter_screen(
            summaries,
            group="damage_only",
            damage_percent=percent,
            hp_percent=100,
        )
    ]
    hp_sweep_ran = not damage_candidates
    if hp_sweep_ran:
        for hp_percent in HP_PERCENTAGES:
            for policy_id in ADVANCEMENT_PROFILES:
                for drifter_id in chronological.DRIFTER_IDS:
                    for seed in seeds:
                        summary, trace = _run_case(
                            group="hp_only",
                            damage_percent=100,
                            hp_percent=hp_percent,
                            drifter_id=drifter_id,
                            policy_id=policy_id,
                            seed=seed,
                            failure_cap=failure_cap,
                            storage_root=storage_root,
                        )
                        summaries.append(summary)
                        traces.append(trace)

    hp_candidates = [
        percent for percent in HP_PERCENTAGES
        if hp_sweep_ran and _passes_all_starter_screen(
            summaries,
            group="hp_only",
            damage_percent=100,
            hp_percent=percent,
        )
    ]
    return {
        "format": "dd-b2-2f-surface-difficulty-calibration-v1",
        "qualified_gameplay_baseline_sha": BASELINE_SHA,
        "measurement_source_head": MEASUREMENT_SOURCE_HEAD,
        "scope": "diagnostic-only Surface damage and per-battle enemy HP sensitivity",
        "runtime": "authoritative New Game, OverworldSession, Battle, resolver, status, progression, settlement, and recruitment services",
        "seeds": list(seeds),
        "failure_cap_per_encounter": failure_cap,
        "surface_momentum": "disabled for both factions throughout Surface; normal campaign settings resume on later routes",
        "authored_roster": True,
        "surface_damage_percentages": list(DAMAGE_PERCENTAGES),
        "damage_profile_notes": {
            "100": "authored resolved enemy damage",
            str(PROTECTION_DAMAGE_PERCENT): (
                "same numeric reduction as the existing 20% diagnostic Protection candidate, "
                "applied to final resolved damage for an apples-to-apples percentage comparison"
            ),
            "65": "65% final resolved enemy damage, diagnostic only",
            "50": "50% final resolved enemy damage, diagnostic only",
        },
        "surface_hp_percentages": {
            "damage_only_stage": 100,
            "separate_hp_sensitivity_stage": list(HP_PERCENTAGES) if hp_sweep_ran else [],
        },
        "advancement_profiles": {
            key: {
                "session_policy": ADVANCEMENT_PROFILES[key][0],
                "growth_profile": ADVANCEMENT_PROFILES[key][1],
            }
            for key in ADVANCEMENT_PROFILES
        },
        "character_specific_strategies": {
            drifter_id: {
                "strategy_id": plan[0],
                "target_policy": plan[1],
                "action_policy": plan[2],
            }
            for drifter_id, plan in encounter_pressure.CHARACTER_PLANS.items()
        },
        "all_starter_credibility_screen": {
            "status": "analysis heuristic, not an approved product rule",
            "requirement": (
                "For each Drifter, both skills-first and balanced advancement reach an "
                "affordable 65g first-recruitment offer in at least two of three paired seeds."
            ),
            "reasonable_retry_threshold": (
                f"No more than {REASONABLE_DEFEATS_PER_ENCOUNTER} defeats at any one encounter "
                "in a qualifying seed; all other retry counts remain reported."
            ),
            "constitution_first_role": "diagnostic survivability comparison; not sufficient by itself to pass",
        },
        "damage_only_stage": {
            "scenario_count": sum(row["case_group"] == "damage_only" for row in summaries),
            "matrix": _profile_matrix(
                summaries,
                group="damage_only",
                axis_name="enemy_resolved_damage_percent",
                axis_values=DAMAGE_PERCENTAGES,
            ),
            "qualifying_damage_percentages": damage_candidates,
            "highest_damage_percentage_meeting_screen": max(damage_candidates) if damage_candidates else None,
        },
        "hp_sensitivity_stage": {
            "ran": hp_sweep_ran,
            "reason": (
                "No damage-only profile met the all-starter screen."
                if hp_sweep_ran
                else "A damage-only profile met the screen; separate HP sensitivity was not needed."
            ),
            "scenario_count": sum(row["case_group"] == "hp_only" for row in summaries),
            "matrix": _profile_matrix(
                summaries,
                group="hp_only",
                axis_name="enemy_hp_percent",
                axis_values=HP_PERCENTAGES,
            ) if hp_sweep_ran else [],
            "qualifying_hp_percentages_at_full_damage": hp_candidates,
            "smallest_hp_percent_meeting_screen": min(hp_candidates) if hp_candidates else None,
        },
        "summary": summaries,
        "full_traces": traces,
        "metadata": {
            "measurement_tool_sha256": hashlib.sha256(TOOL_PATH.read_bytes()).hexdigest(),
            "viability_harness_sha256": hashlib.sha256(Path(viability.__file__).read_bytes()).hexdigest(),
            "previous_surface_audit_sha256": hashlib.sha256(Path(encounter_pressure.__file__).read_bytes()).hexdigest(),
            "chronological_harness_sha256": hashlib.sha256(Path(chronological.__file__).read_bytes()).hexdigest(),
            "python_runtime": sys.version,
            "command": list(sys.argv),
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", default=",".join(map(str, SEEDS)))
    parser.add_argument("--failure-cap", type=int, default=8)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    seeds = tuple(int(value.strip()) for value in args.seeds.split(","))
    with tempfile.TemporaryDirectory(prefix="dd-b2-2f-surface-calibration-") as temp_root:
        result = run_b2_2f_study(
            seeds=seeds,
            failure_cap=args.failure_cap,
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
