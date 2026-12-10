"""Measure mixed skill-and-attribute Surface builds on authoritative sessions."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import statistics
import sys
import tempfile
from collections import Counter
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
ROOT_DIR = TOOL_DIR.parent
for path in (TOOL_DIR, ROOT_DIR / "src"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import b2_2e_surface_encounter_pressure as encounter_pressure
import b2_2f_surface_difficulty_calibration as calibration
import b2_chronological_campaign_audit as chronological
import b2_starting_viability_audit as viability


TOOL_PATH = Path(__file__).resolve()
BASELINE_SHA = calibration.BASELINE_SHA
MEASUREMENT_SOURCE_HEAD = calibration.MEASUREMENT_SOURCE_HEAD
BASE_CALIBRATION_ARCHIVE_SHA256 = (
    "07ADF6F81E7DF7CE2710158BDBA81DEB1F3679D44EBF0E5DF281FF7C1CC44CCD"
)
SEEDS = tuple(range(20261201, 20261213))
SURFACE_DAMAGE_PERCENT = 50
FAILURE_CAP_PER_ENCOUNTER = 8
MIXED_PROFILES = {
    "skill_balanced": {
        "growth_profile": "balanced",
        "description": "Buy eligible A01 and P01 skills, then alternate Constitution and the Drifter's role stat.",
    },
    "skill_tempered": {
        "growth_profile": "tempered",
        "description": "Buy eligible A01 and P01 skills, then follow the existing tempered stat cycle.",
    },
}
ROLE_OFFENSIVE_STATS = {
    "branoc": "strength",
    "azhvielle": "intelligence",
    "zhaivra": "dexterity",
    "joruun": "spirit",
}


def _scenario_id(drifter_id, profile_id, seed):
    return f"mixed50-{profile_id}-{drifter_id}-{seed}"


def run_mixed_case(
    drifter_id,
    profile_id,
    *,
    seed,
    storage_root,
    failure_cap=FAILURE_CAP_PER_ENCOUNTER,
):
    if drifter_id not in chronological.DRIFTER_IDS:
        raise ValueError(f"unknown starting Drifter: {drifter_id!r}")
    if profile_id not in MIXED_PROFILES:
        raise ValueError(f"unknown mixed advancement profile: {profile_id!r}")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    if isinstance(failure_cap, bool) or not isinstance(failure_cap, int) or failure_cap < 1:
        raise ValueError("failure cap must be a positive integer")

    growth_profile = MIXED_PROFILES[profile_id]["growth_profile"]
    strategy_id, target_policy, action_policy = encounter_pressure.CHARACTER_PLANS[drifter_id]
    scenario_id = _scenario_id(drifter_id, profile_id, seed)
    with calibration.resolved_surface_damage_scope(SURFACE_DAMAGE_PERCENT) as damage_evidence:
        trace = viability.run_surface_viability_scenario(
            drifter_id,
            strategy_id,
            seed=seed,
            growth_profile=growth_profile,
            advancement_policy="skills_first",
            target_policy=target_policy,
            action_policy=action_policy,
            surface_momentum_enabled=False,
            mana_cost_profile="current",
            surface_relic="none",
            surface_enemy_hp_percent=100,
            max_failures_per_encounter=failure_cap,
            storage_root=Path(storage_root) / scenario_id,
        )

    purchases = [
        event["skill_id"]
        for event in trace["progression_events"]
        if event["type"] == "skill_purchase"
    ]
    required_skills = {f"{drifter_id}_a01", f"{drifter_id}_p01"}
    stat_counts = Counter(
        event["stat"]
        for event in trace["progression_events"]
        if event["type"] == "stat_increase"
    )
    recruitment = trace["first_recruitment"]
    summary = {
        "scenario_id": scenario_id,
        "drifter_id": drifter_id,
        "profile_id": profile_id,
        "growth_profile": growth_profile,
        "advancement_policy": "skills_first",
        "strategy_id": strategy_id,
        "target_policy": target_policy,
        "action_policy": action_policy,
        "seed": seed,
        "surface_momentum_enabled": False,
        "surface_damage_percent": SURFACE_DAMAGE_PERCENT,
        "surface_enemy_hp_percent": 100,
        "mana_cost_profile": "current",
        "surface_relic": "none",
        "skill_purchase_ids": purchases,
        "stat_increases": dict(sorted(stat_counts.items())),
        "constitution_increases": stat_counts["constitution"],
        "role_offensive_stat": ROLE_OFFENSIVE_STATS[drifter_id],
        "role_offensive_stat_increases": stat_counts[ROLE_OFFENSIVE_STATS[drifter_id]],
        "mixed_investment_verified": (
            required_skills.issubset(purchases)
            and stat_counts["constitution"] > 0
            and stat_counts[ROLE_OFFENSIVE_STATS[drifter_id]] > 0
        ),
        "stop_reason": trace["stop_reason"],
        "hub_reached": trace["stop_reason"] == "hub_reached",
        "recruitment_offered": recruitment["offered"],
        "recruitment_cost": recruitment["cost"],
        "shared_gold_at_hub": recruitment["shared_gold"],
        "recruitment_affordable": recruitment["affordable"],
        "total_attempts": len(trace["battles"]),
        "total_defeats": sum(battle["winner"] == "enemy" for battle in trace["battles"]),
        "defeats_by_encounter": _defeats_by_encounter(trace),
        "max_defeats_per_encounter": max(_defeats_by_encounter(trace).values(), default=0),
        "retry_cap_reached": trace["stop_reason"].startswith("retry_cap:"),
        "end_level": trace["end"]["level"],
        "end_health": trace["end"]["health"],
        "end_mana": trace["end"]["mana"],
        "end_shared_gold": trace["end"]["shared_gold"],
        "damage_application_evidence": damage_evidence,
    }
    trace["measurement_case_id"] = scenario_id
    trace["followup_profile_id"] = profile_id
    trace["surface_damage_percent"] = SURFACE_DAMAGE_PERCENT
    trace["surface_momentum_enabled"] = False
    trace["surface_enemy_hp_percent"] = 100
    trace["mixed_investment_summary"] = {
        "skill_purchase_ids": purchases,
        "stat_increases": dict(sorted(stat_counts.items())),
        "verified": summary["mixed_investment_verified"],
    }
    return summary, trace


def _defeats_by_encounter(trace):
    defeats = Counter(
        battle["node_id"]
        for battle in trace["battles"]
        if battle["winner"] == "enemy"
    )
    return dict(sorted(defeats.items()))


def _aggregate(summaries, profile_id, drifter_id):
    cases = [
        row for row in summaries
        if row["profile_id"] == profile_id and row["drifter_id"] == drifter_id
    ]
    arrivals = [row for row in cases if row["recruitment_affordable"]]
    cap_cases = [row for row in cases if row["retry_cap_reached"]]
    stop_reasons = Counter(row["stop_reason"] for row in cases)
    return {
        "profile_id": profile_id,
        "drifter_id": drifter_id,
        "paired_seeds": len(cases),
        "affordable_first_recruitment_arrivals": len(arrivals),
        "arrival_rate": len(arrivals) / len(cases) if cases else 0,
        "arrival_seeds": [row["seed"] for row in arrivals],
        "median_total_defeats_among_arrivals": (
            statistics.median(row["total_defeats"] for row in arrivals)
            if arrivals else None
        ),
        "max_total_defeats_among_arrivals": (
            max(row["total_defeats"] for row in arrivals) if arrivals else None
        ),
        "max_defeats_per_encounter_among_arrivals": (
            max(row["max_defeats_per_encounter"] for row in arrivals)
            if arrivals else None
        ),
        "retry_cap_count": len(cap_cases),
        "stop_reasons": dict(sorted(stop_reasons.items())),
        "recruitment_costs": sorted({row["recruitment_cost"] for row in arrivals}),
        "shared_gold_at_hub": sorted({row["shared_gold_at_hub"] for row in arrivals}),
        "mixed_investment_cases": sum(row["mixed_investment_verified"] for row in cases),
    }


def run_mixed_advancement_study(
    *,
    seeds=SEEDS,
    failure_cap=FAILURE_CAP_PER_ENCOUNTER,
    storage_root,
):
    seeds = tuple(seeds)
    if len(seeds) <= 3:
        raise ValueError("follow-up requires more than the original three seeds")
    if len(set(seeds)) != len(seeds):
        raise ValueError("paired seeds must be unique")

    summaries = []
    traces = []
    for profile_id in MIXED_PROFILES:
        for drifter_id in chronological.DRIFTER_IDS:
            for seed in seeds:
                summary, trace = run_mixed_case(
                    drifter_id,
                    profile_id,
                    seed=seed,
                    storage_root=storage_root,
                    failure_cap=failure_cap,
                )
                summaries.append(summary)
                traces.append(trace)

    matrix = [
        _aggregate(summaries, profile_id, drifter_id)
        for profile_id in MIXED_PROFILES
        for drifter_id in chronological.DRIFTER_IDS
    ]
    return {
        "format": "dd-b2-2f-mixed-advancement-followup-v1",
        "qualified_gameplay_baseline_sha": BASELINE_SHA,
        "measurement_source_head": MEASUREMENT_SOURCE_HEAD,
        "base_calibration_archive_sha256": BASE_CALIBRATION_ARCHIVE_SHA256,
        "scope": "diagnostic-only mixed advancement under the provisional 50% Surface enemy-damage profile",
        "configuration": {
            "surface_enemy_resolved_damage_percent": SURFACE_DAMAGE_PERCENT,
            "surface_momentum": "disabled for both factions throughout the Surface",
            "surface_enemy_hp_percent": 100,
            "authored_enemy_compositions_hp_abilities_and_rewards": "unchanged",
            "drifter_attributes_and_mana_costs_at_new_game": "unchanged",
            "relic": "none",
            "advancement": "real A01/P01 skill purchases followed by established stat allocation cycles",
            "growth_profiles": MIXED_PROFILES,
        },
        "character_specific_strategies": {
            drifter_id: {
                "strategy_id": plan[0],
                "target_policy": plan[1],
                "action_policy": plan[2],
            }
            for drifter_id, plan in encounter_pressure.CHARACTER_PLANS.items()
        },
        "seeds": list(seeds),
        "failure_cap_per_encounter": failure_cap,
        "scenario_count": len(summaries),
        "recruitment_cost": 65,
        "surface_return_gold": 75,
        "matrix": matrix,
        "summary": summaries,
        "full_traces": traces,
        "metadata": {
            "measurement_tool_sha256": hashlib.sha256(TOOL_PATH.read_bytes()).hexdigest(),
            "mixed_policy_harness_sha256": hashlib.sha256(Path(viability.__file__).read_bytes()).hexdigest(),
            "damage_calibration_harness_sha256": hashlib.sha256(Path(calibration.__file__).read_bytes()).hexdigest(),
            "strategy_harness_sha256": hashlib.sha256(Path(encounter_pressure.__file__).read_bytes()).hexdigest(),
            "chronological_harness_sha256": hashlib.sha256(Path(chronological.__file__).read_bytes()).hexdigest(),
            "python_runtime": sys.version,
            "command": list(sys.argv),
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", default=",".join(map(str, SEEDS)))
    parser.add_argument("--failure-cap", type=int, default=FAILURE_CAP_PER_ENCOUNTER)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    seeds = tuple(int(value.strip()) for value in args.seeds.split(","))
    with tempfile.TemporaryDirectory(prefix="dd-b2-2f-mixed-followup-") as temp_root:
        result = run_mixed_advancement_study(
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
