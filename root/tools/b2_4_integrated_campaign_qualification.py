"""Run and independently verify the fixed B2.4 chronological campaign cohort."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile

TOOL_ROOT = Path(__file__).resolve().parent
ROOT_DIR = TOOL_ROOT.parent
REPO_ROOT = ROOT_DIR.parent
if str(TOOL_ROOT) not in sys.path:
    sys.path.insert(0, str(TOOL_ROOT))

from b2_chronological_campaign_audit import run_chronological_scenario
from b2_3e_diagnostic_integration import qualified_reference_policy_scope
from app.content.catalog import get_route_node_spec


QUALIFIED_B2_3G_SHA = "0508a2edf886be96f3714a4cb8a30e16837914a5"
STARTING_HEAD_SHA = "ee2edba5ce82175ef312d8a6bd25cd706288ecbf"
B2_3G_ARCHIVE = REPO_ROOT / "docs/current/milestones/b2-3g-production-qualification.json.gz"
B2_3G_ARCHIVE_SHA256 = "39b6f31849a8a351446b1f10258acfa52301c5c21d030a8de0e739accf8b9ca0"
BRANOC_TRACE_ARCHIVE = REPO_ROOT / "docs/current/milestones/b2-full-campaign-evidence.json.gz"
BRANOC_TRACE_SHA256 = "a14ee8830d00446349e9230f3ba93f0042e1b5e26f8d56d6d676cc5072f9a9f1"
OUTPUT_ARCHIVE = REPO_ROOT / "docs/current/milestones/b2-4-integrated-campaign-qualification.json.gz"
RUNTIME_PATHS = (
    "root/src",
    "root/portability/micropython",
    "root/web/python",
    "root/web/play/python",
    "root/web/play/js",
)
DIAGNOSTIC_PATHS = (
    "root/tools/b2_3e_diagnostic_integration.py",
    "root/tools/b2_3g_production_qualification.py",
    "root/tools/b2_chronological_campaign_audit.py",
    "root/tools/b2_4_integrated_campaign_qualification.py",
    "root/tools/b2_starting_viability_audit.py",
    "root/tests/test_b2_3g_production_qualification.py",
    "root/tests/test_b2_chronological_campaign_audit.py",
    "root/tests/test_b2_4_campaign_qualification.py",
)
SEED = 20261201
SURFACE_FAILURE_CAP = 8
SUBSEQUENT_FAILURE_CAP = 20
MAX_BATTLES_PER_ROUTE = 120
MAX_POST_SURFACE_OUTINGS = 8
EXPECTED_SURFACE_DAMAGE = {
    "surface_goblin_lord": 50,
}


def cohort_plan():
    partners = {
        "branoc": "azhvielle",
        "azhvielle": "zhaivra",
        "zhaivra": "joruun",
        "joruun": "branoc",
    }
    return [
        {
            "journey": chr(ord("A") + index),
            "drifter_id": drifter_id,
            "recruitment_partner_id": partners[drifter_id],
            "seed": SEED,
            "policy_id": "b2_3g_reference",
            "growth_profile": "balanced",
            "continue_after_hub": True,
            "exercise_extraction_replay": drifter_id == "branoc",
            "continue_through_floor_five": drifter_id == "branoc",
            "max_battle_attempts_per_route": MAX_BATTLES_PER_ROUTE,
            "subsequent_failed_attempts_per_encounter": SUBSEQUENT_FAILURE_CAP,
            "max_post_surface_outings": (
                MAX_POST_SURFACE_OUTINGS if drifter_id == "branoc" else 0
            ),
        }
        for index, drifter_id in enumerate(
            ("branoc", "azhvielle", "zhaivra", "joruun")
        )
    ]


def _git(*args):
    return subprocess.run(
        ["git", *args],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _sha256(content):
    return hashlib.sha256(content).hexdigest()


def _git_blob_id(content, object_format):
    digest = hashlib.new(object_format)
    digest.update(b"blob " + str(len(content)).encode("ascii") + b"\0")
    digest.update(content)
    return digest.hexdigest()


def _tracked_paths(revision, roots):
    if revision is None:
        raw = _git("ls-files", "--", *roots)
    else:
        raw = _git("ls-tree", "-r", "--name-only", revision, "--", *roots)
    return tuple(line for line in raw.splitlines() if line)


def runtime_fingerprints():
    current_paths = _tracked_paths(None, RUNTIME_PATHS)
    baseline_paths = _tracked_paths(QUALIFIED_B2_3G_SHA, RUNTIME_PATHS)
    current_untracked = _git(
        "ls-files", "--others", "--exclude-standard", "--", *RUNTIME_PATHS
    )
    object_format = _git("rev-parse", "--show-object-format")
    baseline_tree = _git(
        "ls-tree", "-r", "--full-tree", QUALIFIED_B2_3G_SHA, "--", *RUNTIME_PATHS
    )
    baseline_blobs = {}
    for line in baseline_tree.splitlines():
        metadata, path = line.split("\t", 1)
        baseline_blobs[path] = metadata.split()[2]
    records = []
    for path in sorted(set(current_paths) | set(baseline_paths)):
        working_path = REPO_ROOT / Path(path)
        current_content = working_path.read_bytes() if working_path.is_file() else None
        current_blob = (
            _git_blob_id(current_content, object_format)
            if current_content is not None else None
        )
        baseline_blob = baseline_blobs.get(path)
        same = current_blob is not None and current_blob == baseline_blob
        records.append({
            "path": path,
            "current_sha256": (
                _sha256(current_content) if current_content is not None else None
            ),
            "current_git_blob": current_blob,
            "qualified_b2_3g_git_blob": baseline_blob,
            "identical": same,
        })
    content_matches = (
        current_paths == baseline_paths
        and not current_untracked
        and all(item["identical"] for item in records)
    )
    return {
        "qualified_implementation_sha": QUALIFIED_B2_3G_SHA,
        "runtime_paths": list(RUNTIME_PATHS),
        "tracked_file_count": len(current_paths),
        "untracked_runtime_paths": [
            path for path in current_untracked.splitlines() if path
        ],
        "identical": content_matches,
        "files": records,
    }


def _load_gzip_json(path):
    with gzip.open(path, "rt", encoding="utf-8") as source:
        return json.load(source)


def verify_preflight():
    branch = _git("branch", "--show-current")
    if branch != "dungeon":
        raise RuntimeError(f"B2.4 must run on dungeon, found {branch!r}")
    starting_head = _git("rev-parse", "HEAD")
    if starting_head != STARTING_HEAD_SHA:
        raise RuntimeError(
            f"B2.4 starting HEAD changed: expected {STARTING_HEAD_SHA}, found {starting_head}"
        )

    b2_3g_bytes = B2_3G_ARCHIVE.read_bytes()
    b2_3g_digest = _sha256(b2_3g_bytes)
    if b2_3g_digest != B2_3G_ARCHIVE_SHA256:
        raise RuntimeError("B2.3G evidence archive digest does not match its accepted SHA-256")
    b2_3g = _load_gzip_json(B2_3G_ARCHIVE)
    scenarios = b2_3g.get("scenarios", [])
    equivalence = b2_3g.get("reference_equivalence", {}).get("journeys", [])
    if len(scenarios) != 48:
        raise RuntimeError(f"B2.3G archive scenario count changed: {len(scenarios)}")
    if len(equivalence) != 12 or not all(
        item.get("gameplay_match") and item.get("configuration_match")
        for item in equivalence
    ):
        raise RuntimeError("B2.3G twelve-journey equivalence evidence is incomplete")
    if not b2_3g.get("acceptance", {}).get("acceptance_passed"):
        raise RuntimeError("B2.3G accepted cohort marker is not present")
    if b2_3g.get("qualification", {}).get("implementation_sha") != QUALIFIED_B2_3G_SHA:
        raise RuntimeError("B2.3G archive implementation SHA differs from the accepted baseline")

    branoc_bytes = BRANOC_TRACE_ARCHIVE.read_bytes()
    branoc_digest = _sha256(branoc_bytes)
    if branoc_digest != BRANOC_TRACE_SHA256:
        raise RuntimeError("Preserved Branoc campaign trace digest changed")
    branoc_trace = _load_gzip_json(BRANOC_TRACE_ARCHIVE)
    if len(branoc_trace.get("scenarios", [])) != 1:
        raise RuntimeError("Preserved Branoc campaign trace is not a single journey")

    runtime = runtime_fingerprints()
    if not runtime["identical"]:
        changed = [item["path"] for item in runtime["files"] if not item["identical"]]
        raise RuntimeError(
            "Production runtime differs from qualified B2.3G: " + ", ".join(changed)
        )

    return {
        "branch": branch,
        "starting_head": starting_head,
        "qualified_b2_3g": {
            "implementation_sha": QUALIFIED_B2_3G_SHA,
            "archive_path": B2_3G_ARCHIVE.relative_to(REPO_ROOT).as_posix(),
            "archive_sha256": b2_3g_digest,
            "production_journeys": len(scenarios),
            "diagnostic_equivalence_journeys": len(equivalence),
            "equivalence_passed": True,
            "acceptance_passed": True,
            "hosted_ci": b2_3g["qualification"]["hosted_ci"],
            "rolling_export": b2_3g["qualification"]["rolling_export"],
        },
        "preserved_branoc_trace": {
            "path": BRANOC_TRACE_ARCHIVE.relative_to(REPO_ROOT).as_posix(),
            "sha256": branoc_digest,
            "journeys": len(branoc_trace["scenarios"]),
        },
        "production_runtime_equivalence": runtime,
    }


def _battle_rows(scenario):
    campaign = scenario.get("post_hub_campaign", {})
    rows = [("surface", row) for row in scenario.get("battle_attempts", [])]
    tutorial = campaign.get("tutorial")
    if tutorial and tutorial.get("winner"):
        rows.append(("tutorial", tutorial))
    floor_one = campaign.get("floor_one", {})
    extraction = floor_one.get("extraction_run")
    if extraction:
        rows.extend(("floor_one_extraction", row) for row in extraction["battle_attempts"])
    rows.extend(("floor_one", row) for row in floor_one.get("battle_attempts", []))
    later = campaign.get("later_floors", {})
    routes = later.get("routes", {})
    route_order = (
        "floor_two",
        "newcomer_floor_one_replay",
        "floor_three",
        "floor_four",
        "floor_five_approach",
        "floor_five_reunion",
    )
    route_rank = {route_id: index for index, route_id in enumerate(route_order)}
    for route_id in sorted(
        routes,
        key=lambda item: (route_rank.get(item, len(route_rank)), item),
    ):
        route = routes[route_id]
        rows.extend((route_id, row) for row in route.get("battle_attempts", []))
    return rows


def _surface_state_projection(state):
    fields = (
        "level",
        "xp_into_level",
        "growth_points",
        "stats",
        "health",
        "mana",
        "shared_gold",
        "shared_items",
        "carried_items",
        "advancement",
        "recruited_drifter_ids",
        "active_drifter_ids",
    )
    return {field: state.get(field) for field in fields}


def compare_surface_to_b2_3g(scenario, reference_scenario):
    drifter_id = scenario.get("drifter_id")
    if drifter_id is None:
        drifter_id = scenario.get("start", {}).get("drifter_id")
    if drifter_id is None:
        raise ValueError("surface scenario is missing its starting Drifter ID")
    reference_battles = reference_scenario.get("battles", [])
    current_battles = scenario.get("battle_attempts", [])
    differences = []
    if len(current_battles) != len(reference_battles):
        differences.append({
            "field": "battle_count",
            "reference": len(reference_battles),
            "current": len(current_battles),
        })
    for index, (reference, current) in enumerate(
        zip(reference_battles, current_battles)
    ):
        for field in ("node_id", "encounter_id", "attempt", "winner"):
            if reference.get(field) != current.get(field):
                differences.append({
                    "battle_index": index,
                    "field": field,
                    "reference": reference.get(field),
                    "current": current.get(field),
                })
        reference_config = reference.get("battle_start", {})
        expected_config = {
            "enemy_damage_retained_percent": current.get("battle_configuration", {}).get(
                "enemy_damage_retained_percent"
            ),
            "momentum_enabled": current.get("battle_configuration", {}).get(
                "momentum_enabled"
            ),
        }
        for field, current_value in expected_config.items():
            if reference_config.get(field) != current_value:
                differences.append({
                    "battle_index": index,
                    "field": f"configuration.{field}",
                    "reference": reference_config.get(field),
                    "current": current_value,
                })
        for field in ("before", "after"):
            ref_state = _surface_state_projection(reference.get(f"state_{field}", {}))
            cur_state = _surface_state_projection(current.get(field, {}))
            if ref_state != cur_state:
                differences.append({
                    "battle_index": index,
                    "field": f"state_{field}",
                    "reference": ref_state,
                    "current": cur_state,
                })
        reference_events = [
            event
            for turn in reference.get("turns", [])
            for event in turn.get("events", [])
        ]
        current_events = [
            event
            for step in current.get("action_trace", [])
            for event in step.get("new_events", [])
        ]
        if reference_events != current_events:
            mismatch = next(
                (
                    event_index
                    for event_index, pair in enumerate(zip(reference_events, current_events))
                    if pair[0] != pair[1]
                ),
                min(len(reference_events), len(current_events)),
            )
            differences.append({
                "battle_index": index,
                "field": "resolved_event_trace",
                "first_event_difference": mismatch,
                "reference_event_count": len(reference_events),
                "current_event_count": len(current_events),
                "reference_event": (
                    reference_events[mismatch]
                    if mismatch < len(reference_events) else None
                ),
                "current_event": (
                    current_events[mismatch]
                    if mismatch < len(current_events) else None
                ),
            })
    reference_end = _surface_state_projection(reference_scenario.get("end", {}))
    current_end = _surface_state_projection(scenario.get("end", {}))
    if reference_end != current_end:
        differences.append({
            "field": "surface_end_state",
            "reference": reference_end,
            "current": current_end,
        })
    return {
        "drifter_id": drifter_id,
        "seed": scenario["seed"],
        "reference_scenario_id": reference_scenario.get("scenario_id"),
        "reference_attempts": len(reference_battles),
        "current_attempts": len(current_battles),
        "identical_surface_outcomes_and_resolved_events": not differences,
        "differences": differences,
    }


def _final_state(scenario):
    campaign = scenario.get("post_hub_campaign", {})
    later = campaign.get("later_floors", {})
    if later.get("final_state") is not None:
        return later["final_state"]
    floor_one = campaign.get("floor_one", {})
    for checkpoint in (
        "post_equipment_reloaded_state",
        "post_clear_reloaded_state",
        "end",
    ):
        state = floor_one.get(checkpoint)
        if state is not None:
            return state
    return scenario.get("end", {})


def _numeric_delta(before, after):
    return (after or 0) - (before or 0)


def reconcile_resources(scenario):
    totals = {
        "shared_gold": 0,
        "shared_items": {},
        "carried_items": {},
        "expedition_energy": 0,
        "crafting_experience": 0,
        "by_input": {},
    }
    events = scenario.get("session_ledger", {}).get("events", [])
    for event in events:
        input_record = event.get("input", {})
        input_key = input_record.get("type", "unknown")
        fields_value = input_record.get("fields", {})
        if fields_value:
            input_key += ":" + json.dumps(fields_value, sort_keys=True, separators=(",", ":"))
        input_totals = totals["by_input"].setdefault(
            input_key,
            {"shared_gold": 0, "shared_items": {}, "carried_items": {}, "energy": 0},
        )
        for change in event.get("state_delta", []):
            path = change["path"]
            if not (
                path in {
                    "party.shared_gold",
                    "expedition.energy",
                    "party.crafting_experience",
                }
                or path.startswith("party.shared_items.")
                or path.startswith("party.carried_items.")
            ):
                continue
            delta = _numeric_delta(change.get("before"), change.get("after"))
            if path == "party.shared_gold":
                totals["shared_gold"] += delta
                input_totals["shared_gold"] += delta
            elif path.startswith("party.shared_items."):
                item_id = path.removeprefix("party.shared_items.")
                totals["shared_items"][item_id] = totals["shared_items"].get(item_id, 0) + delta
                input_totals["shared_items"][item_id] = input_totals["shared_items"].get(item_id, 0) + delta
            elif path.startswith("party.carried_items."):
                item_id = path.removeprefix("party.carried_items.")
                totals["carried_items"][item_id] = totals["carried_items"].get(item_id, 0) + delta
                input_totals["carried_items"][item_id] = input_totals["carried_items"].get(item_id, 0) + delta
            elif path == "expedition.energy":
                totals["expedition_energy"] += delta
                input_totals["energy"] += delta
            elif path == "party.crafting_experience":
                totals["crafting_experience"] += delta

    start = scenario.get("start", {})
    end = _final_state(scenario)
    expected_gold = _numeric_delta(start.get("shared_gold"), end.get("shared_gold"))
    expected_shared_items = {
        item_id: end.get("shared_items", {}).get(item_id, 0)
        - start.get("shared_items", {}).get(item_id, 0)
        for item_id in set(start.get("shared_items", {})) | set(end.get("shared_items", {}))
    }
    expected_carried_items = {
        item_id: end.get("carried_items", {}).get(item_id, 0)
        - start.get("carried_items", {}).get(item_id, 0)
        for item_id in set(start.get("carried_items", {})) | set(end.get("carried_items", {}))
    }
    actual_shared_items = {
        item_id: quantity
        for item_id, quantity in totals["shared_items"].items()
        if quantity
    }
    actual_carried_items = {
        item_id: quantity
        for item_id, quantity in totals["carried_items"].items()
        if quantity
    }
    expected_shared_items = {
        item_id: quantity for item_id, quantity in expected_shared_items.items() if quantity
    }
    expected_carried_items = {
        item_id: quantity for item_id, quantity in expected_carried_items.items() if quantity
    }
    totals["reconciled_to_final_state"] = (
        totals["shared_gold"] == expected_gold
        and actual_shared_items == expected_shared_items
        and actual_carried_items == expected_carried_items
    )
    totals["expected_net_from_endpoints"] = {
        "shared_gold": expected_gold,
        "shared_items": expected_shared_items,
        "carried_items": expected_carried_items,
    }
    totals["recorded_net_from_authoritative_session_inputs"] = {
        "shared_gold": totals["shared_gold"],
        "shared_items": actual_shared_items,
        "carried_items": actual_carried_items,
    }
    return totals


def _all_party_ids_from_battle(battle_row):
    trace = battle_row.get("action_trace", [])
    if not trace:
        return []
    return [member["drifter_id"] for member in trace[0]["combat_before"].get("party", [])]


def _route_active_pair(route):
    start = route.get("start") or route.get("start_state") or {}
    return list(start.get("active_drifter_ids", []))


def _newcomer_replay_summary(route):
    if not route:
        return None
    battles = route.get("battle_attempts", [])
    return {
        "stop_reason": route.get("stop_reason"),
        "battle_count": len(battles),
        "defeats": sum(battle.get("winner") == "enemy" for battle in battles),
        "prior_clear_reload_verified": route.get("prior_clear_reload_verified", False),
    }


def _boss_combatants(route):
    for row in route.get("battle_attempts", []):
        node = get_route_node_spec(row["node_id"])
        if node.kind.value == "boss":
            return _all_party_ids_from_battle(row)
    return []


def _config_matches(scope, row):
    config = row.get("battle_configuration") or {}
    route_id = scope
    expected_damage = 100
    expected_momentum = True
    if route_id == "surface":
        expected_damage = EXPECTED_SURFACE_DAMAGE.get(row.get("node_id"), 65)
        expected_momentum = False
    return config == {
        "enemy_damage_retained_percent": expected_damage,
        "momentum_enabled": expected_momentum,
    }


def summarize_cohort(scenarios, surface_comparisons):
    plans = {item["drifter_id"]: item for item in cohort_plan()}
    journey_results = []
    config_records = []
    reconciliations = []
    for scenario in scenarios:
        drifter_id = scenario["drifter_id"]
        plan = plans[drifter_id]
        campaign = scenario.get("post_hub_campaign", {})
        floor_one = campaign.get("floor_one", {})
        later = campaign.get("later_floors", {})
        surface_battles = scenario.get("battle_attempts", [])
        starter_recruitment = campaign.get("recruitment", {})
        tutorial = campaign.get("tutorial", {})
        successful = (
            scenario.get("stop_reason") == "hub_reached"
            and scenario.get("end", {}).get("shared_gold") == 75
            and starter_recruitment.get("selected_drifter_id") == plan["recruitment_partner_id"]
            and starter_recruitment.get("gold_spent") == 65
            and starter_recruitment.get("gold_after") == 10
            and tutorial.get("winner") == "player"
            and tutorial.get("completed") is True
            and len(tutorial.get("state_before_settlement", {}).get("active_drifter_ids", [])) == 2
            and floor_one.get("stop_reason") == "hub_reached"
            and floor_one.get("floor_one_cleared") is True
            and floor_one.get("post_clear_reload_status") == "loaded"
            and len(floor_one.get("start_state", {}).get("active_drifter_ids", [])) == 2
        )
        if plan["continue_through_floor_five"]:
            successful = (
                successful
                and bool(later.get("campaign_complete"))
                and later.get("final_reload_status") == "loaded"
                and later.get("final_state_matches_reload") is True
                and later.get("final_reloaded_clear_flags", {}).get("floor_five") is True
                and later.get("final_reloaded_clear_flags", {}).get("region_two_unlocked") is True
            )
        elif later:
            successful = False
        current_comparison = next(
            (
                item for item in surface_comparisons
                if item["drifter_id"] == drifter_id
            ),
            None,
        )
        successful = successful and bool(
            current_comparison
            and current_comparison["identical_surface_outcomes_and_resolved_events"]
        )
        reconciliation = reconcile_resources(scenario)
        reconciliations.append({"drifter_id": drifter_id, **reconciliation})
        successful = successful and reconciliation["reconciled_to_final_state"]
        for scope, row in _battle_rows(scenario):
            config_records.append({
                "drifter_id": drifter_id,
                "scope": scope,
                "node_id": row.get("node_id"),
                "encounter_id": row.get("encounter_id"),
                "attempt": row.get("attempt"),
                "configuration": row.get("battle_configuration"),
                "matches_expected": _config_matches(scope, row),
            })
        journey_results.append({
            "journey": plan["journey"],
            "drifter_id": drifter_id,
            "recruitment_partner_id": plan["recruitment_partner_id"],
            "surface_hub_reached": scenario.get("stop_reason") == "hub_reached",
            "surface_return_gold": scenario.get("end", {}).get("shared_gold"),
            "surface_defeats": sum(row.get("winner") == "enemy" for row in surface_battles),
            "first_recruitment_gold_spent": starter_recruitment.get("gold_spent"),
            "first_recruitment_gold_after": starter_recruitment.get("gold_after"),
            "tutorial_winner": tutorial.get("winner"),
            "tutorial_completed": tutorial.get("completed"),
            "tutorial_active_pair": tutorial.get("state_before_settlement", {}).get("active_drifter_ids"),
            "floor_one_stop_reason": floor_one.get("stop_reason"),
            "floor_one_cleared": floor_one.get("floor_one_cleared"),
            "floor_one_active_pair": floor_one.get("start_state", {}).get("active_drifter_ids"),
            "floor_one_reload_status": floor_one.get("post_clear_reload_status"),
            "newcomer_floor_one_replay": _newcomer_replay_summary(
                later.get("routes", {}).get("newcomer_floor_one_replay")
            ),
            "full_campaign_completed": later.get("campaign_complete", False),
            "final_state": _final_state(scenario),
            "resource_reconciliation_passed": reconciliation["reconciled_to_final_state"],
            "surface_reference_match": bool(
                current_comparison
                and current_comparison["identical_surface_outcomes_and_resolved_events"]
            ),
            "acceptance_passed": bool(successful),
        })

    branoc = next((item for item in scenarios if item["drifter_id"] == "branoc"), {})
    branoc_campaign = branoc.get("post_hub_campaign", {})
    floor_one = branoc_campaign.get("floor_one", {})
    later = branoc_campaign.get("later_floors", {})
    route_rows = later.get("routes", {})
    floor_one_outings = (
        (2 if floor_one.get("extraction_run") else 1)
        + len(floor_one.get("retry_outings", []))
    )
    outing_count = floor_one_outings + later.get("outing_count_after_surface", 0)
    deployment = {
        "surface": [branoc.get("drifter_id")],
        "tutorial": branoc_campaign.get("tutorial", {}).get(
            "state_before_settlement", {}
        ).get("active_drifter_ids", []),
        "floor_one": floor_one.get("start_state", {}).get("active_drifter_ids", []),
        "floor_two_active_pair": _route_active_pair(route_rows.get("floor_two", {})),
        "floor_two_temporary_helper": [
            event.get("temporary_helper")
            for event in route_rows.get("floor_two", {}).get("rest_events", [])
            if event.get("temporary_helper")
        ],
        "floor_two_boss_actual_combatants": _boss_combatants(
            route_rows.get("floor_two", {})
        ),
        "floor_three_boss_actual_combatants": _boss_combatants(
            route_rows.get("floor_three", {})
        ),
        "floor_four": _route_active_pair(route_rows.get("floor_four", {})),
        "floor_five_approach": _route_active_pair(
            route_rows.get("floor_five_approach", {})
        ),
        "floor_five_reunion_actual_combatants": next(
            (
                _all_party_ids_from_battle(row)
                for row in route_rows.get("floor_five_reunion", {}).get("battle_attempts", [])
            ),
            [],
        ),
    }
    config_passed = bool(config_records) and all(
        item["matches_expected"] for item in config_records
    )
    acceptance_passed = (
        len(scenarios) == 4
        and all(item["acceptance_passed"] for item in journey_results)
        and config_passed
        and outing_count == MAX_POST_SURFACE_OUTINGS
    )
    return {
        "journeys": journey_results,
        "all_battle_configurations_match": config_passed,
        "battle_configuration_count": len(config_records),
        "battle_configurations": config_records,
        "resource_reconciliations": reconciliations,
        "branoc_deployment_transitions": deployment,
        "branoc_post_surface_outings": outing_count,
        "branoc_post_surface_outing_limit": MAX_POST_SURFACE_OUTINGS,
        "all_acceptance_criteria_passed": acceptance_passed,
    }


def _qualification_source_fingerprints():
    paths = list(_tracked_paths(None, ("root/tools", "root/tests")))
    selected = set(DIAGNOSTIC_PATHS)
    records = []
    for path in sorted(selected.intersection(paths)):
        content = (REPO_ROOT / Path(path)).read_bytes()
        records.append({"path": path, "sha256": _sha256(content)})
    for path in sorted(selected.difference(paths)):
        content_path = REPO_ROOT / Path(path)
        if content_path.is_file():
            records.append({"path": path, "sha256": _sha256(content_path.read_bytes())})
    return records


def build_payload(scenarios, preflight, surface_comparisons):
    summary = summarize_cohort(scenarios, surface_comparisons)
    return {
        "format": "b2-4-integrated-campaign-qualification-v1",
        "baseline": {
            "production_implementation_sha": QUALIFIED_B2_3G_SHA,
            "starting_qualification_head": STARTING_HEAD_SHA,
            "seed": SEED,
        },
        "preflight": preflight,
        "cohort_plan": cohort_plan(),
        "fixed_bounds": {
            "surface_failed_attempts_per_encounter": SURFACE_FAILURE_CAP,
            "subsequent_failed_attempts_per_encounter": SUBSEQUENT_FAILURE_CAP,
            "maximum_battle_attempts_per_route": MAX_BATTLES_PER_ROUTE,
            "maximum_post_surface_outings": MAX_POST_SURFACE_OUTINGS,
            "outing_count_rationale": (
                "Journey A has one partial Floor I extraction, one Floor I replay, "
                "then six fixed route outings through the reunion; no discretionary grinding."
            ),
        },
        "production_configuration": {
            "ordinary_surface_enemy_damage_retained_percent": 65,
            "goblin_lord_enemy_damage_retained_percent": 50,
            "surface_momentum_enabled": False,
            "tutorial_and_floor_one_through_floor_five_damage_retained_percent": 100,
            "tutorial_and_floor_one_through_floor_five_momentum_enabled": True,
            "diagnostic_overlay_used": False,
        },
        "surface_reference_comparisons": surface_comparisons,
        "summary": summary,
        "scenarios": scenarios,
        "qualification": {
            "micro_python": {
                "status": "retained_by_runtime-equivalence",
                "executable": "MicroPython v1.29.0",
                "sha256": "6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA",
                "stable_profile_kib": 1488,
                "stable_profile_runs_passed": 3,
                "expected_limit_profile_kib": 1216,
                "expected_limit_runs_passed": 3,
                "semantic_parity": "PASS",
                "fresh_matrix_required": False,
            },
            "local": {"status": "pending"},
            "hosted_ci": {"status": "pending"},
            "rolling_export": {"status": "pending"},
        },
        "source_fingerprints": {
            "runtime": preflight["production_runtime_equivalence"]["files"],
            "diagnostic_tools_and_tests": _qualification_source_fingerprints(),
        },
        "scenario_count": len(scenarios),
    }


def write_archive(payload, path=OUTPUT_ARCHIVE):
    output = io.BytesIO()
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    with gzip.GzipFile(fileobj=output, mode="wb", filename="", mtime=0) as target:
        target.write(encoded)
    archive_bytes = output.getvalue()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(archive_bytes)
    return {"path": path, "size_bytes": len(archive_bytes), "sha256": _sha256(archive_bytes)}


def verify_archive(path=OUTPUT_ARCHIVE):
    path = Path(path)
    archive_bytes = path.read_bytes()
    payload = _load_gzip_json(path)
    if payload.get("format") != "b2-4-integrated-campaign-qualification-v1":
        raise ValueError("unexpected B2.4 evidence archive format")
    if payload.get("scenario_count") != 4 or len(payload.get("scenarios", [])) != 4:
        raise ValueError("B2.4 archive must contain exactly four chronological journeys")
    recomputed = summarize_cohort(
        payload["scenarios"],
        payload["surface_reference_comparisons"],
    )
    if recomputed != payload.get("summary"):
        raise ValueError("B2.4 archive aggregate does not match independently recomputed results")
    current_runtime = runtime_fingerprints()
    if current_runtime != payload["preflight"]["production_runtime_equivalence"]:
        raise ValueError("B2.4 runtime source fingerprints no longer match the archive")
    if payload["baseline"]["production_implementation_sha"] != QUALIFIED_B2_3G_SHA:
        raise ValueError("B2.4 archive references an unexpected production baseline")
    return {
        "payload": payload,
        "sha256": _sha256(archive_bytes),
        "size_bytes": len(archive_bytes),
        "recomputed_summary": recomputed,
    }


def update_qualification(path, qualification_updates):
    payload = _load_gzip_json(Path(path))
    payload["qualification"].update(qualification_updates)
    write_archive(payload, path)
    return verify_archive(path)


def run_cohort(storage_root=None):
    preflight = verify_preflight()
    reference_archive = _load_gzip_json(B2_3G_ARCHIVE)
    reference_scenarios = {
        (item["drifter_id"], item["seed"]): item
        for item in reference_archive["scenarios"]
    }
    plans = cohort_plan()
    temporary_storage = (
        None
        if storage_root is not None
        else tempfile.TemporaryDirectory(prefix="dd-b2-4-campaign-")
    )
    scenario_root = (
        Path(storage_root) if storage_root is not None else Path(temporary_storage.name)
    )
    scenarios = []
    comparisons = []
    try:
        with qualified_reference_policy_scope() as policy_scope:
            for plan in plans:
                print(
                    json.dumps({
                        "journey": plan["journey"],
                        "drifter_id": plan["drifter_id"],
                        "status": "started",
                    }, sort_keys=True),
                    flush=True,
                )
                scenario = run_chronological_scenario(
                    plan["drifter_id"],
                    seed=plan["seed"],
                    policy_id=plan["policy_id"],
                    recruitment_partner_id=plan["recruitment_partner_id"],
                    max_battle_attempts=plan["max_battle_attempts_per_route"],
                    max_failed_attempts_per_encounter=plan[
                        "subsequent_failed_attempts_per_encounter"
                    ],
                    growth_profile=plan["growth_profile"],
                    continue_after_hub=plan["continue_after_hub"],
                    exercise_extraction_replay=plan["exercise_extraction_replay"],
                    continue_through_floor_five=plan["continue_through_floor_five"],
                    storage_root=scenario_root,
                )
                scenario["journey"] = plan["journey"]
                scenario["maximum_post_surface_outings"] = plan[
                    "max_post_surface_outings"
                ]
                scenarios.append(scenario)
                reference_scenario = reference_scenarios[
                    (plan["drifter_id"], plan["seed"])
                ]
                comparisons.append(
                    compare_surface_to_b2_3g(scenario, reference_scenario)
                )
                print(
                    json.dumps({
                        "journey": plan["journey"],
                        "drifter_id": plan["drifter_id"],
                        "surface_stop": scenario.get("stop_reason"),
                        "recruitment": scenario.get("post_hub_campaign", {}).get("recruitment", {}).get("selected_drifter_id"),
                        "floor_one": scenario.get("post_hub_campaign", {}).get("floor_one", {}).get("stop_reason"),
                        "campaign_complete": scenario.get("post_hub_campaign", {}).get("later_floors", {}).get("campaign_complete", False),
                        "surface_reference_match": comparisons[-1]["identical_surface_outcomes_and_resolved_events"],
                    }, sort_keys=True),
                    flush=True,
                )
    finally:
        if temporary_storage is not None:
            temporary_storage.cleanup()
    if not policy_scope.get("restored"):
        raise RuntimeError("B2.3G reference policy adapters were not restored")
    payload = build_payload(scenarios, preflight, comparisons)
    payload["reference_policy_scope"] = policy_scope
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT_ARCHIVE)
    parser.add_argument("--storage-root", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args(argv)
    if args.verify:
        result = verify_archive(args.output)
    else:
        payload = run_cohort(args.storage_root)
        archive = write_archive(payload, args.output)
        result = {
            "archive": {
                "path": archive["path"].relative_to(REPO_ROOT).as_posix()
                if archive["path"].is_relative_to(REPO_ROOT)
                else str(archive["path"]),
                "size_bytes": archive["size_bytes"],
                "sha256": archive["sha256"],
            },
            "summary": payload["summary"],
        }
        verified = verify_archive(args.output)
        result["reopened_and_recomputed"] = {
            "scenario_count": len(verified["payload"]["scenarios"]),
            "sha256": verified["sha256"],
            "aggregate_matches": verified["recomputed_summary"] == payload["summary"],
            "production_runtime_identical": verified["payload"]["preflight"]["production_runtime_equivalence"]["identical"],
        }
    print(json.dumps(result, indent=2, sort_keys=True, default=str))
    if not args.verify and not result["summary"]["all_acceptance_criteria_passed"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
