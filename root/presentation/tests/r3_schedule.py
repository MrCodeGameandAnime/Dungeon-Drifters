"""Collect and validate host scheduling screens without treating them as adoption gates."""

import json
import math
from pathlib import Path
import statistics
import subprocess
import uuid

from r3 import ROOT, FIXTURE, command, digest, read, require_hash, sha, source_identity, verify_baseline, write
from p6 import paired_ratio, site, verify_workload

CASES = ("branoc", "zhaivra", "woodland-rest")
POLICIES = ("full", "visible", "deadline", "predict")
CONDITIONS = ((0, 1, False), (500, 1, True), (0, 4, True))


def summarize(rows, upload="one"):
    indexed = {}
    for row in rows:
        c = row["condition"]
        condition = (c["dwell"], c["speed"], c["wrong"])
        key = row["name"], condition, row["policy"], row["pair"]
        if key in indexed or key[0] not in CASES or condition not in CONDITIONS or key[2] not in POLICIES or not 0 <= key[3] < 3:
            raise ValueError("Unexpected schedule row")
        sample = row["result"]
        if not math.isfinite(sample["firstScene"]) or sample["firstScene"] <= 0 or sample["misses"] < 0 or sample["peak"] <= 0:
            raise ValueError("Invalid schedule sample")
        if key[0] != "woodland-rest":
            values = [sample[k] for k in ("pose", "impact", "complete", "nextReady")]
            if any(not math.isfinite(v) or v <= 0 for v in values) or values != sorted(values):
                raise ValueError("Invalid action timing")
        indexed[key] = sample
    expected = {(case, condition, policy, pair) for case in CASES for condition in
                (CONDITIONS[:1] if case == "woodland-rest" else CONDITIONS) for policy in POLICIES for pair in range(3)}
    if set(indexed) != expected:
        raise ValueError("Incomplete schedule screen")
    result = {}
    for case in CASES:
        for condition in (CONDITIONS[:1] if case == "woodland-rest" else CONDITIONS):
            label = "/".join(map(str, condition))
            group = result.setdefault(case, {}).setdefault(label, {})
            for policy in POLICIES[1:]:
                samples = [indexed[case, condition, policy, i] for i in range(3)]
                controls = [indexed[case, condition, "full", i] for i in range(3)]
                fields = ("firstScene",) + (() if case == "woodland-rest" else ("pose", "impact", "complete", "nextReady"))
                group[policy] = {field: {"control_median": statistics.median(s[field] for s in controls),
                                         "candidate_median": statistics.median(s[field] for s in samples),
                                         **paired_ratio([s[field] for s in controls], [s[field] for s in samples])}
                                 for field in fields}
                group[policy].update(misses=sum(s["misses"] for s in samples),
                                     heldMs=sum(s["heldMs"] for s in samples),
                                     peak=max(s["peak"] for s in samples))
    return result


def native_rows(exe, data, upload):
    rows = []
    for pair in range(3):
        for case in CASES:
            for condition in (CONDITIONS[:1] if case == "woodland-rest" else CONDITIONS):
                dwell, speed, wrong = condition
                for policy in (POLICIES if pair % 2 == 0 else reversed(POLICIES)):
                    args = [exe, "--data", data, "--fixture", FIXTURE, "--case", case, "--seconds", "0",
                            "--r3-workers", "2", "--r3-schedule", policy, "--r3-dwell", str(dwell), "--r3-speed", str(speed)]
                    if wrong:
                        args.append("--r3-wrong")
                    if upload == "adaptive":
                        args.append("--r3-adaptive")
                    raw = json.loads(command(args))
                    if raw["case"] != case or raw["policy"] != policy:
                        raise ValueError("Native workload mismatch")
                    sample = {"firstScene": raw["first_scene_ms"], "planning": raw["planning_ms"],
                              "misses": raw["misses"], "heldMs": raw["held_ms"], "peak": raw["peak_bytes"]}
                    if case != "woodland-rest":
                        sample.update(pose=raw["pose_ms"], impact=raw["impact_ms"], complete=raw["complete_ms"],
                                      nextReady=raw["next_ready_ms"], maxGap=raw["max_gap_ms"], duration=raw["duration_ms"])
                        if sample["complete"] < sample["duration"] / speed:
                            raise ValueError("Native playback shortened the authored timeline")
                    rows.append({"name": case, "pair": pair, "policy": policy,
                                 "condition": dict(dwell=dwell, speed=speed, wrong=wrong), "result": sample})
    return rows


def collect(args):
    baseline = verify_baseline(args.baseline)
    verify_workload(args.baseline, args.baseline)
    identity = {"source": source_identity(), "baseline": baseline["files"], "fixture": sha(FIXTURE), "host": args.host}
    output = args.run / "results/r3/schedule" / uuid.uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    if args.host == "windows":
        if not args.benchmark or not args.benchmark.is_absolute() or not args.benchmark.is_file():
            raise ValueError("Windows requires an absolute benchmark path")
        identity["benchmark"] = sha(args.benchmark)
        identity["upload"] = args.upload
        if args.faults:
            if not args.policy_test:
                raise ValueError("A native policy test is required")
            identity["policy_test"] = sha(args.policy_test)
            command([args.policy_test])
        rows = native_rows(args.benchmark, args.baseline / "data", args.upload)
        require_hash(args.benchmark, identity["benchmark"])
    else:
        if args.faults:
            command(["node", "--test", "tests_resource_pipeline/deadline_queue.test.mjs",
                     "tests_graphics/resource_adapter.test.mjs"], cwd=ROOT)
        browser_output = output / "browser.json"
        try:
            command(["node", "tests_graphics/r3_schedule_browser.mjs", site(args.baseline), browser_output, "--full"], cwd=ROOT)
        except subprocess.CalledProcessError as error:
            raise ValueError("Browser schedule failed: " + (error.stderr or "no diagnostic")[-2000:]) from error
        raw = read(browser_output)
        if raw["schema"] != 1 or raw["mode"] != "--full":
            raise ValueError("Unexpected browser screen")
        identity["browser"] = raw["browser"]
        rows = raw["rows"]
    summary = summarize(rows, args.upload)
    verify_baseline(args.baseline)
    if identity["source"] != source_identity():
        raise ValueError("Source changed during scheduling screen")
    write(output / "schedule.json", {"schema": 1, "identity": identity, "rows": rows, "summary": summary,
          "conditions": "Fresh hidden SDL processes or browser contexts; OS cache retained; software timing only"})
    print("DD_R3|SCHEDULE|PASS|" + str(output))
