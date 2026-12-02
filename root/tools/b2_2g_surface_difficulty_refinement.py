"""Run paired Surface difficulty measurements on authoritative New Game sessions."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import statistics
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
ROOT_DIR = TOOL_DIR.parent
for path in (TOOL_DIR, ROOT_DIR / "src"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import b2_2d_surface_sensitivity as sensitivity
import b2_2e_surface_encounter_pressure as encounter_pressure
import b2_2f_mixed_advancement_followup as mixed_advancement
import b2_2f_surface_difficulty_calibration as calibration
import b2_chronological_campaign_audit as chronological
import b2_starting_viability_audit as viability


TOOL_PATH = Path(__file__).resolve()
QUALIFIED_GAMEPLAY_BASELINE_SHA = "0ec9ac9dd971a8c8d9905073c544ecb7cdfb5ebf"
MEASUREMENT_SOURCE_HEAD = "b164a002620f52f71f789f260b23d6e30fe59f69"
MIXED_ADVANCEMENT_BASELINE_SHA256 = (
    "849D8DF358715F434CF55197394051F3D52298E6ECA37C90A194AC1CB01BA64C"
)
SEEDS = tuple(range(20261201, 20261213))
DAMAGE_PERCENTAGES = (75, 70, 65, 50)
AZH_EXPERIMENTAL_DAMAGE_PERCENTAGES = (75, 70, 65)
FAILURE_CAP_PER_ENCOUNTER = 8
ADVANCEMENT_POLICY = "skills_first"
GROWTH_PROFILE = "balanced"
CORE_GROUP = "core"
AZH_EXPERIMENTAL_GROUP = "azh_experimental"


def build_case_matrix(seeds=SEEDS):
    """Build the fixed paired matrix: 192 core runs and 36 Azhvielle runs."""
    seeds = tuple(seeds)
    if len(seeds) != 12:
        raise ValueError("B2.2G requires the same twelve paired seeds")
    if len(set(seeds)) != len(seeds):
        raise ValueError("paired seeds must be unique")
    if seeds != SEEDS:
        raise ValueError("B2.2G seed identities and order are fixed")

    cases = []
    for damage_percent in DAMAGE_PERCENTAGES:
        for drifter_id in chronological.DRIFTER_IDS:
            for seed in seeds:
                cases.append({
                    "case_group": CORE_GROUP,
                    "damage_percent": damage_percent,
                    "drifter_id": drifter_id,
                    "seed": seed,
                    "mana_cost_profile": "current",
                })
    for damage_percent in AZH_EXPERIMENTAL_DAMAGE_PERCENTAGES:
        for seed in seeds:
            cases.append({
                "case_group": AZH_EXPERIMENTAL_GROUP,
                "damage_percent": damage_percent,
                "drifter_id": "azhvielle",
                "seed": seed,
                "mana_cost_profile": "experimental",
            })
    return cases


def _case_id(case_group, damage_percent, drifter_id, mana_cost_profile, seed):
    return (
        f"b2-2g-{case_group}-d{damage_percent}-{drifter_id}-"
        f"mana-{mana_cost_profile}-{seed}"
    )


def _defeats_by_encounter(trace):
    return dict(sorted(Counter(
        battle["node_id"]
        for battle in trace["battles"]
        if battle["winner"] == "enemy"
    ).items()))


def _battle_pressure(trace):
    return [
        {
            **sensitivity._combat_metrics(battle),
            "encounter_id": battle["encounter_id"],
            "enemy_labels": list(battle["battle_start"].get("enemy_labels", ())),
            "enemy_archetypes": [
                enemy["archetype_id"]
                for enemy in battle["battle_start"]["enemies"]
            ],
        }
        for battle in trace["battles"]
    ]


def run_case(
    drifter_id,
    *,
    damage_percent,
    seed,
    mana_cost_profile="current",
    storage_root,
    failure_cap=FAILURE_CAP_PER_ENCOUNTER,
):
    if drifter_id not in chronological.DRIFTER_IDS:
        raise ValueError(f"unknown starting Drifter: {drifter_id!r}")
    if damage_percent not in DAMAGE_PERCENTAGES:
        raise ValueError("damage percent must be one of the approved B2.2G settings")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    if isinstance(failure_cap, bool) or not isinstance(failure_cap, int) or failure_cap < 1:
        raise ValueError("failure cap must be a positive integer")
    if mana_cost_profile not in {"current", "experimental"}:
        raise ValueError("unknown Mana cost profile")
    if mana_cost_profile == "experimental" and (
        drifter_id != "azhvielle"
        or damage_percent not in AZH_EXPERIMENTAL_DAMAGE_PERCENTAGES
    ):
        raise ValueError("experimental Mana costs are scoped to Azhvielle at 75/70/65%")

    strategy_id, target_policy, action_policy = encounter_pressure.CHARACTER_PLANS[drifter_id]
    case_group = (
        AZH_EXPERIMENTAL_GROUP
        if mana_cost_profile == "experimental"
        else CORE_GROUP
    )
    case_id = _case_id(
        case_group,
        damage_percent,
        drifter_id,
        mana_cost_profile,
        seed,
    )
    with calibration.resolved_surface_damage_scope(damage_percent) as damage_evidence:
        trace = viability.run_surface_viability_scenario(
            drifter_id,
            strategy_id,
            seed=seed,
            growth_profile=GROWTH_PROFILE,
            advancement_policy=ADVANCEMENT_POLICY,
            target_policy=target_policy,
            action_policy=action_policy,
            surface_momentum_enabled=False,
            mana_cost_profile=mana_cost_profile,
            surface_relic="none",
            surface_enemy_hp_percent=100,
            max_failures_per_encounter=failure_cap,
            storage_root=Path(storage_root) / case_id,
        )

    battles = _battle_pressure(trace)
    defeat_counts = _defeats_by_encounter(trace)
    recruitment = trace["first_recruitment"]
    attempts_by_encounter = Counter(battle["node_id"] for battle in trace["battles"])
    healing_actions = sum(battle["healing_actions"] for battle in battles)
    enemy_phases = sum(battle["enemy_action_phases"] for battle in battles)
    damage_received = sum(battle["damage_received"] for battle in battles)
    purchases = [
        event["skill_id"]
        for event in trace["progression_events"]
        if event["type"] == "skill_purchase"
    ]
    role_stats = {
        "branoc": "strength",
        "azhvielle": "intelligence",
        "zhaivra": "dexterity",
        "joruun": "spirit",
    }
    stat_increases = Counter(
        event["stat"]
        for event in trace["progression_events"]
        if event["type"] == "stat_increase"
    )
    summary = {
        "case_id": case_id,
        "case_group": case_group,
        "drifter_id": drifter_id,
        "seed": seed,
        "surface_damage_percent": damage_percent,
        "surface_momentum_enabled": False,
        "surface_enemy_hp_percent": 100,
        "mana_cost_profile": mana_cost_profile,
        "advancement_policy": ADVANCEMENT_POLICY,
        "growth_profile": GROWTH_PROFILE,
        "strategy_id": strategy_id,
        "target_policy": target_policy,
        "action_policy": action_policy,
        "skill_purchase_ids": purchases,
        "stat_increases": dict(sorted(stat_increases.items())),
        "mixed_investment_verified": (
            {f"{drifter_id}_a01", f"{drifter_id}_p01"}.issubset(purchases)
            and stat_increases["constitution"] > 0
            and stat_increases[role_stats[drifter_id]] > 0
        ),
        "stop_reason": trace["stop_reason"],
        "hub_access": trace["stop_reason"] == "hub_reached",
        "first_recruitment_offered": recruitment["offered"],
        "recruitment_cost": recruitment["cost"],
        "recruitment_affordable": recruitment["affordable"],
        "gold_at_hub": recruitment["shared_gold"],
        "total_battle_attempts": len(trace["battles"]),
        "total_defeats": sum(defeat_counts.values()),
        "defeats_by_encounter": defeat_counts,
        "attempts_by_encounter": dict(sorted(attempts_by_encounter.items())),
        "retry_cap_reached": trace["stop_reason"].startswith("retry_cap:"),
        "ending_hp": trace["end"]["health"],
        "ending_mana": trace["end"]["mana"],
        "rest_count": len(trace["rests"]),
        "healing_actions": healing_actions,
        "healing_actions_per_battle": (
            healing_actions / len(battles) if battles else 0
        ),
        "healing_amount": sum(battle["healing_amount"] for battle in battles),
        "enemy_action_phases": enemy_phases,
        "enemy_damage_received": damage_received,
        "damage_per_enemy_action_phase": (
            damage_received / enemy_phases if enemy_phases else 0
        ),
        "encounter_pressure": _aggregate_encounters(battles),
        "spell_usage": trace["spell_usage"],
        "spell_costs_seen": trace["spell_costs_seen"],
        "damage_application_evidence": damage_evidence,
        "battle_pressure": battles,
    }
    trace["measurement_case_id"] = case_id
    trace["case_group"] = case_group
    trace["surface_damage_percent"] = damage_percent
    trace["surface_momentum_enabled"] = False
    trace["mana_cost_profile"] = mana_cost_profile
    return summary, trace


def _mean_non_null(values):
    values = [value for value in values if value is not None]
    return statistics.mean(values) if values else None


def _resource_range(rows, key):
    values = [row[key]["current"] for row in rows]
    maxima = [row[key]["maximum"] for row in rows]
    return {
        "median_current": statistics.median(values) if values else None,
        "minimum_current": min(values) if values else None,
        "maximum_current": max(values) if values else None,
        "median_maximum": statistics.median(maxima) if maxima else None,
    }


def _aggregate_group(summaries, *, case_group, damage_percent, drifter_id):
    cases = [
        row for row in summaries
        if row["case_group"] == case_group
        and row["surface_damage_percent"] == damage_percent
        and row["drifter_id"] == drifter_id
    ]
    arrivals = [row for row in cases if row["hub_access"]]
    affordable = [row for row in arrivals if row["recruitment_affordable"]]
    battles = [battle for row in cases for battle in row["battle_pressure"]]
    total_battles = sum(row["total_battle_attempts"] for row in cases)
    total_healing = sum(row["healing_actions"] for row in cases)
    phases = sum(row["enemy_action_phases"] for row in cases)
    incoming = sum(row["enemy_damage_received"] for row in cases)
    return {
        "case_group": case_group,
        "surface_damage_percent": damage_percent,
        "drifter_id": drifter_id,
        "paired_seeds": len(cases),
        "hub_access_count": len(arrivals),
        "affordable_recruitment_count": len(affordable),
        "hub_access_seeds": [row["seed"] for row in arrivals],
        "total_defeats": sum(row["total_defeats"] for row in cases),
        "median_defeats_per_seed": (
            statistics.median(row["total_defeats"] for row in cases)
            if cases else None
        ),
        "max_defeats_per_seed": max((row["total_defeats"] for row in cases), default=None),
        "retry_cap_cases": sum(row["retry_cap_reached"] for row in cases),
        "median_ending_hp_at_hub": _resource_range(arrivals, "ending_hp"),
        "median_ending_mana_at_hub": _resource_range(arrivals, "ending_mana"),
        "healing_actions_total": total_healing,
        "healing_actions_per_seed": total_healing / len(cases) if cases else 0,
        "healing_actions_per_battle": total_healing / total_battles if total_battles else 0,
        "healing_seeds": sum(row["healing_actions"] > 0 for row in cases),
        "healing_amount_total": sum(row["healing_amount"] for row in cases),
        "rest_events_total": sum(row["rest_count"] for row in cases),
        "enemy_action_phases": phases,
        "enemy_damage_received": incoming,
        "damage_per_enemy_action_phase": incoming / phases if phases else 0,
        "encounter_pressure": _aggregate_encounters(battles),
        "spell_casts": _sum_spell_metric(cases, "casts"),
        "spell_mana_spent": _sum_spell_metric(cases, "mana_spent"),
    }


def _aggregate_encounters(battles):
    groups = defaultdict(list)
    for battle in battles:
        groups[battle["node_id"]].append(battle)
    return {
        node_id: {
            "attempts": len(rows),
            "defeats": sum(row["winner"] == "enemy" for row in rows),
            "victories": sum(row["winner"] == "player" for row in rows),
            "damage_received": sum(row["damage_received"] for row in rows),
            "enemy_action_phases": sum(row["enemy_action_phases"] for row in rows),
            "damage_per_enemy_action_phase": (
                sum(row["damage_received"] for row in rows)
                / max(1, sum(row["enemy_action_phases"] for row in rows))
            ),
            "healing_actions": sum(row["healing_actions"] for row in rows),
            "mean_actions_to_first_enemy_defeat": _mean_non_null(
                row["actions_to_first_enemy_defeat"] for row in rows
            ),
        }
        for node_id, rows in sorted(groups.items())
    }


def _sum_spell_metric(cases, metric):
    totals = Counter()
    for case in cases:
        for spell, outcome in case["spell_usage"].items():
            totals[spell] += outcome[metric]
    return dict(sorted(totals.items()))


def _azh_cost_comparisons(summaries):
    by_key = {
        (row["case_group"], row["surface_damage_percent"], row["seed"]): row
        for row in summaries
        if row["drifter_id"] == "azhvielle"
    }
    comparisons = []
    for damage_percent in AZH_EXPERIMENTAL_DAMAGE_PERCENTAGES:
        for seed in SEEDS:
            current = by_key[(CORE_GROUP, damage_percent, seed)]
            experimental = by_key[(AZH_EXPERIMENTAL_GROUP, damage_percent, seed)]
            comparisons.append({
                "surface_damage_percent": damage_percent,
                "seed": seed,
                "current_hub_access": current["hub_access"],
                "experimental_hub_access": experimental["hub_access"],
                "current_affordable_recruitment": current["recruitment_affordable"],
                "experimental_affordable_recruitment": experimental["recruitment_affordable"],
                "current_defeats": current["total_defeats"],
                "experimental_defeats": experimental["total_defeats"],
                "defeat_delta_experimental_minus_current": (
                    experimental["total_defeats"] - current["total_defeats"]
                ),
                "current_ending_hp": current["ending_hp"],
                "experimental_ending_hp": experimental["ending_hp"],
                "current_ending_mana": current["ending_mana"],
                "experimental_ending_mana": experimental["ending_mana"],
                "current_healing_actions": current["healing_actions"],
                "experimental_healing_actions": experimental["healing_actions"],
                "current_spell_usage": current["spell_usage"],
                "experimental_spell_usage": experimental["spell_usage"],
                "experimental_spell_costs_seen": experimental["spell_costs_seen"],
            })
    return comparisons


def run_study(*, storage_root, seeds=SEEDS, failure_cap=FAILURE_CAP_PER_ENCOUNTER):
    cases = build_case_matrix(seeds)
    if isinstance(failure_cap, bool) or not isinstance(failure_cap, int) or failure_cap < 1:
        raise ValueError("failure cap must be a positive integer")

    summaries = []
    traces = []
    for case in cases:
        summary, trace = run_case(
            case["drifter_id"],
            damage_percent=case["damage_percent"],
            seed=case["seed"],
            mana_cost_profile=case["mana_cost_profile"],
            storage_root=storage_root,
            failure_cap=failure_cap,
        )
        summary["case_group"] = case["case_group"]
        trace["case_group"] = case["case_group"]
        summaries.append(summary)
        traces.append(trace)

    aggregate_rows = [
        _aggregate_group(
            summaries,
            case_group=group,
            damage_percent=damage_percent,
            drifter_id=drifter_id,
        )
        for group, percentages, drifters in (
            (CORE_GROUP, DAMAGE_PERCENTAGES, chronological.DRIFTER_IDS),
            (AZH_EXPERIMENTAL_GROUP, AZH_EXPERIMENTAL_DAMAGE_PERCENTAGES, ("azhvielle",)),
        )
        for damage_percent in percentages
        for drifter_id in drifters
    ]
    return {
        "format": "dd-b2-2g-surface-difficulty-refinement-v1",
        "qualified_gameplay_baseline_sha": QUALIFIED_GAMEPLAY_BASELINE_SHA,
        "measurement_source_head": MEASUREMENT_SOURCE_HEAD,
        "b2_2f_mixed_advancement_archive_sha256": MIXED_ADVANCEMENT_BASELINE_SHA256,
        "scope": "diagnostic-only paired Surface damage comparison and Azhvielle Mana-cost sensitivity",
        "configuration": {
            "enemy_resolved_damage_percent": list(DAMAGE_PERCENTAGES),
            "azhvielles_experimental_mana_cost_damage_percent": list(AZH_EXPERIMENTAL_DAMAGE_PERCENTAGES),
            "surface_momentum": "disabled for both factions throughout Surface runs",
            "advancement": "buy eligible A01/P01 through the existing session, then use the balanced Constitution/role-stat allocation cycle",
            "growth_profile": GROWTH_PROFILE,
            "surface_enemy_hp_percent": 100,
            "authored_compositions_rewards_attributes_and_dungeon_mechanics": "unchanged",
            "relic": "none",
            "defeat_cap_per_encounter": failure_cap,
            "experimental_azh_mana_costs": dict(viability.AZHVIELLE_EXPERIMENTAL_MANA_COSTS),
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
        "scenario_count": len(summaries),
        "core_scenario_count": sum(row["case_group"] == CORE_GROUP for row in summaries),
        "azh_experimental_scenario_count": sum(
            row["case_group"] == AZH_EXPERIMENTAL_GROUP for row in summaries
        ),
        "matrix": aggregate_rows,
        "azh_experimental_paired_comparisons": _azh_cost_comparisons(summaries),
        "summary": summaries,
        "full_traces": traces,
        "metadata": {
            "measurement_tool_sha256": hashlib.sha256(TOOL_PATH.read_bytes()).hexdigest(),
            "mixed_advancement_harness_sha256": hashlib.sha256(
                Path(mixed_advancement.__file__).read_bytes()
            ).hexdigest(),
            "combat_pressure_harness_sha256": hashlib.sha256(
                Path(sensitivity.__file__).read_bytes()
            ).hexdigest(),
            "strategy_harness_sha256": hashlib.sha256(
                Path(encounter_pressure.__file__).read_bytes()
            ).hexdigest(),
            "chronological_harness_sha256": hashlib.sha256(
                Path(chronological.__file__).read_bytes()
            ).hexdigest(),
            "authoritative_gameplay_harness_sha256": hashlib.sha256(
                Path(viability.__file__).read_bytes()
            ).hexdigest(),
            "damage_scope_harness_sha256": hashlib.sha256(
                Path(calibration.__file__).read_bytes()
            ).hexdigest(),
            "python_runtime": sys.version,
            "command": list(sys.argv),
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory(prefix="dd-b2-2g-difficulty-") as temp_root:
        result = run_study(storage_root=temp_root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("wb") as raw_output:
        with gzip.GzipFile(fileobj=raw_output, mode="wb", compresslevel=9, mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8") as stream:
                json.dump(result, stream, indent=2, sort_keys=True)
                stream.write("\n")


if __name__ == "__main__":
    main()
