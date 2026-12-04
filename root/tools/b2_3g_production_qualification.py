"""Qualify the authored B2.3G combat configuration on real runtime battles."""

from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
import tempfile

TOOL_DIR = Path(__file__).resolve().parent
ROOT_DIR = TOOL_DIR.parent
REPO_ROOT = ROOT_DIR.parent
SOURCE_ROOT = ROOT_DIR / "src"
for import_path in (TOOL_DIR, SOURCE_ROOT):
    if str(import_path) not in sys.path:
        sys.path.insert(0, str(import_path))

import b2_3e_diagnostic_integration as reference
import b2_starting_viability_audit as viability
from app.combat.battle import Battle


BASELINE_SHA = "9a01e984989e357610918d1a102e307f1818fdc6"
DRIFTER_IDS = ("branoc", "azhvielle", "zhaivra", "joruun")
SEEDS = tuple(range(20261201, 20261213))
REFERENCE_SEEDS = SEEDS[:3]
FAILURE_CAP_PER_ENCOUNTER = 8
REFERENCE_ARCHIVE = (
    REPO_ROOT / "docs/current/milestones/b2-3e-localized-surface-evaluation.json.gz"
)
OUTPUT_ARCHIVE = (
    REPO_ROOT / "docs/current/milestones/b2-3g-production-qualification.json.gz"
)
SOURCE_PATHS = (
    "root/tools/b2_3g_production_qualification.py",
    "root/tools/b2_starting_viability_audit.py",
    "root/tools/b2_3e_diagnostic_integration.py",
    "root/tools/b2_3c_mournglass_policy_reassessment.py",
    "root/tools/b2_2e_surface_encounter_pressure.py",
    "root/tools/micropython_probe.py",
    "root/tools/runtime_qualification_matrix.py",
    "root/src/app/content/route_spec.py",
    "root/src/app/content/routes/surface/route.py",
    "root/src/app/combat/damage_scaling.py",
    "root/src/app/combat/momentum.py",
    "root/src/app/combat/combat_state.py",
    "root/src/app/combat/battle.py",
    "root/src/app/combat/resolver.py",
    "root/src/app/combat/status_state.py",
    "root/src/app/game/overworld_session.py",
    "root/src/app/presentation/battle_models.py",
    "root/src/app/presentation/battle_presenter.py",
    "root/src/app/browser/projection.py",
    "root/src/app/ui/terminal_battle_ui.py",
    "root/web/python/dd_bridge.py",
    "root/web/play/js/pyd4_battle_renderer.js",
    "root/portability/micropython/_dataclass_fields.py",
    "root/tests/test_damage_scaling.py",
    "root/tests/test_combat_resolver.py",
    "root/tests/test_status_state.py",
    "root/tests/test_combat_state.py",
    "root/tests/test_overworld_session.py",
    "root/tests/test_runtime_battle.py",
    "root/tests/test_battle_presenter.py",
    "root/tests/test_battle_presentation_models.py",
    "root/tests/test_terminal_battle_ui.py",
    "root/tests/test_route_content.py",
    "root/tests/test_b2_3g_production_qualification.py",
    "root/tests/test_b2_3d_tactical_policy_reassessment.py",
    "root/tests/test_b2_momentum_mana_experiment.py",
    "root/tests/test_b2_chronological_campaign_audit.py",
    "root/tests/test_m10a_hardening.py",
    "root/tests/test_m10c_hardening.py",
    "root/tests/test_m10c_route_integration.py",
    "root/tests/test_m10e_player_growth.py",
    "root/tests/test_m11_cross_encounter.py",
    "root/tests/test_m11_save_continue.py",
    "root/tests/test_m11_session_ownership.py",
    "root/tests/test_m11_surface_routes.py",
    "root/tests/test_runtime_compatibility.py",
    "root/tests/test_runtime_overworld.py",
    "root/tests/test_runtime_qualification.py",
    "root/tests/test_typing_contract.py",
    "root/tests/test_micropython_route_probe_contract.py",
    "root/tests/test_runtime_qualification_matrix.py",
    "root/web/qualification/python/boot.py",
    "root/web_tests/browser_smoke.mjs",
    "root/web_tests/test_browser_site_build_contract.py",
    "root/web_tests/test_browser_smoke_contract.py",
    "root/web_tests/test_pyodide_route_contract.py",
)


class _NoDiagnosticOverlay:
    """Satisfy the historical runner protocol without modifying game state."""

    active = False
    removal_reason = None

    def attach(self, _player):
        return None

    def remove(self, reason):
        self.removal_reason = reason

    def report(self):
        return {"applied": False, "reason": "production authored configuration"}


class _ObservedBattle(Battle):
    """Capture the real Battle result before OverworldSession settles it."""

    def __init__(self, *args, **kwargs):
        self.qualification_completion = None
        super().__init__(*args, **kwargs)

    def submit(self, battle_input):
        view = super().submit(battle_input)
        if self.is_complete and self.qualification_completion is None:
            final_view = view if view is not None else self.current_view()
            self.qualification_completion = {
                "snapshot": viability._combat_snapshot(self),
                "events": [
                    viability._serialize_log(entry)
                    for entry in getattr(final_view, "log_entries", ())
                ],
            }
        return view


def _run_journey(drifter_id, seed, storage_root):
    strategy_id, target_policy, action_policy = reference.REFERENCE_PLANS[drifter_id]
    return viability._run_surface_viability_scenario(
        drifter_id,
        strategy_id,
        seed=seed,
        growth_profile="balanced",
        advancement_policy="skills_first",
        target_policy=target_policy,
        action_policy=action_policy,
        boss_composition="authored",
        surface_momentum_enabled=True,
        mana_cost_profile="current",
        surface_relic="none",
        surface_enemy_hp_percent=100,
        production_configuration=True,
        battle_class=_ObservedBattle,
        max_battle_attempts=100,
        max_failures_per_encounter=FAILURE_CAP_PER_ENCOUNTER,
        storage_root=storage_root,
        _relic_overlay=_NoDiagnosticOverlay(),
    )


def _equivalence_projection(scenario):
    return {
        "drifter_id": scenario["drifter_id"],
        "seed": scenario["seed"],
        "start": scenario["start"],
        "start_member": scenario["start_member"],
        "stop_reason": scenario["stop_reason"],
        "first_recruitment": scenario["first_recruitment"],
        "rests": scenario["rests"],
        "progression_events": scenario["progression_events"],
        "end": scenario["end"],
        "end_member": scenario["end_member"],
        "spell_usage": scenario["spell_usage"],
        "spell_costs_seen": scenario["spell_costs_seen"],
        "level_events": scenario["level_events"],
        "battles": [
            {
                key: battle.get(key)
                for key in (
                    "node_id",
                    "encounter_id",
                    "attempt",
                    "winner",
                    "driver_start",
                    "turns",
                    "momentum",
                    "battle_end",
                    "state_before",
                    "state_after",
                    "xp_delta",
                    "gold_delta",
                    "retry_restored_entry_resources",
                    "battle_end_capture",
                )
            }
            for battle in scenario["battles"]
        ],
    }


def _first_difference(expected, actual, path="$"):
    if type(expected) is not type(actual):
        return path
    if isinstance(expected, dict):
        if expected.keys() != actual.keys():
            return path + ".keys"
        for key in expected:
            difference = _first_difference(expected[key], actual[key], path + "." + key)
            if difference is not None:
                return difference
        return None
    if isinstance(expected, list):
        if len(expected) != len(actual):
            return path + ".length"
        for index, (left, right) in enumerate(zip(expected, actual)):
            difference = _first_difference(left, right, f"{path}[{index}]")
            if difference is not None:
                return difference
        return None
    return None if expected == actual else path


def _load_reference_scenarios():
    raw = gzip.decompress(REFERENCE_ARCHIVE.read_bytes())
    document = json.loads(raw.decode("utf-8"))
    expected_ids = [(drifter_id, seed) for drifter_id in DRIFTER_IDS for seed in REFERENCE_SEEDS]
    actual_ids = [(row["drifter_id"], row["seed"]) for row in document["scenarios"]]
    if actual_ids != expected_ids:
        raise ValueError("the preserved B2.3E archive does not contain the approved reference cohort")
    return document


def run_fixed_cohort(storage_root):
    storage_root = Path(storage_root)
    reference_document = _load_reference_scenarios()
    reference_by_id = {
        (row["drifter_id"], row["seed"]): row
        for row in reference_document["scenarios"]
    }
    scenarios = []
    equivalence = []

    with reference.qualified_reference_policy_scope() as policy_scope:
        for seed_group in (REFERENCE_SEEDS, SEEDS[3:]):
            for drifter_id in DRIFTER_IDS:
                for seed in seed_group:
                    scenario = _run_journey(drifter_id, seed, storage_root)
                    if seed in REFERENCE_SEEDS:
                        prior = reference_by_id[(drifter_id, seed)]
                        difference = _first_difference(
                            _equivalence_projection(prior),
                            _equivalence_projection(scenario),
                        )
                        configuration_matches = len(scenario["battles"]) == len(
                            prior["battles"]
                        )
                        if configuration_matches:
                            for battle, old_battle in zip(
                                scenario["battles"], prior["battles"]
                            ):
                                actual_start = battle["battle_start"]
                                historical_damage = old_battle[
                                    "diagnostic_damage"
                                ]["retained_percent"]
                                historical_momentum = (
                                    old_battle["battle_start"]["momentum_mode"]
                                    != "disabled"
                                )
                                if (
                                    battle["node_id"] != old_battle["node_id"]
                                    or actual_start["route_id"] != "surface"
                                    or actual_start[
                                        "enemy_damage_retained_percent"
                                    ]
                                    != historical_damage
                                    or actual_start["momentum_enabled"]
                                    is not historical_momentum
                                ):
                                    configuration_matches = False
                                    break
                        equivalence.append(
                            {
                                "drifter_id": drifter_id,
                                "seed": seed,
                                "gameplay_match": difference is None,
                                "configuration_match": configuration_matches,
                                "first_difference": difference,
                            }
                        )
                        if difference is not None or not configuration_matches:
                            return scenarios + [scenario], {
                                "passed": False,
                                "equivalence": equivalence,
                                "policy_scope": dict(policy_scope),
                            }
                    scenarios.append(scenario)
    policy_restored = policy_scope["restored"]

    return scenarios, {
        "passed": policy_restored and len(equivalence) == 12,
        "equivalence": equivalence,
        "policy_scope": dict(policy_scope),
    }


def _journey_summary(scenario):
    defeats = Counter(
        battle["node_id"] for battle in scenario["battles"] if battle["winner"] == "enemy"
    )
    end = scenario["end"]
    total_experience = sum(
        viability.xp_required_for_next_level(level)
        for level in range(1, end["level"])
    ) + end["xp_into_level"]
    return {
        "scenario_id": scenario["scenario_id"],
        "drifter_id": scenario["drifter_id"],
        "seed": scenario["seed"],
        "stop_reason": scenario["stop_reason"],
        "hub_arrived": scenario["stop_reason"] == "hub_reached",
        "encounter_attempts": len(scenario["battles"]),
        "encounter_defeats": dict(sorted(defeats.items())),
        "total_defeats": sum(defeats.values()),
        "maximum_defeats_one_encounter": max(defeats.values(), default=0),
        "surface_return_gold": scenario["first_recruitment"]["shared_gold"],
        "recruitment_cost": scenario["first_recruitment"]["cost"],
        "recruitment_affordable": scenario["first_recruitment"]["affordable"],
        "ending_hp": scenario["end"]["health"]["current"],
        "ending_mana": scenario["end"]["mana"]["current"],
        "gold_delta": scenario["end"]["shared_gold"] - scenario["start"]["shared_gold"],
        "ending_level": end["level"],
        "total_experience": total_experience,
    }


def _acceptance_summary(scenarios):
    journeys = [_journey_summary(scenario) for scenario in scenarios]
    by_drifter = []
    for drifter_id in DRIFTER_IDS:
        group = [row for row in journeys if row["drifter_id"] == drifter_id]
        by_drifter.append(
            {
                "drifter_id": drifter_id,
                "journeys": len(group),
                "hub_arrivals": sum(row["hub_arrived"] for row in group),
                "total_defeats": sum(row["total_defeats"] for row in group),
                "maximum_defeats_one_encounter": max(
                    (row["maximum_defeats_one_encounter"] for row in group),
                    default=0,
                ),
                "outcomes_by_seed": [
                    {
                        "seed": row["seed"],
                        "hub_arrived": row["hub_arrived"],
                        "defeats": row["total_defeats"],
                    }
                    for row in group
                ],
            }
        )
    checks = {
        "exactly_48_journeys": len(journeys) == 48,
        "12_arrivals_per_drifter": all(
            row["journeys"] == 12 and row["hub_arrivals"] == 12
            for row in by_drifter
        ),
        "no_eight_defeat_cap": all(
            row["maximum_defeats_one_encounter"] < FAILURE_CAP_PER_ENCOUNTER
            for row in journeys
        ),
        "no_encounter_over_three_defeats": all(
            row["maximum_defeats_one_encounter"] <= 3 for row in journeys
        ),
        "no_journey_over_five_defeats": all(row["total_defeats"] <= 5 for row in journeys),
        "75_gold_surface_return": all(row["surface_return_gold"] == 75 for row in journeys),
        "65_gold_recruitment_affordable": all(
            row["recruitment_cost"] == 65 and row["recruitment_affordable"]
            for row in journeys
        ),
    }
    return {
        "journey_count": len(journeys),
        "acceptance_passed": all(checks.values()),
        "checks": checks,
        "by_drifter": by_drifter,
        "journeys": journeys,
    }


def _source_fingerprints():
    return {
        path: hashlib.sha256((REPO_ROOT / path).read_bytes()).hexdigest().upper()
        for path in SOURCE_PATHS
    }


def build_archive_payload(scenarios, equivalence, policy_evidence):
    return {
        "format": "dd-b2-3g-production-qualification-v1",
        "baseline_sha": BASELINE_SHA,
        "reference_archive": {
            "path": "docs/current/milestones/b2-3e-localized-surface-evaluation.json.gz",
            "sha256": hashlib.sha256(REFERENCE_ARCHIVE.read_bytes()).hexdigest().upper(),
        },
        "methodology": {
            "drifters": list(DRIFTER_IDS),
            "seeds": list(SEEDS),
            "journey_count": 48,
            "first_twelve_equivalence_gated_before_remaining_seeds": True,
            "advancement": "balanced profile; skills-first via authoritative advancement service",
            "failure_cap_per_encounter": FAILURE_CAP_PER_ENCOUNTER,
            "enemy_hp_and_compositions": "authored, unchanged",
            "production_configuration_source": "authored RouteSpec sparse node overrides",
            "combat_driver": "qualified B2.3E reference decision policies; no diagnostic combat overlays",
            "production_components": [
                "OverworldSession",
                "Battle",
                "CombatState",
                "CombatResolver",
                "StatusState",
                "authored enemy and character content",
                "authoritative progression, inventory, save and settlement services",
            ],
            "battle_end_capture": "observer-only Battle subclass captures after the real Battle.submit and before session settlement",
        },
        "runtime": {
            "python": platform.python_version(),
            "implementation": platform.python_implementation(),
        },
        "reference_equivalence": {
            "passed": equivalence["passed"],
            "policy_scope": equivalence["policy_scope"],
            "journeys": equivalence["equivalence"],
        },
        "acceptance": _acceptance_summary(scenarios),
        "qualification": {},
        "source_sha256": _source_fingerprints(),
        "scenarios": scenarios,
    }


def write_deterministic_archive(payload, output_path):
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", filename="", mtime=0) as archive:
        archive.write(raw)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(buffer.getvalue())
    archived = json.loads(gzip.decompress(output_path.read_bytes()).decode("utf-8"))
    if archived["acceptance"] != _acceptance_summary(archived["scenarios"]):
        raise RuntimeError("archive aggregate does not match independently recomputed journeys")
    if len(archived["scenarios"]) != 48:
        raise RuntimeError("B2.3G archive must contain exactly 48 journeys")
    if archived["source_sha256"] != _source_fingerprints():
        raise RuntimeError("source fingerprints changed while writing qualification evidence")
    return {
        "path": str(output_path),
        "bytes": output_path.stat().st_size,
        "sha256": hashlib.sha256(output_path.read_bytes()).hexdigest().upper(),
        "scenario_count": len(archived["scenarios"]),
        "acceptance_passed": archived["acceptance"]["acceptance_passed"],
        "equivalence_passed": archived["reference_equivalence"]["passed"],
    }


def update_archive_qualification(archive_path, evidence_json):
    path = Path(archive_path)
    payload = json.loads(gzip.decompress(path.read_bytes()).decode("utf-8"))
    evidence = json.loads(evidence_json)
    if not isinstance(evidence, dict):
        raise TypeError("qualification evidence must be a JSON object")
    payload["qualification"] = evidence
    return write_deterministic_archive(payload, path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--storage-root", type=Path)
    parser.add_argument("--update-qualification", type=Path)
    parser.add_argument("--qualification-json")
    args = parser.parse_args(argv)
    if args.update_qualification is not None:
        if args.qualification_json is None:
            parser.error("--update-qualification requires --qualification-json")
        result = update_archive_qualification(
            args.update_qualification,
            args.qualification_json,
        )
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    if args.output is None:
        parser.error("--output is required when generating the cohort")
    if args.storage_root is None:
        with tempfile.TemporaryDirectory(prefix="dd-b2-3g-") as temporary:
            scenarios, equivalence = run_fixed_cohort(temporary)
    else:
        scenarios, equivalence = run_fixed_cohort(args.storage_root)
    if not equivalence["passed"]:
        print(
            json.dumps(
                {
                    "equivalence_passed": False,
                    "equivalence": equivalence,
                    "completed_journeys": [
                        {
                            "drifter_id": scenario["drifter_id"],
                            "seed": scenario["seed"],
                        }
                        for scenario in scenarios
                    ],
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 2
    payload = build_archive_payload(scenarios, equivalence, equivalence["policy_scope"])
    result = write_deterministic_archive(payload, args.output)
    print(json.dumps({**result, "summary": payload["acceptance"]}, indent=2, sort_keys=True))
    return 0 if equivalence["passed"] and payload["acceptance"]["acceptance_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
