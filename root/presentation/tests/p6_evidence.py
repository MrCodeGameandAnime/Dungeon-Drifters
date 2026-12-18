"""Strict P6 evidence evaluation. Missing measurements are never passing measurements."""

import csv
import hashlib
import json
import math
import statistics
from pathlib import Path

from p6 import paired_ratio, percentile, sha

HOSTS = ("browser", "windows", "android")
CHECKS = ("correctness", "visual", "lifecycle", "negative_pin", "negative_delay",
          "negative_effect", "integrity", "no_unreported_fallback")
WARM = ("frame_p95_ms", "frame_p99_ms", "response_p95_ms", "impact_p95_ms",
        "completion_p95_ms", "next_ready_p95_ms", "sample_bridge_p95_ms")
MEMORY = ("peak_process_bytes", "retained_process_bytes", "peak_texture_bytes")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value > 0


def check_identity(record, candidate, baseline):
    if record.get("schema") != 1 or record.get("candidate") != candidate or record.get("baseline") != baseline:
        raise ValueError("Mixed candidate or control identity")
    if record.get("host") not in HOSTS:
        raise ValueError("Unknown host")


def evaluate_host(record, candidate, baseline):
    check_identity(record, candidate, baseline)
    failures, gaps, statistics_ = [], [], {}
    host = record["host"]
    for key in CHECKS:
        value = record.get("checks", {}).get(key)
        if value is False:
            failures.append(key)
        elif value is not True:
            gaps.append(key)
    cold_sets = [("cold", record.get("cold", {}))]
    for name in ("fresh", "visible"):
        if host == ("browser" if name == "fresh" else "windows"):
            cold_sets.append((name, record.get(name + "_cold", {})))
    for scope, comparisons in cold_sets:
      for kind in ("historical", "identical", "drift"):
        rows = comparisons.get(kind, [])
        if not rows:
            gaps.append(scope + ":" + kind)
            continue
        if len(rows) not in (20, 40):
            raise ValueError("Cold comparison requires 20 or 40 pairs: " + kind)
        expected = {"historical": ("legacy", "proof"), "identical": ("frozen-proof", "proof"),
                    "drift": ("frozen-legacy", "legacy")}[kind]
        for i, pair in enumerate(rows):
            order = list(expected if i % 2 == 0 else reversed(expected))
            if pair.get("order") != order or set(pair) != {"order", *expected}:
                raise ValueError("Unbalanced or substituted control: " + kind)
        metrics = ("scene_ms", "interaction_ms")
        if scope == "fresh":
            metrics += ("launch_scene_ms", "launch_interaction_ms")
        for metric in metrics:
            a = [p[expected[0]].get(metric) for p in rows]
            b = [p[expected[1]].get(metric) for p in rows]
            if not all(number(x) for x in a + b):
                gaps.append(kind + ":" + metric)
                continue
            ratio = paired_ratio(a, b)
            statistics_[scope + ":" + kind + ":" + metric] = ratio
            if len(rows) < 20:
                gaps.append("cold pairs:" + kind)
            if ratio["ratio"] > 1.10:
                failures.append(kind + ":" + metric + " median")
            if ratio["high"] > 1.10:
                if len(rows) >= 40 and ratio["low"] > 1.10:
                    failures.append(kind + ":" + metric + " interval")
                else:
                    gaps.append(kind + ":" + metric + " interval")
    for mode in ("warm", "soak"):
        rows = record.get(mode, [])
        required = 5 if mode == "warm" else 3
        if len(rows) < required:
            gaps.append(mode + " pairs")
        for i, pair in enumerate(rows):
            if pair.get("order") != (["legacy", "proof"] if i % 2 == 0 else ["proof", "legacy"]):
                raise ValueError("Unbalanced " + mode)
            a, b = pair.get("legacy", {}), pair.get("proof", {})
            if min(a.get("seconds") or 0, b.get("seconds") or 0) < (59.9 if mode == "warm" else 1799.9):
                gaps.append(mode + " duration")
            if min(a.get("actions") or 0, b.get("actions") or 0) < (20 if mode == "warm" else 1):
                gaps.append(mode + " actions")
            for metric in WARM:
                x, y = a.get(metric), b.get(metric)
                if metric == "sample_bridge_p95_ms" and number(y):
                    if y > (2 if host == "android" else 1):
                        failures.append(mode + ":" + metric)
                elif not number(x) or not number(y):
                    gaps.append(mode + ":" + metric)
                elif y > 1.10 * x:
                    failures.append(mode + ":" + metric)
            x, y = a.get("missed_fraction"), b.get("missed_fraction")
            if not isinstance(x, (int, float)) or not isinstance(y, (int, float)) or not 0 <= x <= 1 or not 0 <= y <= 1:
                gaps.append(mode + ":missed_fraction")
            elif y > x + .005:
                failures.append(mode + ":missed_fraction")
            for metric in ("load_gap_intervals", "completion_excess_intervals"):
                value = b.get(metric)
                if not isinstance(value, (int, float)) or value < 0:
                    gaps.append(mode + ":" + metric)
                elif value > (0 if metric == "load_gap_intervals" else 2):
                    failures.append(mode + ":" + metric)
    memory = record.get("memory", {})
    for metric in MEMORY:
        a, b = memory.get("legacy", {}).get(metric), memory.get("proof", {}).get(metric)
        if not number(a) or not number(b):
            gaps.append("memory:" + metric)
        elif b > 1.10 * a:
            failures.append("memory:" + metric)
    for metric in ("cycles_11_20_median", "cycles_last10_median"):
        if not number(memory.get(metric)):
            gaps.append("memory:" + metric)
    if number(memory.get("cycles_11_20_median")) and number(memory.get("cycles_last10_median")):
        if memory["cycles_last10_median"] > 1.05 * memory["cycles_11_20_median"]:
            failures.append("memory:cycle_growth")
    for key in ("scene_pins", "pending_jobs", "subscriptions", "live_packets", "purged_textures"):
        if key not in memory:
            gaps.append("memory:" + key)
        elif memory[key] != 0:
            failures.append("memory:" + key)
    for key in ("conditions", "visible_launch", "fresh_process", "equal_packet", "resolutions", "actual_layout"):
        if not record.get("coverage", {}).get(key):
            gaps.append("coverage:" + key)
    return {"host": host, "failures": sorted(set(failures)), "gaps": sorted(set(gaps)), "statistics": statistics_}


def read_physical(folder, candidate, baseline, host):
    """Validate externally recorded trials; a simulator or synthetic input cannot qualify."""
    folder = Path(folder).resolve()
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    check_identity(manifest, candidate, baseline)
    if manifest.get("host") != host or manifest.get("physical") is not True or not manifest.get("calibration"):
        raise ValueError("Physical device and camera calibration required")
    trials, seen, run_ids, order = {}, set(), set(), {}
    with (folder / "trials.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            key = (row["starter"], row["transport"], int(row["pair"]), row["arm"])
            if key in seen or row["arm"] not in ("legacy", "proof") or key[0] not in ("branoc", "zhaivra"):
                raise ValueError("Duplicate or invalid physical trial")
            if not row["run_id"] or row["run_id"] in run_ids or not row["transport"]:
                raise ValueError("Invalid physical run identity")
            run_ids.add(row["run_id"])
            order.setdefault(key[:3], []).append(row["arm"])
            seen.add(key)
            video = (folder / row["video"]).resolve()
            if folder not in video.parents or not video.is_file() or sha(video) != row["sha256"]:
                raise ValueError("Physical recording identity mismatch")
            fps = float(row["fps"])
            frames = [int(row[k]) for k in ("actuation_frame", "first_action_frame", "impact_frame", "completion_frame")]
            if not number(fps) or frames != sorted(frames) or frames[0] < 0 or frames[-1] == frames[0]:
                raise ValueError("Invalid physical timing markers")
            trials[key] = ([1000 * (n - frames[0]) / fps for n in frames[1:]], 1000 / fps)
    groups = sorted({(s, t) for s, t, _, _ in trials})
    if not groups or {s for s, _ in groups} != {"branoc", "zhaivra"}:
        raise ValueError("Both starters require physical trials")
    results = []
    for starter, transport in groups:
        pairs = sorted({p for s, t, p, _ in trials if (s, t) == (starter, transport)})
        if len(pairs) < 20 or any((starter, transport, p, arm) not in trials for p in pairs for arm in ("legacy", "proof")):
            raise ValueError("At least 20 complete physical pairs required")
        for i, pair in enumerate(pairs):
            if order[starter, transport, pair] != (["legacy", "proof"] if i % 2 == 0 else ["proof", "legacy"]):
                raise ValueError("Unbalanced physical trials")
        for marker in range(3):
            a = [trials[starter, transport, p, "legacy"][0][marker] for p in pairs]
            b = [trials[starter, transport, p, "proof"][0][marker] for p in pairs]
            uncertainty = max(v[1] for k, v in trials.items() if k[:2] == (starter, transport))
            control, candidate = percentile(a, 95), percentile(b, 95)
            verdict = ("PASS" if candidate + 2 * uncertainty <= 1.10 * max(0, control - 2 * uncertainty)
                       else "FAIL" if candidate - 2 * uncertainty > 1.10 * (control + 2 * uncertainty)
                       else "HOLD")
            results.append({"starter": starter, "transport": transport, "marker": marker,
                            "legacy_p95_ms": control, "proof_p95_ms": candidate,
                            "frame_uncertainty_ms": uncertainty, "verdict": verdict})
    return results


def decision(reports, physical):
    failures = [f"{r['host']}: {f}" for r in reports for f in r["failures"]]
    gaps = [f"{r['host']}: {g}" for r in reports for g in r["gaps"]]
    for host in HOSTS:
        if not any(r["host"] == host for r in reports):
            gaps.append(host + ": qualification missing")
    for host in ("android", "windows"):
        if host not in physical:
            gaps.append(host + ": physical input evidence missing")
        else:
            for row in physical[host]:
                if row["verdict"] == "FAIL":
                    failures.append(host + ": physical latency")
                elif row["verdict"] != "PASS":
                    gaps.append(host + ": physical latency uncertainty")
    return {"verdict": "REVISE" if failures else "HOLD" if gaps else "PROCEED",
            "failures": sorted(set(failures)), "gaps": sorted(set(gaps)), "hosts": reports}
