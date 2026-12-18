"""Summarize paired P6 diagnostics without treating missing evidence as a pass."""

import argparse
import json
import platform
import re
import statistics
import sys
from pathlib import Path

from p6 import paired_ratio, percentile, sha, write
from p6_evidence import decision, evaluate_host

ARMS = {"historical": ("legacy", "proof"), "identical": ("frozen-proof", "proof"),
        "drift": ("frozen-legacy", "legacy")}
METRICS = ("scene_ms", "interaction_ms")


def normalize(raw, browser=False):
    if set(raw) != set(ARMS):
        raise ValueError("Missing comparison")
    result = {}
    for kind, arms in ARMS.items():
        rows = raw[kind]
        if len(rows) not in (20, 40):
            raise ValueError("Expected 20 or 40 balanced pairs: " + kind)
        result[kind] = []
        for i, row in enumerate(rows):
            order = list(arms if i % 2 == 0 else reversed(arms))
            if row.get("order") != order or set(row) != {"order", *arms}:
                raise ValueError("Unbalanced or substituted control: " + kind)
            pair = {"order": order}
            for arm in arms:
                sample = row[arm]
                values = ({"scene_ms": sample["ready_ms"],
                           "interaction_ms": sample["ready_ms"] + sample["first_pose_ms"]}
                          if browser else {key: sample[key] for key in METRICS})
                if browser and "launch_to_scene_ms" in sample and "launch_to_interaction_ms" in sample:
                    values.update(launch_scene_ms=sample["launch_to_scene_ms"],
                                  launch_interaction_ms=sample["launch_to_interaction_ms"])
                elif not browser:
                    values["texture_bytes"] = sample["texture_bytes"]
                pair[arm] = values
            result[kind].append(pair)
    return result


def summarize(comparisons):
    result = {}
    for kind, (control, candidate) in ARMS.items():
        rows = comparisons[kind]
        result[kind] = {}
        for metric in METRICS:
            a = [r[control][metric] for r in rows]
            b = [r[candidate][metric] for r in rows]
            def stats(values):
                return {"median": statistics.median(values), "p95": percentile(values, 95), "max": max(values)}
            result[kind][metric] = {"control": stats(a), "candidate": stats(b), "paired": paired_ratio(a, b)}
    return result


def windows_memory(folder, comparisons):
    memory = {arm: {} for arm in ARMS["historical"]}
    for i, pair in enumerate(comparisons["historical"]):
        for arm in memory:
            sample = json.loads((folder / f"historical-{i}-{arm}.stdout").read_text(encoding="utf-8"))
            if sample["mode"] != arm or sample["texture_bytes"] != pair[arm]["texture_bytes"]:
                raise ValueError("Windows memory sample does not match its pair")
            for key in ("texture_bytes", "peak_working_set_bytes"):
                value = sample.get(key)
                if key == "peak_working_set_bytes" and value is None:
                    continue
                if not isinstance(value, int) or value <= 0:
                    raise ValueError("Missing Windows memory counter: " + key)
                memory[arm][key] = max(memory[arm].get(key, 0), value)
    return memory


def build_report(base, baseline, patch, browser_path, hidden_path, visible_path):
    if not re.fullmatch(r"[0-9a-f]{40}", base):
        raise ValueError("A full base revision is required")
    controls = json.loads((baseline / "p6-controls.json").read_text(encoding="utf-8"))
    browser = json.loads(browser_path.read_text(encoding="utf-8"))
    comparisons = {"browser": normalize(browser["comparisons"], browser=True)}
    for name, source in (("hidden", hidden_path), ("visible", visible_path)):
        comparisons[name] = normalize(json.loads(source.read_text(encoding="utf-8")))
    memory = {name: windows_memory(path.parent / ("cold" if name == "hidden" else "visible"), comparisons[name])
              for name, path in (("hidden", hidden_path), ("visible", visible_path))}
    candidate = {"base_revision": base, "patch_sha256": sha(patch)}
    control = {"revision": controls["revision"], "controls_sha256": sha(baseline / "p6-controls.json"),
               "assets_sha256": sha(baseline / "p6-assets.json"),
               "instrumented_exe_sha256": sha(baseline / "win/dd-native-presentation-benchmark.exe")}
    peak = {}
    for arm in ARMS["historical"]:
        peak[arm] = {"peak_texture_bytes": max(memory[s][arm]["texture_bytes"] for s in memory)}
        if all("peak_working_set_bytes" in memory[s][arm] for s in memory):
            peak[arm]["peak_process_bytes"] = max(memory[s][arm]["peak_working_set_bytes"] for s in memory)
    windows = {"schema": 1, "host": "windows", "candidate": candidate, "baseline": control,
               "cold": comparisons["hidden"], "visible_cold": comparisons["visible"],
               "memory": {"legacy": peak["legacy"], "proof": peak["proof"]}}
    web = {"schema": 1, "host": "browser", "candidate": candidate, "baseline": control,
           "cold": comparisons["browser"]}
    verdict = decision([evaluate_host(record, candidate, control) for record in (web, windows)], {})
    return {"schema": 1, "candidate": candidate, "control": control,
            "conditions": {"os": platform.platform(), "machine": platform.machine(), "browser": browser["browser"],
                           "browser_cache": browser["conditions"], "windows": "Fresh SDL processes; D3D11; OS cache retained",
                           "viewport": "1280x720", "physical_input": "Not measured", "gpu_residency": "Not measured"},
            "raw_sha256": {"browser": sha(browser_path), "hidden": sha(hidden_path), "visible": sha(visible_path)},
            "comparisons": comparisons, "statistics": {k: summarize(v) for k, v in comparisons.items()},
            "windows_memory": memory, "assessment": verdict}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-revision", required=True)
    for name in ("baseline", "patch", "browser", "hidden", "visible", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        report = build_report(args.base_revision, args.baseline, args.patch, args.browser, args.hidden, args.visible)
        write(args.output, report)
    except (ValueError, KeyError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    print(report["assessment"]["verdict"])
    return 1 if report["assessment"]["verdict"] == "REVISE" else 2 if report["assessment"]["verdict"] == "HOLD" else 0


if __name__ == "__main__":
    sys.exit(main())
