import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "campaign_measurement.py"


def run_tool(*args):
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )


def valid_capture():
    member = {
        "drifter_id": "branoc",
        "level": 8,
        "xp": 240,
        "growth_points": 3,
        "equipment_instance_ids": ["armor-001"],
    }
    state = {
        "region_id": "region_1",
        "floor_id": "floor_one",
        "active_drifter_ids": ["branoc", "azhvielle"],
        "roster": [
            member,
            {
                **member,
                "drifter_id": "azhvielle",
                "equipment_instance_ids": [],
            },
        ],
        "shared_gold": 42,
        "secured_items": {"healing_potion": 2},
        "carried_supplies": {"healing_potion": 1},
        "unsecured_items": {},
    }
    return {
        "schema_version": 1,
        "record_id": "m9-floor-one-rotation-001",
        "source": {
            "branch": "dungeon",
            "commit_sha": "a" * 40,
            "runtime": "CPython 3.14.6",
        },
        "scenario": {
            "scenario_id": "floor_one_pair_rotation",
            "client": "terminal",
            "random_seed": 47,
            "random_seed_note": "",
        },
        "started_at_utc": "2026-11-28T14:00:00Z",
        "initial_state": state,
        "actions": [
            {
                "sequence": 1,
                "elapsed_seconds": 0,
                "action_id": "start_floor_one",
                "actor_ids": ["branoc", "azhvielle"],
                "target_ids": [],
            }
        ],
        "checkpoints": [
            {
                "checkpoint_id": "first_rest",
                "elapsed_seconds": 600,
                "state": {**state, "floor_id": "floor_one"},
            }
        ],
        "final_state": {**state, "shared_gold": 53},
        "outcome": {
            "status": "completed",
            "duration_seconds": 900,
            "secured_base_xp": 125,
            "gold_earned": 18,
            "gold_spent": 7,
            "items_gained": {"goblin_scrap": 2},
            "items_spent": {"healing_potion": 1},
            "items_lost": {},
        },
    }


def test_template_command_emits_a_versioned_campaign_capture():
    result = run_tool("template")

    assert result.returncode == 0, result.stderr
    template = json.loads(result.stdout)
    assert template["schema_version"] == 1
    assert set(
        (
            "source",
            "scenario",
            "initial_state",
            "actions",
            "checkpoints",
            "final_state",
            "outcome",
        )
    ).issubset(template)


def test_validate_accepts_a_complete_reproducible_campaign_measurement(tmp_path):
    path = tmp_path / "capture.json"
    path.write_text(json.dumps(valid_capture()), encoding="utf-8")

    result = run_tool("validate", str(path))

    assert result.returncode == 0, result.stderr
    assert "m9-floor-one-rotation-001" in result.stdout


def test_validate_rejects_nonmonotonic_action_time_without_editing_the_capture(
    tmp_path,
):
    capture = valid_capture()
    capture["actions"][0]["elapsed_seconds"] = 10
    capture["actions"].append(
        {
            "sequence": 2,
            "elapsed_seconds": 5,
            "action_id": "continue_run",
            "actor_ids": ["branoc"],
            "target_ids": [],
        }
    )
    path = tmp_path / "capture.json"
    original = json.dumps(capture, sort_keys=True)
    path.write_text(original, encoding="utf-8")

    result = run_tool("validate", str(path))

    assert result.returncode == 1
    assert "action times must not move backwards" in result.stderr
    assert path.read_text(encoding="utf-8") == original


def test_validate_reports_malformed_nested_values_without_crashing(tmp_path):
    capture = valid_capture()
    capture["scenario"]["client"] = []
    capture["initial_state"]["roster"][0]["drifter_id"] = []
    capture["outcome"]["status"] = []
    path = tmp_path / "malformed-capture.json"
    path.write_text(json.dumps(capture), encoding="utf-8")

    result = run_tool("validate", str(path))

    assert result.returncode == 1
    assert "Traceback" not in result.stderr
    assert "scenario.client" in result.stderr
    assert "initial_state.roster[0].drifter_id" in result.stderr
    assert "outcome.status" in result.stderr
