"""Bounded native pacing pairs using the live SDL smoke client, not the scene benchmark."""

import argparse
import gzip
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import tempfile

from p6 import percentile, sha, verify_baseline
from r3 import source_identity

FRAME_FIELDS = ["gap_ms", "sample_bridge_ms", "draw_ms", "present_ms", "resource_wait_ms"]


def parse_sample(log, policy, starter):
    lines = log.splitlines()
    markers = [line.split("DD_R4|PACING_SAMPLE|", 1)[1] for line in lines if "DD_R4|PACING_SAMPLE|" in line]
    if len(markers) != 1 or f"DD_R4|RESOURCE_MODE|{policy}|canonical|" not in log:
        raise ValueError("Missing sample or wrong native selector")
    if policy == "deadline" and ("DD_R4|BUDGET_MIB|256" not in log or "DD_R4|UPLOAD_MODE|one" not in log):
        raise ValueError("Unexpected candidate resource configuration")
    row = json.loads(markers[0])
    if (row.get("starter") != starter or row.get("seed") != 431 or row.get("seconds", 0) < 60 or
            row.get("vsync") != 1 or not row.get("refresh_hz", 0) > 0 or row.get("fallbacks") != 0 or
            row.get("frame_fields") != FRAME_FIELDS or not row.get("frames") or not row.get("actions")):
        raise ValueError("Incomplete native pacing sample")
    for frame in row["frames"]:
        if len(frame) != 5 or any(not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 for v in frame):
            raise ValueError("Invalid frame timing")
    return row


def summarize(row):
    frames, actions = row["frames"], row["actions"]
    interval = 1000 / row["refresh_hz"]
    gaps = [f[0] for f in frames]
    return {
        "seconds": row["seconds"], "frames": len(frames), "actions": len(actions),
        "frame_p95_ms": percentile(gaps, 95), "frame_p99_ms": percentile(gaps, 99), "max_gap_ms": max(gaps),
        "missed_fraction": sum(g > 1.5 * interval for g in gaps) / len(gaps),
        "sample_bridge_p95_ms": percentile([f[1] for f in frames], 95),
        "resource_gap_count": sum(f[0] > 2 * interval and f[4] > 2 * interval for f in frames),
        "ambiguous_gap_count": sum(f[0] > 2 * interval and f[4] <= 2 * interval and
                                   (f[4] > 0 or max(f[2], f[3]) > 2 * interval) for f in frames),
        "unattributed_gap_count": sum(f[0] > 2 * interval and f[4] == 0 for f in frames),
        **{key: percentile([a[key] for a in actions], 95)
           for key in ("pose_ms", "impact_ms", "complete_ms", "next_ready_ms")},
    }


def compare(control, candidate):
    if (control["refresh_hz"] != candidate["refresh_hz"] or control["renderer"] != candidate["renderer"]):
        raise ValueError("Unmatched renderer or refresh")
    a, b = control["actions"], candidate["actions"]
    common = min(len(a), len(b))
    if not common or any((x["intent"], x["batch"]) != (y["intent"], y["batch"])
                         for x, y in zip(a[:common], b[:common])):
        raise ValueError("Native action or batch mismatch")
    ca, cb = summarize(control), summarize(candidate)
    gaps = []
    if common < 20:
        gaps.append("fewer than 20 matched actions in this run")
    if any(not x.get("terminal_frame") or not y.get("terminal_frame") for x, y in zip(a[:common], b[:common])):
        gaps.append("control or candidate lacks the same terminal-frame boundary")
    # Compare interaction timings for the same completed action prefix.
    for key in ("pose_ms", "impact_ms", "complete_ms", "next_ready_ms"):
        ca[key] = percentile([x[key] for x in a[:common]], 95)
        cb[key] = percentile([x[key] for x in b[:common]], 95)
    metrics = ["frame_p95_ms", "frame_p99_ms", "pose_ms", "impact_ms", "next_ready_ms"]
    if "control or candidate lacks the same terminal-frame boundary" not in gaps:
        metrics.append("complete_ms")
    failures = [key for key in metrics
                if not ca[key] or cb[key] > 1.10 * ca[key]]
    if cb["missed_fraction"] > ca["missed_fraction"] + .005:
        failures.append("missed_fraction")
    if cb["sample_bridge_p95_ms"] > 1:
        failures.append("sample_bridge_p95_ms")
    if cb["resource_gap_count"]:
        failures.append("resource_gap_count")
    return {"control": ca, "candidate": cb, "matched_actions": common, "failures": failures, "gaps": gaps}


def read_log(path):
    raw = path.read_bytes()
    return raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")


def run_sample(exe, data, out, policy, starter):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DD_RESOURCE_", "DD_R4_"))}
    env.update(DD_RESOURCE_POLICY=policy, DD_RESOURCE_REPRESENTATION="canonical")
    if policy == "deadline":
        env["DD_RESOURCE_UPLOAD"] = "one"
    with tempfile.TemporaryDirectory(dir=out) as profile:
        run = subprocess.run([str(exe), "--data", str(data), "--profile-dir", profile, "--r4-pacing", starter],
                             env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             errors="replace", timeout=130)
    if run.returncode:
        raise ValueError("Native pacing probe failed: " + run.stdout[-500:])
    return run.stdout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--first-pair", type=Path, help="Import the already captured first Branoc pair")
    args = parser.parse_args()
    exe, data, out = args.exe.resolve(), args.data.resolve(), args.out.resolve()
    baseline = verify_baseline(args.baseline.resolve())
    identity = source_identity()
    artifacts = {"client": sha(exe), "game_manifest": sha(data / "game-manifest.json")}
    out.mkdir(parents=True, exist_ok=False)
    report = {"schema": 1, "source": identity, "artifacts": artifacts, "baseline_revision": baseline["revision"],
              "imported_first_pair": bool(args.first_pair),
              "conditions": {"os": platform.platform(), "machine": platform.machine(),
                             "control": "same executable, original proof path; no matched resource budget",
                             "candidate": "deadline, canonical, 2 workers, 256 MiB, one upload",
                             "clock": "SDL present-return intervals; software proxy", "disk_cache": "not flushed"},
              "pairs": [], "status": "incomplete"}
    try:
        for starter in ("branoc", "zhaivra"):
            for pair in range(5):
                order = ("original", "deadline") if (pair + (starter == "zhaivra")) % 2 == 0 else ("deadline", "original")
                rows = {}
                for policy in order:
                    if args.first_pair and starter == "branoc" and pair == 0:
                        log = read_log(args.first_pair / ("paired-" + policy + "-branoc.log"))
                    else:
                        log = run_sample(exe, data, out, policy, starter)
                    rows[policy] = parse_sample(log, policy, starter)
                    name = f"{starter}-{pair}-{policy}.json.gz"
                    with (out / name).open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as stream:
                        stream.write(json.dumps(rows[policy], separators=(",", ":"), allow_nan=False).encode())
                result = compare(rows["original"], rows["deadline"])
                if identity != source_identity() or artifacts != {"client": sha(exe), "game_manifest": sha(data / "game-manifest.json")}:
                    raise ValueError("Source or artifacts changed during pacing")
                report["pairs"].append({"starter": starter, "pair": pair, "order": order, **result})
                (out / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
                print(f"{starter} pair {pair + 1}: {result['failures'] or 'within thresholds'}", flush=True)
                if result["failures"]:
                    report["status"] = "fail"
                    return 1
        if identity != source_identity() or artifacts != {"client": sha(exe), "game_manifest": sha(data / "game-manifest.json")}:
            raise ValueError("Source or artifacts changed during pacing")
        counts = {arm: sum(p[arm]["actions"] for p in report["pairs"]) for arm in ("control", "candidate")}
        report["action_counts"] = counts
        ambiguous = any(p["candidate"]["ambiguous_gap_count"] or p["gaps"] for p in report["pairs"])
        report["status"] = "pass" if min(counts.values()) >= 100 and not ambiguous and not args.first_pair else "incomplete"
        return 0 if report["status"] == "pass" else 2
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        report["error"] = str(error)
        return 2
    finally:
        (out / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
