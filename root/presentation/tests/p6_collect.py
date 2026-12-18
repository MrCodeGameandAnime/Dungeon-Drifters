"""Collect P6 host evidence using the existing isolated presentation harnesses."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from p6 import FIXTURE, ROOT, directory, result_dir, sha, site, write
from p6_assess import identities
from p6_cold import execute
from p6_evidence import evaluate_host
from p6_report import normalize


def require_adapter(run, host):
    if host == "android":
        raise ValueError("Android requires a selected physical device and independently recorded evidence")
    if host == "browser":
        files = [site(run) / "woodland/presentation_resources.mjs",
                 site(run) / "woodland/presentation_image_index.mjs",
                 ROOT / "tests_graphics/presentation_resources.test.mjs"]
    else:
        files = [run / "win/dd-native-proof-images-test.exe", run / "win/dd-native-game-smoke.exe"]
    if any(not path.is_file() for path in files):
        raise ValueError(host + " staged-resource adapter is not available")


def timed(run, host, output, pairs, seconds, soak=False):
    if host == "browser":
        execute(["node", ROOT / "tests_graphics/presentation_wasm_smoke.mjs", site(run), run / "wasm",
                 output / "timed", "--p6-soak" if soak else "--p6-warm", str(pairs), str(seconds),
                 "--require-built-module"], output, "timed")
        samples = json.loads((output / "timed/performance.json").read_text(encoding="utf-8"))["runs"]
    else:
        samples = []
        for i in range(pairs):
            for arm in (("legacy", "proof") if i % 2 == 0 else ("proof", "legacy")):
                samples.append(json.loads(execute([run / "win/dd-native-presentation-benchmark.exe", "--data", run / "data",
                    "--fixture", FIXTURE, "--mode", arm, "--seconds", str(seconds)], output, f"timed-{i}-{arm}")))
    if len(samples) != pairs * 2:
        raise ValueError("Incomplete timed pairs")
    result = []
    for i in range(pairs):
        order = ["legacy", "proof"] if i % 2 == 0 else ["proof", "legacy"]
        pair = {"order": order}
        for arm, sample in zip(order, samples[2*i:2*i+2]):
            mode = sample.get("mode")
            if mode != ("wasm" if host == "browser" and arm == "proof" else arm):
                raise ValueError("Timed arm mismatch")
            if host == "browser":
                metric = lambda name: (sample.get(name) or {}).get("p95")
                pair[arm] = {"seconds": sample["seconds"], "actions": sample["actions"],
                    "frame_p95_ms": metric("frame"), "frame_p99_ms": (sample.get("frame") or {}).get("p99"),
                    "response_p95_ms": metric("response"), "impact_p95_ms": metric("feedback"),
                    "completion_p95_ms": metric("completion"), "next_ready_p95_ms": metric("nextReady"),
                    "sample_bridge_p95_ms": metric("sampleBridge"), "missed_fraction": sample["missed_fraction"]}
            else:
                pair[arm] = {"seconds": seconds, "actions": None, "frame_p95_ms": sample["frame_ms"]["p95"],
                    "frame_p99_ms": sample["frame_ms"]["p99"],
                    "sample_bridge_p95_ms": (sample.get("sample_bridge_ms") or {}).get("p95"),
                    "missed_fraction": sample["scheduled_late_frames"] / sample["frames"] if sample["frames"] else None}
        result.append(pair)
    return result


def collect(args):
    run, baseline = directory(args.run), directory(args.baseline)
    candidate, control = identities(run, baseline)
    require_adapter(run, args.host)
    output = result_dir(run, args.command, args.host)
    record = {"schema": 1, "host": args.host, "candidate": candidate, "baseline": control}
    destination = run / "results/qualification"
    destination.mkdir(parents=True, exist_ok=True)
    suffix = "" if args.command == "qualify" else "-" + args.command
    target = destination / (args.host + suffix + ".json")
    if target.exists():
        raise ValueError("Use a new run for another qualification")
    if args.command == "resources":
        if args.host == "browser":
            execute(["node", "--test", ROOT / "tests_graphics/presentation_resources.test.mjs"], output, "resources")
            smoke = execute(["node", ROOT / "tests_graphics/presentation_wasm_smoke.mjs", site(run), run / "wasm",
                             output / "smoke", "--require-built-module"], output, "smoke")
            if "DD_PRESENTATION|WASM_LIFECYCLE|PASS|100 cycles" not in smoke:
                raise ValueError("Missing browser lifecycle result")
            execute(["node", ROOT / "tests_graphics/presentation_wasm_smoke.mjs", site(run), run / "wasm",
                     output / "packaged", "--packaged", "--require-built-module"], output, "packaged")
        else:
            env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software")
            result = subprocess.run([str(run / "win/dd-native-proof-images-test.exe"), str(run / "data")],
                                    cwd=ROOT, capture_output=True, text=True, env=env)
            (output / "resources.stdout").write_text(result.stdout, encoding="utf-8")
            (output / "resources.stderr").write_text(result.stderr, encoding="utf-8")
            if result.returncode:
                raise ValueError("SDL resource test failed")
            if "DD_PRESENTATION|SDL_RESOURCE_LIFETIMES|PASS|cycles=100" not in result.stdout:
                raise ValueError("Missing SDL resource lifetime result")
            for starter in ("branoc", "zhaivra"):
                journey = subprocess.run([str(run / "win/dd-native-game-smoke.exe"), "--data", str(run / "data"),
                    "--profile-dir", str(output / starter), "--journey", starter], cwd=ROOT,
                    capture_output=True, text=True, env=env)
                (output / (starter + ".stdout")).write_text(journey.stdout, encoding="utf-8")
                (output / (starter + ".stderr")).write_text(journey.stderr, encoding="utf-8")
                if journey.returncode or f"DD_NATIVE|JOURNEY|{starter}|HUB" not in journey.stdout:
                    raise ValueError("SDL journey failed: " + starter)
        record["logs"] = {path.name: sha(path) for path in sorted(output.glob("*.*")) if path.is_file()}
    elif args.command == "stress":
        if (args.cycles, args.soaks, args.minutes) != (100, 3, 30):
            raise ValueError("P6 requires 100 cycles and three 30-minute paired soaks")
        if args.host == "browser":
            smoke = execute(["node", ROOT / "tests_graphics/presentation_wasm_smoke.mjs", site(run), run / "wasm",
                             output / "lifecycle", "--require-built-module"], output, "lifecycle")
            if "DD_PRESENTATION|WASM_LIFECYCLE|PASS|100 cycles" not in smoke:
                raise ValueError("Missing browser lifecycle result")
        else:
            env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software")
            result = subprocess.run([str(run / "win/dd-native-proof-images-test.exe"), str(run / "data")],
                                    cwd=ROOT, capture_output=True, text=True, env=env)
            (output / "lifecycle.stdout").write_text(result.stdout, encoding="utf-8")
            (output / "lifecycle.stderr").write_text(result.stderr, encoding="utf-8")
            if result.returncode:
                raise ValueError("SDL lifecycle test failed")
            if "DD_PRESENTATION|SDL_RESOURCE_LIFETIMES|PASS|cycles=100" not in result.stdout:
                raise ValueError("Missing SDL lifecycle result")
        record["soak"] = timed(run, args.host, output, 3, 1800, soak=True)
    else:
        if (args.pairs, args.warm, args.seconds) != (20, 5, 60):
            raise ValueError("P6 requires 20 cold pairs and five 60-second warm pairs")
        def cold(name, *flags):
            folder = output / name
            execute([sys.executable, ROOT / "presentation/tests/p6_cold.py", "--run", run, "--baseline", baseline,
                     "--host", args.host, "--output", folder, *flags], output, name)
            filename = "browser-cold.json" if args.host == "browser" else "visible.json" if flags else "hidden.json"
            raw = json.loads((folder / filename).read_text(encoding="utf-8"))
            return normalize(raw["comparisons"] if args.host == "browser" else raw, browser=args.host == "browser")
        record["cold"] = cold("cold")
        record["fresh_cold" if args.host == "browser" else "visible_cold"] = (
            cold("fresh", "--fresh-process") if args.host == "browser" else cold("visible", "--visible"))
        record["warm"] = timed(run, args.host, output, 5, 60)
        record.update(checks={}, coverage={}, memory={})
    record["raw_directory"] = output.relative_to(run).as_posix()
    record["raw_files"] = {path.relative_to(run).as_posix(): sha(path) for path in sorted(output.rglob("*"))
                           if path.is_file()}
    if identities(run, baseline) != (candidate, control):
        raise ValueError("Candidate or control changed during collection")
    write(target, record)
    print(target)
    if args.command != "resources":
        result = evaluate_host(record, candidate, control)
        return 1 if result["failures"] else 2 if result["gaps"] else 0
    return 0


def main(command, argv):
    parser = argparse.ArgumentParser(prog="p6.py " + command)
    for name in ("run", "baseline"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--host", choices=("browser", "windows", "android"), required=True)
    if command == "qualify":
        parser.add_argument("--pairs", type=int, default=20)
        parser.add_argument("--warm", type=int, default=5)
        parser.add_argument("--seconds", type=int, default=60)
    if command == "stress":
        parser.add_argument("--cycles", type=int, default=100)
        parser.add_argument("--soaks", type=int, default=3)
        parser.add_argument("--minutes", type=int, default=30)
    try:
        return collect(parser.parse_args(argv))
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 2
