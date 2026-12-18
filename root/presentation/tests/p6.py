"""P6 qualification driver. Evidence is written only to fresh run subdirectories."""

import argparse
import hashlib
import json
import math
import os
import platform
import random
import shutil
import statistics
import subprocess
import sys
import uuid
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "presentation/tests/fixtures/browser-reference.inputs.json"


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def percentile(values, p):
    if not values or not 0 < p <= 100 or any(not math.isfinite(v) for v in values):
        raise ValueError("Invalid percentile input")
    return sorted(values)[max(0, math.ceil(len(values) * p / 100) - 1)]


def paired_ratio(control, candidate, samples=10000, seed=604):
    if len(control) != len(candidate) or not control or samples < 1:
        raise ValueError("Unmatched bootstrap pairs")
    if any(not math.isfinite(v) or v <= 0 for v in (*control, *candidate)):
        raise ValueError("Invalid bootstrap measurement")
    rng, ratios = random.Random(seed), []
    for _ in range(samples):
        indices = [rng.randrange(len(control)) for _ in control]
        ratios.append(statistics.median(candidate[i] for i in indices) /
                      statistics.median(control[i] for i in indices))
    return {"ratio": statistics.median(candidate) / statistics.median(control),
            "low": percentile(ratios, 2.5), "high": percentile(ratios, 97.5),
            "pairs": len(control), "resamples": samples, "seed": seed}


def tree_inventory(run):
    roots = (site(run), run / "data", run / "bundle", run / "wasm")
    return {p.relative_to(run).as_posix(): sha(p) for root in roots
            for p in sorted(root.rglob("*")) if p.is_file()}


def freeze_assets(run):
    if not (run / "p6-controls.json").is_file():
        raise ValueError("Freeze the control binaries first")
    write(run / "p6-assets.json", tree_inventory(run))


def write(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def command(args, **kwargs):
    return subprocess.run([str(a) for a in args], check=True, text=True,
                          capture_output=True, **kwargs).stdout


def revision():
    return command(["git", "rev-parse", "HEAD"], cwd=ROOT).strip()


def directory(path):
    if not path.is_absolute() or not path.is_dir():
        raise ValueError("--run and --baseline must be existing absolute directories")
    return path.resolve()


def site(run):
    for name in ("site", ".pytest-tmp-site"):
        if (run / name / "woodland/catalog.json").is_file():
            return run / name
    raise ValueError("Missing built site")


def inventory(run, frozen=False):
    files = [FIXTURE, ROOT / "presentation/tests/fixtures/browser-reference.json",
             run / "bundle/bundle.json", run / "bundle/assets.browser.json",
             run / "wasm/manifest.json", run / "wasm/present.mjs", run / "wasm/present.wasm",
             site(run) / "woodland/catalog.json", site(run) / "woodland/presentation_wasm.mjs"]
    exe = run / ("frozen" if frozen else "win") / "dd-native-presentation-benchmark.exe"
    files.append(exe)
    return {str(p.relative_to(ROOT)) if ROOT in p.parents else p.name: sha(p) for p in files}


def freeze(run):
    manifest = run / "p6-controls.json"
    if manifest.exists() or (run / "frozen").exists():
        raise ValueError("Baseline is already frozen")
    (run / "frozen").mkdir()
    for name in ("dd-native-presentation-benchmark.exe", "dd-native-game-smoke.exe", "DungeonDrifters.exe"):
        shutil.copy2(run / "win" / name, run / "frozen" / name)
    write(manifest, {"schema": 1, "revision": revision(), "files": inventory(run, True),
                     "frozen_executables": {p.name: sha(p) for p in sorted((run / "frozen").iterdir())},
                     "conditions": {"os": platform.platform(), "machine": platform.machine(),
                                    "python": platform.python_version(),
                                    "cache": "Local HTTP no-store; OS disk cache not flushed"}})


def verify_baseline(run):
    saved = json.loads((run / "p6-controls.json").read_text(encoding="utf-8"))
    if saved.get("schema") != 1 or saved["files"] != inventory(run, True):
        raise ValueError("Frozen baseline artifact identity changed")
    for name, digest in saved["frozen_executables"].items():
        if sha(run / "frozen" / name) != digest:
            raise ValueError("Frozen executable changed: " + name)
    assets = run / "p6-assets.json"
    if assets.is_file() and json.loads(assets.read_text(encoding="utf-8")) != tree_inventory(run):
        raise ValueError("Frozen baseline content changed")
    return saved


def verify_workload(run, baseline):
    """Reject missing or substituted canonical inputs before measuring a candidate."""
    frozen = json.loads((baseline / "p6-assets.json").read_text(encoding="utf-8"))
    for source, prefix in ((run / "data", "data/"),
                           (site(run) / "assets/woodland", site(baseline).name + "/assets/woodland/")):
        expected = {key[len(prefix):]: value for key, value in frozen.items() if key.startswith(prefix)}
        actual = {path.relative_to(source).as_posix(): sha(path) for path in source.rglob("*") if path.is_file()}
        if not expected or actual != expected:
            missing = sorted(expected.keys() - actual.keys())[:5]
            extra = sorted(actual.keys() - expected.keys())[:5]
            changed = sorted(key for key in expected.keys() & actual.keys() if expected[key] != actual[key])[:5]
            raise ValueError(f"Candidate workload differs from frozen control: {prefix} "
                             f"missing={missing} extra={extra} changed={changed}")


def result_dir(run, name, host):
    output = run / "results" / name / host / uuid.uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    return output


def validate_spans(rows):
    if not rows:
        raise ValueError("Missing trace spans")
    for i, row in enumerate(rows):
        if row.get("id") != i or not isinstance(row.get("end_ms"), (int, float)):
            raise ValueError("Incomplete trace span")
        if row["end_ms"] < row["start_ms"] or not -1 <= row["parent"] < i:
            raise ValueError("Invalid trace ordering")
        if row["parent"] >= 0:
            parent = rows[row["parent"]]
            if row["start_ms"] < parent["start_ms"] or row["end_ms"] > parent["end_ms"]:
                raise ValueError("Trace child escaped its parent")


def exclusive_costs(rows):
    costs = {}
    for row in rows:
        children = [r for r in rows if r["parent"] == row["id"]]
        duration = row["end_ms"] - row["start_ms"]
        own = max(0, duration - sum(c["end_ms"] - c["start_ms"] for c in children))
        costs[row["name"]] = costs.get(row["name"], 0) + own
    return sorted(costs.items(), key=lambda item: -item[1])


def windows_trace(run, output, faults):
    exe = run / "win/dd-native-presentation-benchmark.exe"
    base = [exe, "--data", run / "data", "--fixture", FIXTURE, "--seconds", "0"]
    controls = []
    historical = []
    control_exe = run / "frozen/dd-native-presentation-benchmark.exe"
    if not control_exe.is_file():
        raise ValueError("Missing frozen historical benchmark")
    for i in range(5):
        for mode in (("proof", "legacy") if i % 2 else ("legacy", "proof")):
            historical.append(json.loads(command([control_exe, "--data", run / "data", "--fixture", FIXTURE,
                                                   "--mode", mode, "--seconds", "0"])))
    for i in range(5):
        for mode in (("proof", "legacy") if i % 2 else ("legacy", "proof")):
            for probe in (False, True) if i % 2 == 0 else (True, False):
                data = json.loads(command([*base, "--mode", mode, "--trace" if probe else "--startup"]))
                if probe:
                    validate_spans(data["trace"])
                controls.append(data)
    injections = []
    variants = []
    if faults:
        for fault in ("read", "decode", "plan", "upload", "first-action"):
            data = json.loads(command([*base, "--mode", "proof", "--trace", "--fault", fault]))
            validate_spans(data["trace"])
            if not data["injected"] or not any(r["name"] == fault and r["end_ms"] - r["start_ms"] >= 45
                                               for r in data["trace"]):
                raise ValueError("Invisible fault: " + fault)
            injections.append(data)
        normal = statistics.median(c["first_action_ms"] for c in controls if c["mode"] == "proof" and not c["trace"])
        delayed = next(c["first_action_ms"] for c in injections if c["fault"] == "first-action")
        if delayed < normal + 35:
            raise ValueError("Delayed first-action control did not fail the latency screen")
        for name in ("bundle", "decoded", "resident"):
            data = json.loads(command([*base, "--mode", "proof", "--warm", name]))
            if data["warm"] != name or data["prewarm_ms"] <= 0:
                raise ValueError("Invalid warm diagnostic: " + name)
            variants.append(data)
    broken = [dict(row) for row in next(c["trace"] for c in controls if c["trace"])]
    broken[-1].pop("end_ms")
    try:
        validate_spans(broken)
    except ValueError:
        pass
    else:
        raise ValueError("Missing end marker accepted")
    traced = next(c for c in controls if c["mode"] == "proof" and c["trace"])
    write(output / "windows-trace.json", {"controls": controls, "historical": historical,
          "faults": injections, "variants": variants,
          "exclusive_ms": exclusive_costs(traced["trace"]), "missing_end_rejected": True,
          "exe_sha256": sha(exe), "fixture_sha256": sha(FIXTURE),
          "conditions": "Fresh SDL processes, hidden windows, OS disk cache not flushed"})


def trace(args):
    run, baseline = directory(args.run), directory(args.baseline)
    verify_baseline(baseline)
    output = result_dir(run, "trace", args.host)
    if args.host == "browser":
        cmd = ["node", ROOT / "tests_graphics/p6_startup.mjs", site(run), run / "wasm", output / "browser"]
        if args.faults:
            cmd.append("--faults")
        print(command(cmd), end="")
        evidence = json.loads((output / "browser/browser-trace.json").read_text(encoding="utf-8"))
        rows = evidence["traced"]["rows"]
        if not rows or any(not isinstance(r.get("end_ms"), (int, float)) or r["end_ms"] < r["start_ms"] for r in rows):
            raise ValueError("Invalid browser trace")
        broken = [dict(row) for row in rows]
        broken[-1].pop("end_ms")
        if all(isinstance(r.get("end_ms"), (int, float)) for r in broken):
            raise ValueError("Missing browser end marker accepted")
    elif args.host == "windows":
        windows_trace(run, output, args.faults)
    else:
        raise ValueError("Trace host must be browser or windows")
    write(output / "identity.json", {"revision": revision(), "baseline": verify_baseline(baseline)["revision"],
                                    "fixture_sha256": sha(FIXTURE)})
    print(output)


def dependencies(args):
    run, baseline = directory(args.run), directory(args.baseline)
    control = verify_baseline(baseline)
    output = result_dir(run, "dependencies", "cross-host")
    check = run / "core/dd-present-check.exe"
    result = command(["node", ROOT / "tests_graphics/p6_dependencies.mjs", site(run), run / "wasm", check])
    marker = "DD_PRESENTATION|DEPENDENCIES|PASS|"
    if marker not in result:
        raise ValueError("Missing dependency qualification marker")
    data = json.loads(result.split(marker, 1)[1].splitlines()[0])
    keys = output / "asset-list.json"
    write(keys, sorted(data["assets"]))
    benchmark = args.benchmark or baseline / "win/dd-native-presentation-benchmark.exe"
    probes = []
    for i in range(3):
        probe = json.loads(command([benchmark, "--data", baseline / "data", "--measure-assets", keys]))
        write(output / ("asset-probe-" + str(i) + ".json"), probe)
        probes.append(probe)
    traces = sorted((baseline / "results/trace/windows").glob("*/windows-trace.json"))
    if not traces:
        raise ValueError("Missing measured SDL cold resource costs")
    costs = {}
    for probe in probes:
        for row in probe["trace"]:
            if row["name"] in ("read", "decode", "upload") and row["resource"]:
                costs.setdefault(row["resource"], {}).setdefault(row["name"], []).append(row["end_ms"] - row["start_ms"])
    measured = {key: sum(statistics.median(v[name]) for name in ("read", "decode", "upload"))
                for key, v in costs.items() if all(name in v for name in ("read", "decode", "upload"))}
    reports = [simulate_dependencies(case, data["assets"], measured) for case in data["cases"]]
    write(output / "dependencies.json", {"revision": revision(), "baseline": control["revision"],
          "wasm_sha256": sha(run / "wasm/present.wasm"), "native_sha256": sha(check),
          "trace_sha256": {str(i): sha(p) for i, p in enumerate(traces)},
          "asset_probe_sha256": [sha(output / ("asset-probe-" + str(i) + ".json")) for i in range(3)],
          "benchmark_sha256": sha(benchmark), "pictures": data["pictures"],
          "policy": "Visible first, then sorted conservative union; serial SDL cost estimate, not measured deadlines. "
                    "First use sampled at fixture boundaries and 7 ms intervals.", "cases": reports})
    print(output)


def simulate_dependencies(case, assets, costs):
    clips, first = case["clips"], case["firstUse"]
    visible = [key for key in clips if first.get(key) == 0]
    background = [key for key in clips if key not in visible]
    missing = [key for key in clips if key not in costs]
    totals = lambda keys: {kind: sum(assets[key][kind] for key in keys) for kind in ("encoded", "decoded")}
    misses, elapsed = [], 0.0
    if not missing:
        for key in background:
            elapsed += costs[key]
            if key in first and elapsed > first[key]:
                misses.append(key)
    return {"name": case["name"], "visible": totals(visible), "background": totals(background),
            "unused": totals([key for key in clips if key not in first]), "unmeasured_costs": missing,
            "visible_ms": None if any(key not in costs for key in visible) else sum(costs[key] for key in visible),
            "estimated_late": None if missing else misses}


def summarize_trace(args):
    paths = [args.browser, args.windows, args.diagnostics, args.historical_browser]
    browser, windows, diagnostics, historical = [json.loads(p.read_text(encoding="utf-8")) for p in paths]
    bfields = ("arm", "ready_ms", "first_pose_ms", "feedback_ms", "action_complete_ms")
    wfields = ("mode", "first_scene_ms", "first_action_ms", "texture_bytes")
    slim = lambda rows, fields: [{k: row[k] for k in fields} for row in rows]
    spans = {}
    for row in browser["traced"]["rows"]:
        entry = spans.setdefault(row["name"], {"count": 0, "sum_ms": 0})
        entry["count"] += 1
        entry["sum_ms"] += row["end_ms"] - row["start_ms"]
    requests = Counter(r["url"] for r in browser["traced"]["requests"])
    result = {"schema": 1, "baseline": "ade4033feae9d24afe7635ee5d7cbeffc1ae060b",
              "raw_sha256": dict(zip(("browser", "windows", "diagnostics", "historical_browser"), map(sha, paths))),
              "browser": {"version": browser["browser"], "conditions": browser["conditions"],
                          "controls": slim(browser["controls"], bfields),
                          "probe_ready_ms": [r["ready_ms"] for r in browser["tracedRuns"]],
                          "faults": [{"fault": r["fault"], "injected": r["injected"],
                                      "first_pose_ms": r["first_pose_ms"]} for r in browser["faults"]],
                          "span_sums_overlap": spans, "duplicate_requests": {k: v for k, v in requests.items() if v > 1},
                          "variants": diagnostics["variants"], "integrity": diagnostics["integrity"],
                          "historical_cold": historical["cold"]},
              "windows": {"conditions": windows["conditions"], "device": windows["historical"][0]["device"],
                          "historical_first_present_ms": slim(windows["historical"], ("mode", "first_present_ms")),
                          "controls": [{**{k: r[k] for k in wfields}, "probe": bool(r["trace"])} for r in windows["controls"]],
                          "faults": [{"fault": r["fault"], "injected": r["injected"],
                                      "first_action_ms": r["first_action_ms"]} for r in windows["faults"]],
                          "variants": [{k: r[k] for k in ("warm", "prewarm_ms", "first_scene_ms", "first_action_ms", "texture_bytes")}
                                       for r in windows["variants"]],
                          "exclusive_ms": windows["exclusive_ms"], "missing_end_rejected": windows["missing_end_rejected"]}}
    write(args.output, result)


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("resources", "qualify", "stress"):
        from p6_collect import main as collect_main
        return collect_main(sys.argv[1], sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "assess":
        from p6_assess import main as assess_main
        return assess_main(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "physical":
        from p6_assess import physical_main
        return physical_main(sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("resources", "qualify", "stress"):
        sub.add_parser(name, help="Collect staged-resource host evidence")
    sub.add_parser("assess", help="Evaluate completed qualification records")
    sub.add_parser("physical", help="Validate physical input recordings")
    f = sub.add_parser("freeze")
    f.add_argument("--run", type=Path, required=True)
    a = sub.add_parser("freeze-assets")
    a.add_argument("--run", type=Path, required=True)
    t = sub.add_parser("trace")
    t.add_argument("--run", type=Path, required=True)
    t.add_argument("--baseline", type=Path, required=True)
    t.add_argument("--host", choices=("browser", "windows"), required=True)
    t.add_argument("--faults", action="store_true")
    d = sub.add_parser("dependencies")
    d.add_argument("--run", type=Path, required=True)
    d.add_argument("--baseline", type=Path, required=True)
    d.add_argument("--benchmark", type=Path)
    s = sub.add_parser("summarize-trace")
    for name in ("browser", "windows", "diagnostics", "historical-browser", "output"):
        s.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "freeze":
            freeze(directory(args.run))
        elif args.command == "freeze-assets":
            freeze_assets(directory(args.run))
        elif args.command == "trace":
            trace(args)
        elif args.command == "dependencies":
            dependencies(args)
        elif args.command == "summarize-trace":
            summarize_trace(args)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(str(exc), file=sys.stderr)
        if isinstance(exc, subprocess.CalledProcessError):
            print(exc.stderr, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
