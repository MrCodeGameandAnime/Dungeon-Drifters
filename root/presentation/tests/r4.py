"""R4 qualification driver. Incomplete evidence never qualifies a live candidate."""

import argparse
import json
import math
import subprocess
import sys
import uuid
from pathlib import Path

from p6 import FIXTURE, ROOT, command, directory, sha, verify_baseline, write
from r3 import source_identity


def validate_replay(row, case, policy):
    if row.get("case") != case or row.get("policy") != policy:
        raise ValueError("Replay identity mismatch")
    for field in ("first_scene_ms", "planning_ms", "peak_bytes"):
        if not isinstance(row.get(field), (int, float)) or not math.isfinite(row[field]) or row[field] <= 0:
            raise ValueError("Invalid replay field: " + field)
    if row.get("misses", -1) < 0 or row.get("held_ms", -1) < 0:
        raise ValueError("Invalid replay holds")
    if case != "woodland-rest":
        times = [row.get(field, -1) for field in ("pose_ms", "impact_ms", "complete_ms", "next_ready_ms")]
        if any(not math.isfinite(t) or t <= 0 for t in times) or times != sorted(times):
            raise ValueError("Invalid replay chronology")
    return row


def delivery(args):
    run, baseline = directory(args.run), directory(args.baseline)
    control = verify_baseline(baseline)
    identity = source_identity()
    exe = run / "win/dd-native-presentation-benchmark.exe"
    test = run / "win/dd-native-delivery-test.exe"
    evaluator = run / "core/dd-present-check.exe"
    bundle = (run if (run / "bundle/bundle.json").is_file() else baseline) / "bundle/bundle.json"
    for path in (exe, test, evaluator, bundle):
        if not path.is_file():
            raise ValueError("Missing R4 artifact: " + path.name)
    output = run / "results/r4/delivery" / uuid.uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    evidence = {"schema": 1, "source": identity, "baseline_revision": control["revision"],
                "artifacts": {p.name: sha(p) for p in (exe, test, evaluator, bundle)}, "checks": {}, "replays": []}
    try:
        if args.faults:
            evidence["checks"]["delivery_faults"] = command([test]).strip()
            if "DD_R4|DELIVERY|PASS" not in evidence["checks"]["delivery_faults"]:
                raise ValueError("Missing delivery fault marker")
        evidence["checks"]["first_use"] = command([evaluator, "--first-use-check", bundle,
            ROOT / "presentation/tests/fixtures/browser-reference.json", FIXTURE]).strip()
        if "DD_R4|FIRST_USE|PASS" not in evidence["checks"]["first_use"]:
            raise ValueError("Missing first-use marker")
        if args.replay:
            for case in ("branoc", "zhaivra", "woodland-rest"):
                for policy in ("full", "visible", "deadline"):
                    for label, binary in (("historical", baseline / "frozen/dd-native-presentation-benchmark.exe"),
                                          ("shared", exe)):
                        row = json.loads(command([binary, "--data", baseline / "data", "--fixture", FIXTURE,
                            "--case", case, "--seconds", "0", "--r3-workers", "2", "--r3-schedule", policy]))
                        evidence["replays"].append({"arm": label, **validate_replay(row, case, policy)})
        if identity != source_identity():
            raise ValueError("Source changed during delivery qualification")
        verify_baseline(baseline)
        evidence["status"] = "pass"
    except (ValueError, subprocess.CalledProcessError, OSError) as error:
        evidence["status"] = "failed"
        evidence["error"] = str(error).replace(str(ROOT), "<root>")
        write(output / "delivery.json", evidence)
        raise
    write(output / "delivery.json", evidence)
    print("DD_R4|DELIVERY_QUALIFICATION|PASS|" + str(output))


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("delivery")
    d.add_argument("--run", type=Path, required=True)
    d.add_argument("--baseline", type=Path, required=True)
    d.add_argument("--replay", action="store_true")
    d.add_argument("--faults", action="store_true")
    args = parser.parse_args()
    try:
        delivery(args)
    except (ValueError, subprocess.CalledProcessError, OSError) as error:
        print("DD_R4|FAIL|" + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
