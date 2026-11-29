"""Create and validate read-only campaign balance captures.

This tool records observed playthrough data. It does not run or modify gameplay.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys


SCHEMA_VERSION = 1
OUTCOME_STATUSES = {"completed", "extracted", "defeated", "incomplete"}
CLIENTS = {"terminal", "browser", "other"}


def measurement_template():
    state = {
        "region_id": "",
        "floor_id": "",
        "active_drifter_ids": [],
        "roster": [],
        "shared_gold": None,
        "secured_items": {},
        "carried_supplies": {},
        "unsecured_items": {},
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "record_id": "",
        "source": {"branch": "", "commit_sha": "", "runtime": ""},
        "scenario": {
            "scenario_id": "",
            "client": "",
            "random_seed": None,
            "random_seed_note": "",
        },
        "started_at_utc": "",
        "initial_state": state,
        "actions": [],
        "checkpoints": [],
        "final_state": state,
        "outcome": {
            "status": "",
            "duration_seconds": None,
            "secured_base_xp": None,
            "gold_earned": None,
            "gold_spent": None,
            "items_gained": {},
            "items_spent": {},
            "items_lost": {},
        },
    }


def _is_nonnegative_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_positive_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _nonempty_string(value):
    return isinstance(value, str) and bool(value.strip())


def _validate_item_map(value, label, errors):
    if not isinstance(value, dict):
        errors.append(f"{label} must be an object of item quantities")
        return
    for item_id, quantity in value.items():
        if not _nonempty_string(item_id):
            errors.append(f"{label} item IDs must be nonempty strings")
        if not _is_positive_int(quantity):
            errors.append(f"{label} quantities must be positive integers")


def _validate_state(state, label, errors):
    if not isinstance(state, dict):
        errors.append(f"{label} must be an object")
        return
    for key in ("region_id", "floor_id"):
        if not _nonempty_string(state.get(key)):
            errors.append(f"{label}.{key} must be a nonempty string")
    active = state.get("active_drifter_ids")
    roster = state.get("roster")
    if not isinstance(active, list) or len(active) not in (2, 4):
        errors.append(f"{label}.active_drifter_ids must contain two or four IDs")
        active_ids = []
    else:
        active_ids = [item for item in active if _nonempty_string(item)]
        if len(active_ids) != len(active) or len(set(active_ids)) != len(active_ids):
            errors.append(f"{label}.active_drifter_ids must contain unique nonempty IDs")
    if not isinstance(roster, list) or not roster:
        errors.append(f"{label}.roster must be a nonempty list")
        roster = []
    roster_ids = []
    for index, member in enumerate(roster):
        member_label = f"{label}.roster[{index}]"
        if not isinstance(member, dict):
            errors.append(f"{member_label} must be an object")
            continue
        drifter_id = member.get("drifter_id")
        if not _nonempty_string(drifter_id):
            errors.append(f"{member_label}.drifter_id must be a nonempty string")
        else:
            roster_ids.append(drifter_id)
        if not _is_positive_int(member.get("level")):
            errors.append(f"{member_label}.level must be a positive integer")
        for key in ("xp", "growth_points"):
            if not _is_nonnegative_int(member.get(key)):
                errors.append(f"{member_label}.{key} must be a nonnegative integer")
        equipment = member.get("equipment_instance_ids")
        if not isinstance(equipment, list) or any(
            not _nonempty_string(item_id) for item_id in equipment
        ):
            errors.append(f"{member_label}.equipment_instance_ids must be string IDs")
    if len(roster_ids) != len(set(roster_ids)):
        errors.append(f"{label}.roster Drifter IDs must be unique")
    if active_ids and not set(active_ids).issubset(set(roster_ids)):
        errors.append(f"{label}.active_drifter_ids must belong to the roster")
    if not _is_nonnegative_int(state.get("shared_gold")):
        errors.append(f"{label}.shared_gold must be a nonnegative integer")
    for key in ("secured_items", "carried_supplies", "unsecured_items"):
        _validate_item_map(state.get(key), f"{label}.{key}", errors)


def validate_measurement(record):
    errors = []
    if not isinstance(record, dict):
        return ("measurement must be a JSON object",)
    version = record.get("schema_version")
    if version != SCHEMA_VERSION or isinstance(version, bool):
        errors.append(f"schema_version must be {SCHEMA_VERSION}")
    if not _nonempty_string(record.get("record_id")):
        errors.append("record_id must be a nonempty string")

    source = record.get("source")
    if not isinstance(source, dict):
        errors.append("source must contain branch, commit_sha, and runtime")
    else:
        for key in ("branch", "runtime"):
            if not _nonempty_string(source.get(key)):
                errors.append(f"source.{key} must be a nonempty string")
        if not isinstance(source.get("commit_sha"), str) or not re.fullmatch(
            r"(?:[0-9a-f]{40}|[0-9a-f]{64})", source["commit_sha"]
        ):
            errors.append("source.commit_sha must be a full lowercase Git SHA")

    scenario = record.get("scenario")
    if not isinstance(scenario, dict):
        errors.append("scenario must contain scenario_id, client, and random_seed")
    else:
        if not _nonempty_string(scenario.get("scenario_id")):
            errors.append("scenario.scenario_id must be a nonempty string")
        client = scenario.get("client")
        if not isinstance(client, str) or client not in CLIENTS:
            errors.append("scenario.client must be terminal, browser, or other")
        seed = scenario.get("random_seed")
        if seed is not None and not _is_nonnegative_int(seed):
            errors.append("scenario.random_seed must be a nonnegative integer or null")
        if seed is None and not _nonempty_string(scenario.get("random_seed_note")):
            errors.append("scenario.random_seed_note is required when the seed is unknown")

    started = record.get("started_at_utc")
    try:
        timestamp = datetime.fromisoformat(started.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        timestamp = None
    if timestamp is None or timestamp.tzinfo is None or timestamp.utcoffset() != timezone.utc.utcoffset(timestamp):
        errors.append("started_at_utc must be an ISO-8601 UTC timestamp")

    _validate_state(record.get("initial_state"), "initial_state", errors)
    _validate_state(record.get("final_state"), "final_state", errors)

    actions = record.get("actions")
    action_times = []
    if not isinstance(actions, list):
        errors.append("actions must be a list")
    else:
        for index, action in enumerate(actions, start=1):
            label = f"actions[{index - 1}]"
            if not isinstance(action, dict):
                errors.append(f"{label} must be an object")
                continue
            if action.get("sequence") != index or isinstance(action.get("sequence"), bool):
                errors.append(f"{label}.sequence must be {index}")
            elapsed = action.get("elapsed_seconds")
            if not _is_nonnegative_int(elapsed):
                errors.append(f"{label}.elapsed_seconds must be nonnegative")
            else:
                action_times.append(elapsed)
            if not _nonempty_string(action.get("action_id")):
                errors.append(f"{label}.action_id must be a nonempty string")
            for key in ("actor_ids", "target_ids"):
                values = action.get(key)
                if not isinstance(values, list) or any(
                    not _nonempty_string(item) for item in values
                ):
                    errors.append(f"{label}.{key} must be a list of string IDs")
    if any(later < earlier for earlier, later in zip(action_times, action_times[1:])):
        errors.append("action times must not move backwards")

    outcome = record.get("outcome")
    duration = None
    if not isinstance(outcome, dict):
        errors.append("outcome must contain status, duration, rewards, and costs")
    else:
        status = outcome.get("status")
        if not isinstance(status, str) or status not in OUTCOME_STATUSES:
            errors.append("outcome.status is not a recognized campaign result")
        duration = outcome.get("duration_seconds")
        if not _is_nonnegative_int(duration):
            errors.append("outcome.duration_seconds must be a nonnegative integer")
            duration = None
        for key in ("secured_base_xp", "gold_earned", "gold_spent"):
            if not _is_nonnegative_int(outcome.get(key)):
                errors.append(f"outcome.{key} must be a nonnegative integer")
        for key in ("items_gained", "items_spent", "items_lost"):
            _validate_item_map(outcome.get(key), f"outcome.{key}", errors)

    checkpoints = record.get("checkpoints")
    checkpoint_times = []
    if not isinstance(checkpoints, list):
        errors.append("checkpoints must be a list")
    else:
        for index, checkpoint in enumerate(checkpoints):
            label = f"checkpoints[{index}]"
            if not isinstance(checkpoint, dict):
                errors.append(f"{label} must be an object")
                continue
            if not _nonempty_string(checkpoint.get("checkpoint_id")):
                errors.append(f"{label}.checkpoint_id must be a nonempty string")
            elapsed = checkpoint.get("elapsed_seconds")
            if not _is_nonnegative_int(elapsed):
                errors.append(f"{label}.elapsed_seconds must be nonnegative")
            else:
                checkpoint_times.append(elapsed)
            _validate_state(checkpoint.get("state"), f"{label}.state", errors)
    if any(later < earlier for earlier, later in zip(checkpoint_times, checkpoint_times[1:])):
        errors.append("checkpoint times must not move backwards")
    if duration is not None:
        if any(elapsed > duration for elapsed in action_times + checkpoint_times):
            errors.append("actions and checkpoints must not exceed total duration")
    return tuple(errors)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("template", help="print a blank campaign measurement JSON")
    validate_parser = subparsers.add_parser(
        "validate", help="validate a completed campaign measurement JSON"
    )
    validate_parser.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    if args.command == "template":
        print(json.dumps(measurement_template(), indent=2, sort_keys=True))
        return 0
    try:
        record = json.loads(args.path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"invalid campaign measurement: {error}", file=sys.stderr)
        return 1
    errors = validate_measurement(record)
    if errors:
        for error in errors:
            print(f"invalid campaign measurement: {error}", file=sys.stderr)
        return 1
    print(f"campaign measurement valid: {record['record_id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
