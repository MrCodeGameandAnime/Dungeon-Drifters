"""Matched native startup qualification for an opt-in R2 asset package."""

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

from p6 import FIXTURE, paired_ratio, sha, verify_baseline, write


def verify_package(run, baseline, data):
    verify_baseline(baseline)
    original = json.loads((baseline / "data/game-manifest.json").read_text(encoding="utf-8"))
    candidate = json.loads((data / "game-manifest.json").read_text(encoding="utf-8"))
    if any(candidate.get(name) != digest for name, digest in original.items()):
        raise ValueError("Canonical package entries changed")
    extra = set(candidate) - set(original)
    if not extra or any(not name.startswith("presentation-assets/") for name in extra):
        raise ValueError("Unexpected candidate package entries")
    for name, digest in candidate.items():
        if sha(data / name) != digest:
            raise ValueError("Candidate package digest mismatch: " + name)
    return {"control": sha(baseline / "frozen/dd-native-presentation-benchmark.exe"),
            "candidate": sha(run / "win/dd-native-presentation-benchmark.exe"),
            "package": sha(data / "game-manifest.json"),
            "compiled_manifest": sha(data / "presentation-assets/manifest.json"),
            "fixture": sha(FIXTURE)}


def sample(exe, data, case, mode, visible):
    args = [exe, "--data", data, "--fixture", FIXTURE, "--mode", mode,
            "--case", case, "--seconds", "0", "--startup"]
    if visible:
        args.append("--visible")
    result = subprocess.run([str(arg) for arg in args], capture_output=True, text=True, check=True)
    value = json.loads(result.stdout)
    if value["mode"] != mode or value["case"] != case or value["visible"] != visible:
        raise ValueError("Native sample does not match the requested workload")
    scene, action = value["first_scene_ms"], value["first_action_ms"]
    if not all(math.isfinite(n) and n > 0 for n in (scene, action)):
        raise ValueError("Invalid native startup measurement")
    return {"scene_ms": scene, "interaction_ms": scene + action,
            "texture_bytes": value["texture_bytes"], "renderer": value["renderer"], "device": value["device"]}


def evaluate(rows):
    return {metric: paired_ratio([pair["control"][metric] for pair in rows],
                                 [pair["candidate"][metric] for pair in rows])
            for metric in ("scene_ms", "interaction_ms")}


def collect(run, baseline, data, output, visible=False):
    identity = verify_package(run, baseline, data)
    output.mkdir(parents=True, exist_ok=False)
    control = baseline / "frozen/dd-native-presentation-benchmark.exe"
    candidate = run / "win/dd-native-presentation-benchmark.exe"
    workloads = {"historical": ("legacy", "proof"), "identical": ("proof", "proof"),
                 "drift": ("legacy", "legacy")}
    raw, results = {}, {}
    for case in ("branoc", "zhaivra"):
        for name, (control_mode, candidate_mode) in workloads.items():
            key = case + "/" + name
            rows = []
            for batch in range(2):
                for i in range(batch * 20, (batch + 1) * 20):
                    order = ["control", "candidate"] if i % 2 == 0 else ["candidate", "control"]
                    pair = {"order": order}
                    for arm in order:
                        if arm == "control":
                            pair[arm] = sample(control, baseline / "data", case, control_mode, visible)
                        else:
                            pair[arm] = sample(candidate, data, case, candidate_mode, visible)
                    rows.append(pair)
                    with (output / "pairs.jsonl").open("a", encoding="utf-8", newline="\n") as stream:
                        stream.write(json.dumps({"workload": key, "pair": i, **pair}, sort_keys=True) + "\n")
                ratios = evaluate(rows)
                if batch or not any(r["low"] <= 1.10 < r["high"] for r in ratios.values()):
                    break
            raw[key], results[key] = rows, ratios
    if identity != verify_package(run, baseline, data):
        raise ValueError("Candidate changed during collection")
    failed = [key + "/" + metric for key, ratios in results.items() for metric, ratio in ratios.items()
              if ratio["low"] > 1.10]
    uncertain = [key + "/" + metric for key, ratios in results.items() for metric, ratio in ratios.items()
                 if ratio["low"] <= 1.10 < ratio["high"]]
    decision = "REVISE" if failed else "HOLD" if uncertain else "PASS"
    write(output / "summary.json", {"schema": 1, "identity": identity, "visible": visible,
          "conditions": "Fresh native process; OS cache retained; software timing to SDL present",
          "decision": decision, "failed": failed, "uncertain": uncertain, "ratios": results})
    return decision


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "baseline", "data", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--visible", action="store_true")
    args = parser.parse_args()
    try:
        decision = collect(args.run.resolve(), args.baseline.resolve(), args.data.resolve(), args.out.resolve(), args.visible)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 2
    print("DD_R2|NATIVE_COLD|" + decision)
    return {"PASS": 0, "REVISE": 1, "HOLD": 2}[decision]


if __name__ == "__main__":
    sys.exit(main())
