"""Create isolated DD fixtures for the external packaged-client observer."""

import argparse
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests_graphics"))
from r4_action_fixture import profiles


ENCOUNTERS = {"warrior-pair": "surface_warrior_pair", "shaman-pair": "surface_shaman_pair",
              "elite-patrol": "surface_elite_patrol", "goblin-lord": "surface_goblin_lord"}
NAMED_MOVES = {
    "mournglass-bloom": ("azhvielle", [.61, .861]),
    "gloamweight-sepulcher": ("azhvielle", [.36, .861]),
    "mournpoint-verdict": ("zhaivra", [.13, .861]),
}


def stable_profile(encoded):
    document = json.loads(encoded)
    # The envelope timestamp is not part of the gameplay payload or its digest.
    document["saved_at"] = "2000-01-01T00:00:00.000000Z"
    return json.dumps(document, sort_keys=True, separators=(",", ":"))


def scenario_for(encounter, variant, move="first"):
    if move != "first" and (move not in NAMED_MOVES or variant != "authored" or encounter != "goblin-lord"):
        raise ValueError("named moves require the authored Goblin Lord scenario")
    # The original uses a vertical list; proof clients use the combat rail.
    first_offer = [.838, .190] if variant == "original" else [.132, .871]
    spec = {"name": encounter, "region": [0, 0, 1, 1], "minimum_delta": 3,
            "actions": [{"name": "continue", "click": [0.83, 0.576],
                         "wait_ms": 1000, "duration_ms": 1000},
                        {"name": "enter-encounter", "key": "enter",
                         "wait_ms": 500, "duration_ms": 2500},
                        {"name": "first-combat-offer", "click": first_offer,
                         "wait_ms": 12000, "duration_ms": 3000,
                         "region": [.12, .20, .78, .76]}]}
    if variant == "authored":
        # The authored title and overworld use a different layout from the proof.
        spec["actions"][0].update(click=[.82, .277], duration_ms=2000)
        spec["actions"][1] = {"name": "enter-encounter", "click": [.105, .934],
                              "wait_ms": 4000, "duration_ms": 5000}
        # The product selects a target before an ability; only the latter starts playback.
        spec["actions"][-1]["name"] = "attack-context"
        spec["actions"][-1]["region"] = [0, .78, 1, 1]
        spec["actions"].extend([
            {"name": "select-target", "click": first_offer, "wait_ms": 500, "duration_ms": 1000,
             "region": [0, .78, 1, 1]},
            {"name": "select-ability", "click": first_offer, "wait_ms": 500, "duration_ms": 3500,
             "region": [.12, .20, .78, .76]},
        ])
        if move != "first":
            spec["name"] = f"goblin-lord-{move}"
            spec["actions"][-1].update(name=move, click=NAMED_MOVES[move][1], duration_ms=5000)
    return spec


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--encounter", choices=ENCOUNTERS, required=True)
    parser.add_argument("--variant", choices=("original", "shared", "deadline", "authored"), required=True)
    parser.add_argument("--move", choices=("first", *NAMED_MOVES), default="first")
    parser.add_argument("--output", type=Path, required=True, help="new directory")
    args = parser.parse_args()
    try:
        spec = scenario_for(args.encounter, args.variant, args.move)
    except ValueError as exc:
        parser.error(str(exc))
    node = ENCOUNTERS[args.encounter]
    drifter = NAMED_MOVES[args.move][0] if args.move in NAMED_MOVES else "branoc"
    profile = profiles([node], drifter_id=drifter)[node]["value"]
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "profile.json").write_text(stable_profile(profile), encoding="utf-8")
    (args.output / "scenario.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
    print(args.output.resolve())


if __name__ == "__main__":
    main()
