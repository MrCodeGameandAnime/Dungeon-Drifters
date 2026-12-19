"""R3 experiment driver. Measurements are immutable; missing evidence is not a pass."""

import argparse
import gzip
import hashlib
import json
import math
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

from p6 import FIXTURE, ROOT, command, paired_ratio, revision, sha, site, verify_baseline, write
from r3_trace import critical_path, exclusive_spans, require_fault, validate_trace


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def source_identity():
    diff = subprocess.run(["git", "diff", "--binary", "HEAD"], cwd=ROOT, check=True,
                          capture_output=True).stdout
    names = command(["git", "ls-files", "--others", "--exclude-standard", "--",
                     "presentation/tests", "tests_graphics", "native", "web/play/woodland"],
                    cwd=ROOT).splitlines()
    return {"revision": revision(), "tracked_delta": hashlib.sha256(diff).hexdigest(),
            "untracked": {name: sha(ROOT / name) for name in sorted(names) if (ROOT / name).is_file()}}


def require_hash(path, expected):
    if not path.is_file() or sha(path) != expected:
        raise ValueError("Artifact identity mismatch: " + path.name)


def verify_r2(run):
    """Bind archived R2 artifacts to the original published evidence, not filenames."""
    evidence_path = ROOT.parent / "docs/current/native/p6-r2-evidence.json.gz"
    with gzip.open(evidence_path, "rt", encoding="utf-8") as stream:
        evidence = json.load(stream)["evidence"]
    patch = ROOT.parent / "docs/current/native/p6-r2-rejected-host.patch"
    require_hash(patch, evidence["original_file_sha256"]["rejected_host_patch"])
    native = evidence["native_summary"]["identity"]
    browser = evidence["browser_summary"]["identity"]
    browser_site = run / ".pytest-tmp-r2-site"
    proof = browser_site / "presentation-proof"
    require_hash(run / "win/dd-native-presentation-benchmark.exe", native["candidate"])
    require_hash(run / "r2-host/data/game-manifest.json", native["package"])
    require_hash(run / "r2-atlas/manifest.json", evidence["original_file_sha256"]["manifest_atlas"])
    require_hash(run / "r2-host/data/presentation-assets/manifest.json", native["compiled_manifest"])
    require_hash(FIXTURE, native["fixture"])
    require_hash(browser_site / "woodland/presentation_wasm.mjs", browser["module"])
    require_hash(proof / "compiled-assets/manifest.json", browser["manifest"])
    for name, expected in browser["proof"].items():
        require_hash(proof / name, expected)
    manifest = read(proof / "compiled-assets/manifest.json")
    for artifact in manifest["artifacts"].values():
        path = (proof / "compiled-assets" / artifact["path"]).resolve()
        if (proof / "compiled-assets").resolve() not in path.parents:
            raise ValueError("R2 artifact outside package")
        require_hash(path, path.stem)
    return {"evidence": sha(evidence_path), "patch": sha(patch), "native": native,
            "browser_module": browser["module"], "browser_manifest": browser["manifest"]}


def native_sample(exe, data, case, trace=False, fault=""):
    args = [exe, "--data", data, "--fixture", FIXTURE, "--mode", "proof", "--case", case,
            "--seconds", "0", "--trace" if trace else "--startup"]
    if fault:
        args.extend(["--fault", fault])
    result = json.loads(command(args))
    if result.get("case") != case or result.get("mode") != "proof" or result.get("visible"):
        raise ValueError("Native workload mismatch")
    if any(not math.isfinite(result[k]) or result[k] <= 0 for k in ("first_scene_ms", "first_action_ms")):
        raise ValueError("Invalid native timing")
    if trace:
        rows = [dict(row, deps=[]) for row in result["trace"]]
        validate_trace(rows)
        if fault:
            if not result.get("injected"):
                raise ValueError("Native fault not exercised")
            require_fault(rows, fault)
        result["exclusive"] = exclusive_spans(rows)
    return result


def native_action(exe, data, case):
    result = json.loads(command([exe, "--data", data, "--fixture", FIXTURE, "--mode", "proof",
                                 "--case", case, "--seconds", "0", "--action-timing"]))
    timing = result.get("action_timing")
    if (result.get("case") != case or result.get("mode") != "proof" or result.get("visible")
            or not timing or any(not math.isfinite(timing[k]) or timing[k] <= 0 for k in
                                 ("pose_ms", "impact_ms", "complete_ms", "next_ready_ms", "authored_duration_ms"))
            or not timing["pose_ms"] <= timing["impact_ms"] <= timing["complete_ms"] <= timing["next_ready_ms"]
            or timing["complete_ms"] < timing["authored_duration_ms"]):
        raise ValueError("Invalid presented action timing")
    return {"scene_ms": result["first_scene_ms"], **timing}


def browser_rows(path):
    data = read(path)
    def clean(resource):
        resource = re.sub(r"http://127[.]0[.]0[.]1:[0-9]+", "http://localhost", resource)
        return re.sub(r"blob:http://localhost/[a-f0-9-]+", "blob:http://localhost/<id>", resource)

    for record in data["records"]:
        rows = validate_trace(record["rows"])
        if record["fault"]:
            require_fault(rows, record["fault"])
        if record["diagnostics"] and any(d["type"] == "fallback" for d in record["diagnostics"]):
            raise ValueError("Browser fell back")
        record["exclusive"] = exclusive_spans(rows)
        record["paths"] = {r["name"]: critical_path(rows, r["id"]) for r in rows
                           if r["name"] in ("scene.ready", "action.pose", "action.impact", "action.complete")}
        for row in rows:
            row["resource"] = clean(row.get("resource", ""))
        for resource in record.get("network", []):
            resource["resource"] = clean(resource["resource"])
    return data


def ranking(rows):
    groups = {}
    for row in rows:
        groups.setdefault(row["name"], []).append(row["exclusive_ms"])
    return sorted(({"name": name, "ms": sum(values), "count": len(values)}
                   for name, values in groups.items()), key=lambda row: (-row["ms"], row["name"]))


def trace(args):
    baseline = verify_baseline(args.baseline)
    r2_identity = verify_r2(args.r2) if args.r2 else None
    identity = {"source": source_identity(), "baseline": baseline["files"],
                "fixture": sha(FIXTURE), "r2": r2_identity}
    if args.diagnostic:
        identity["rest_diagnostic_executable"] = sha(args.diagnostic)
    if args.r2_rebuilt:
        identity["rebuilt_r2_executable"] = sha(args.r2_rebuilt)
    output = args.run / "results/r3/trace" / uuid.uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    result = {"schema": 1, "identity": identity, "conditions": {
        "os": platform.platform(), "machine": platform.machine(), "python": platform.python_version(),
        "cache": "Fresh browser contexts / native processes; OS cache retained",
        "display": "1280x720 headless browser and hidden SDL",
        "power_thermal": "Not instrumented", "timing": "Software presentation, not physical input latency"}}
    if args.host in ("windows", "both"):
        arms = {"canonical": (args.baseline / "frozen/dd-native-presentation-benchmark.exe", args.baseline / "data")}
        if args.r2:
            exe = args.r2_rebuilt or args.r2 / "win/dd-native-presentation-benchmark.exe"
            arms["r2"] = (exe, args.r2 / "r2-host/data")
        records = []
        for arm, (exe, data) in arms.items():
            for case in ("branoc", "zhaivra", "woodland-rest"):
                # The frozen executable's Rest fixture has an invalid preview
                # actor. Only the test harness is corrected in this rebuild.
                measured = args.diagnostic if arm == "canonical" and case == "woodland-rest" else exe
                if measured is None:
                    raise ValueError("Rest requires the corrected diagnostic benchmark")
                for i in range(5):
                    for instrument in ((False, True) if i % 2 == 0 else (True, False)):
                        sample = native_sample(measured, data, case, instrument)
                        records.append({"arm": arm, "case": case, "pair": i, "trace": instrument, "sample": sample})
                if args.faults and arm == "canonical" and case == "branoc":
                    for fault in ("read", "decode", "plan", "upload", "first-action"):
                        records.append({"arm": arm, "case": case, "fault": fault,
                                        "sample": native_sample(exe, data, case, True, fault)})
        result["windows"] = records
        if args.action_timing:
            if not args.diagnostic or not args.r2_rebuilt or not args.r2:
                raise ValueError("Action timing requires both diagnostic builds")
            actions = []
            for case in ("branoc", "zhaivra"):
                for i in range(5):
                    for arm in (("canonical", "r2") if i % 2 == 0 else ("r2", "canonical")):
                        exe = args.diagnostic if arm == "canonical" else args.r2_rebuilt
                        data = args.baseline / "data" if arm == "canonical" else args.r2 / "r2-host/data"
                        actions.append({"arm": arm, "case": case, "pair": i,
                                        "timing": native_action(exe, data, case)})
            result["windows_actions"] = actions
    if args.host in ("browser", "both"):
        arms = {"canonical": (site(args.baseline), args.baseline / "wasm")}
        if args.r2:
            arms["r2"] = (args.r2 / ".pytest-tmp-r2-site", args.r2 / ".pytest-tmp-r2-site/presentation-proof")
        result["browser"] = {}
        for arm, (browser_site, proof) in arms.items():
            raw = output / (arm + "-browser.json")
            cmd = ["node", ROOT / "tests_graphics/r3_browser_trace.mjs", browser_site, proof, raw]
            if arm == "r2":
                cmd.append("--compiled-assets")
            if args.faults and arm == "canonical":
                cmd.append("--faults")
            command(cmd, cwd=ROOT)
            data = browser_rows(raw)
            for record in data["records"]:
                record["ranking"] = ranking(record["exclusive"])
            result["browser"][arm] = data
    verify_baseline(args.baseline)
    if args.r2 and verify_r2(args.r2) != r2_identity:
        raise ValueError("R2 artifacts changed during measurement")
    write(output / "trace.json", result)
    print("DD_R3|TRACE|PASS|" + str(output))


def browser_summary(raw, pairs, faults):
    if raw.get("schema") != 1:
        raise ValueError("Invalid browser experiment")
    arms = ("canonical", "canonical-overlap", "atlas-serial", "atlas-overlap")
    cases = ("branoc", "zhaivra", "woodland-rest")
    records = {}
    for row in raw["records"]:
        key = (row["name"], row["arm"], row["pair"])
        if key in records or key[0] not in cases or key[1] not in arms or not 0 <= key[2] < pairs:
            raise ValueError("Unexpected browser sample")
        if row["fallback"] or row["unhandled"] or not row["layers"] or not row["resources"]:
            raise ValueError("Invalid browser sample")
        for field in ("ready_ms",) + (() if key[0] == "woodland-rest" else
                                      ("pose_ms", "impact_ms", "complete_ms", "next_ready_ms")):
            if not isinstance(row[field], (int, float)) or not math.isfinite(row[field]) or row[field] <= 0:
                raise ValueError("Invalid browser timing: " + field)
        records[key] = row
    if len(records) != len(arms) * len(cases) * pairs:
        raise ValueError("Incomplete browser experiment")
    expected = {(arm, fault) for arm in arms[1::2] for fault in ("glue", "manifest", "catalog", "image")}
    expected |= {(arm, "dispose") for arm in arms[1::2]}
    actual = {(c["arm"], c.get("fault", "dispose")) for c in raw["checks"]}
    if faults and (actual != expected or len(raw["checks"]) != len(expected)):
        raise ValueError("Incomplete browser fault checks")
    result = {}
    for case in cases:
        result[case] = {}
        for control, candidate in ((arms[0], arms[1]), (arms[2], arms[3]), (arms[0], arms[2])):
            fields = ("ready_ms",) + (() if case == "woodland-rest" else
                                      ("pose_ms", "impact_ms", "complete_ms", "next_ready_ms", "launch_pose_ms"))
            def values(arm, field):
                rows = [records[case, arm, i] for i in range(pairs)]
                return [r["ready_ms"] + r["pose_ms"] if field == "launch_pose_ms" else r[field] for r in rows]
            result[case][candidate + " vs " + control] = {
                field: {"control_median": statistics.median(values(control, field)),
                        "candidate_median": statistics.median(values(candidate, field)),
                        "control_range": [min(values(control, field)), max(values(control, field))],
                        "candidate_range": [min(values(candidate, field)), max(values(candidate, field))],
                        **paired_ratio(values(control, field), values(candidate, field))} for field in fields}
    return result


def browser(args):
    baseline = verify_baseline(args.baseline)
    r2 = verify_r2(args.r2)
    patch = ROOT.parent / "docs/current/native/p6-r3-r2-overlap.patch"
    output = args.run / "results/r3/browser" / uuid.uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    identity = {"source": source_identity(), "baseline": baseline["files"], "r2": r2,
                "overlap_patch": sha(patch), "helper": sha(ROOT / "tests_graphics/fixtures/r3_verified_images.mjs")}
    with tempfile.TemporaryDirectory(prefix="dd-r3-overlap-") as temp:
        temp = Path(temp)
        module = temp / "root/web/play/woodland/presentation_wasm.mjs"
        module.parent.mkdir(parents=True)
        shutil.copyfile(args.r2 / ".pytest-tmp-r2-site/woodland/presentation_wasm.mjs", module)
        for options in (("--check",), ()):
            command(["git", "apply", "-p2", "--ignore-space-change", *options, patch], cwd=temp)
        identity["atlas_overlap_module"] = sha(module)
        if args.atlas_identity:
            require_hash(module, args.atlas_identity)
        canonical = temp / "canonical/root/web/play/woodland/presentation_wasm.mjs"
        build = temp / "canonical/root/tools/build_presentation_wasm.py"
        canonical.parent.mkdir(parents=True)
        build.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "web/play/woodland/presentation_wasm.mjs", canonical)
        shutil.copyfile(ROOT / "tools/build_presentation_wasm.py", build)
        overlap_patch = ROOT.parent / "docs/current/native/p6-r3-browser-overlap.patch"
        identity["canonical_overlap_patch"] = sha(overlap_patch)
        for options in (("--check",), ()):
            command(["git", "apply", "--ignore-space-change", *options, overlap_patch], cwd=temp / "canonical")
        # Git's Windows checkout may use CRLF; the measured experimental module used LF.
        canonical.write_bytes(canonical.read_bytes().replace(b"\r\n", b"\n"))
        identity["canonical_overlap_module"] = sha(canonical)
        raw = output / "raw.json"
        cmd = ["node", ROOT / "tests_graphics/r3_browser_overlap.mjs", site(args.baseline),
               args.baseline / "wasm", args.r2 / ".pytest-tmp-r2-site",
               args.r2 / ".pytest-tmp-r2-site/presentation-proof", module, canonical, raw]
        if args.faults:
            cmd.append("--faults")
        if args.pairs == 1:
            cmd.append("--quick")
        elif args.pairs != 5:
            raise ValueError("Browser screening requires five pairs")
        command(cmd, cwd=ROOT)
        data = read(raw)
        if data["identity"]["atlas_module"] != identity["atlas_overlap_module"]:
            raise ValueError("Atlas module identity mismatch")
        if data["identity"]["canonical_module"] != identity["canonical_overlap_module"]:
            raise ValueError("Canonical module identity mismatch")
        if data["identity"]["helper"] != identity["helper"]:
            raise ValueError("Helper identity mismatch")
    summary = browser_summary(data, args.pairs, args.faults)
    verify_baseline(args.baseline)
    if verify_r2(args.r2) != r2:
        raise ValueError("R2 control changed during measurement")
    write(output / "summary.json", {"schema": 1, "identity": identity, "raw_sha256": sha(raw),
                                   "browser": data["browser"], "pairs": args.pairs, "summary": summary})
    print("DD_R3|BROWSER|PASS|" + str(output))


def worker_sample(exe, data, case, workers, checks=False, pixels=False):
    args = [exe, "--data", data, "--fixture", FIXTURE, "--mode", "proof", "--case", case,
            "--seconds", "0", "--r3-workers", str(workers)]
    if checks:
        args.append("--r3-checks")
    if pixels:
        args.append("--r3-pixels")
    result = json.loads(command(args))
    if (result.get("workers") != workers or result.get("case") != case or not result.get("renderer_on_main")
            or result.get("checks") != checks or not result.get("jobs") or not result.get("reserved_bytes")
            or any(not math.isfinite(result[k]) or result[k] <= 0 for k in
                   ("first_scene_ms", "prepare_ms", "upload_ms", "texture_bytes"))):
        raise ValueError("Invalid native worker sample")
    if pixels and (not result.get("reference_pixels_match") or len(result.get("pixels", {})) != result["jobs"]):
        raise ValueError("Native worker pixel verification failed")
    if case != "woodland-rest":
        timing = result["action_timing"]
        values = [timing[k] for k in ("pose_ms", "impact_ms", "complete_ms", "next_ready_ms")]
        if any(not math.isfinite(v) or v <= 0 for v in values) or values != sorted(values):
            raise ValueError("Invalid native action timing")
    return result


def worker_summary(records, pairs):
    cases, counts = ("branoc", "zhaivra", "woodland-rest"), (0, 1, 2)
    rows = {}
    for record in records:
        key = record["case"], record["workers"], record["pair"]
        if key in rows or key[0] not in cases or key[1] not in counts or not 0 <= key[2] < pairs:
            raise ValueError("Unexpected worker pair")
        rows[key] = record["sample"]
    if len(rows) != len(cases) * len(counts) * pairs:
        raise ValueError("Incomplete worker pairs")
    result = {}
    for case in cases:
        result[case] = {}
        for count in (1, 2):
            fields = ["first_scene_ms", "prepare_ms", "upload_ms"]
            if case != "woodland-rest":
                fields += ["launch_pose_ms", "launch_impact_ms", "launch_complete_ms", "launch_next_ready_ms"]
            def values(workers, field):
                samples = [rows[case, workers, i] for i in range(pairs)]
                if field.startswith("launch_"):
                    part = field.removeprefix("launch_")
                    return [s["first_scene_ms"] + s["action_timing"][part] for s in samples]
                return [s[field] for s in samples]
            result[case][str(count)] = {
                field: {"control_median": statistics.median(values(0, field)),
                        "candidate_median": statistics.median(values(count, field)),
                        **paired_ratio(values(0, field), values(count, field))} for field in fields}
    return result


def workers(args):
    baseline = verify_baseline(args.baseline)
    executable = sha(args.benchmark)
    identity = {"source": source_identity(), "baseline": baseline["files"], "benchmark": executable,
                "data_manifest": sha(args.baseline / "data/game-manifest.json")}
    output = args.run / "results/r3/workers" / uuid.uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    verification = []
    if args.faults:
        for case in ("branoc", "zhaivra", "woodland-rest"):
            reference = None
            for count in (0, 1, 2):
                sample = worker_sample(args.benchmark, args.baseline / "data", case, count, True, True)
                if reference is not None and sample["pixels"] != reference:
                    raise ValueError("Worker pixel identities differ")
                reference = sample["pixels"]
                verification.append(sample)
    records = []
    if tuple(args.counts) != (0, 1, 2) or args.pairs != 5:
        raise ValueError("Worker screen requires 0/1/2 workers and five pairs")
    for case in ("branoc", "zhaivra", "woodland-rest"):
        for pair in range(args.pairs):
            for count in (args.counts if pair % 2 == 0 else reversed(args.counts)):
                records.append({"case": case, "workers": count, "pair": pair,
                                "sample": worker_sample(args.benchmark, args.baseline / "data", case, count)})
    summary = worker_summary(records, args.pairs)
    verify_baseline(args.baseline)
    require_hash(args.benchmark, executable)
    write(output / "workers.json", {"schema": 1, "identity": identity, "records": records,
                                    "verification": verification, "summary": summary,
                                    "conditions": "Fresh hidden SDL processes; OS cache retained; full-set barrier"})
    print("DD_R3|WORKERS|PASS|" + str(output))


def upload_sample(exe, data, case, policy, costs=None):
    args = [exe, "--data", data, "--fixture", FIXTURE, "--case", case, "--seconds", "0",
            "--r3-workers", "2", "--r3-upload", policy]
    if costs:
        args += ["--r3-costs", costs]
    result = json.loads(command(args))
    if result.get("case") != case or result.get("policy") != policy:
        raise ValueError("Upload workload mismatch")
    if policy == "calibrate":
        if not result.get("costs") or any(not math.isfinite(v) or v <= 0 for v in result["costs"].values()):
            raise ValueError("Invalid upload calibration")
    else:
        if (not result.get("renderer_on_main") or not result.get("frames") or
                sum(f["uploads"] for f in result["frames"]) + result["early_count"] != result["jobs"] or
                any(not math.isfinite(result[k]) or result[k] <= 0 for k in
                    ("first_scene_ms", "upload_ms", "max_work_ms", "max_gap_ms", "queue_age_ms"))):
            raise ValueError("Incomplete upload sample")
        if case != "woodland-rest":
            timing = result["action_timing"]
            if not 0 < timing["pose_ms"] <= timing["impact_ms"] <= timing["complete_ms"] <= timing["next_ready_ms"]:
                raise ValueError("Invalid upload action timing")
    return result


def upload_summary(records):
    cases, policies = ("branoc", "zhaivra", "woodland-rest"), ("drain", "one", "adaptive")
    rows = {}
    for r in records:
        key = r["case"], r["policy"], r["pair"]
        if key in rows or key[0] not in cases or key[1] not in policies or not 0 <= key[2] < 5:
            raise ValueError("Unexpected upload pair")
        rows[key] = r["sample"]
    if len(rows) != 45:
        raise ValueError("Incomplete upload screen")
    result = {}
    for case in cases:
        result[case] = {}
        for policy in policies[1:]:
            result[case][policy] = {}
            for field in ("first_scene_ms", "upload_ms", "max_work_ms", "max_gap_ms", "queue_age_ms"):
                control = [rows[case, "drain", i][field] for i in range(5)]
                candidate = [rows[case, policy, i][field] for i in range(5)]
                result[case][policy][field] = {"control_median": statistics.median(control),
                    "candidate_median": statistics.median(candidate), **paired_ratio(control, candidate)}
            result[case][policy]["startup_ms"] = [rows[case, policy, i]["startup_ms"] for i in range(5)]
            result[case][policy]["overruns"] = [rows[case, policy, i]["overruns"] for i in range(5)]
    return result


def uploads(args):
    baseline = verify_baseline(args.baseline)
    executable, replay_exe = sha(args.benchmark), sha(args.replay_check)
    if not args.replay or not args.live or tuple(args.policies) != ("drain", "one", "adaptive"):
        raise ValueError("Upload qualification requires replay and live policies")
    replay = json.loads(command([args.replay_check]))
    if not replay["drain_max_ms"] > replay["one_max_ms"] > replay["adaptive_max_ms"]:
        raise ValueError("Invalid upload replay")
    output = args.run / "results/r3/uploads" / uuid.uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    identity = {"source": source_identity(), "baseline": baseline["files"], "benchmark": executable,
                "replay_executable": replay_exe}
    records, calibrations = [], {}
    for case in ("branoc", "zhaivra", "woodland-rest"):
        calibration = upload_sample(args.benchmark, args.baseline / "data", case, "calibrate")
        costs = output / (case + "-costs.json")
        write(costs, calibration["costs"])
        calibrations[case] = calibration["costs"]
        for pair in range(5):
            for policy in (args.policies if pair % 2 == 0 else reversed(args.policies)):
                records.append({"case": case, "policy": policy, "pair": pair,
                                "sample": upload_sample(args.benchmark, args.baseline / "data", case, policy, costs)})
    summary = upload_summary(records)
    verify_baseline(args.baseline)
    require_hash(args.benchmark, executable); require_hash(args.replay_check, replay_exe)
    write(output / "uploads.json", {"schema": 1, "identity": identity, "replay": replay,
        "calibrations": calibrations, "records": records, "summary": summary})
    print("DD_R3|UPLOADS|PASS|" + str(output))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "assess":
        from r3_assess import main as assess_main
        return assess_main(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "amplification":
        from r3_amplification import main as amplification_main
        return amplification_main(sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("trace")
    for name in ("run", "baseline"):
        p.add_argument("--" + name, required=True, type=Path)
    p.add_argument("--r2", type=Path)
    p.add_argument("--r2-rebuilt", type=Path)
    p.add_argument("--diagnostic", type=Path)
    p.add_argument("--host", choices=("windows", "browser", "both"), default="both")
    p.add_argument("--faults", action="store_true")
    p.add_argument("--action-timing", action="store_true")
    p = sub.add_parser("uploads")
    for name in ("run", "baseline", "benchmark", "replay-check"):
        p.add_argument("--" + name, required=True, type=Path)
    p.add_argument("--policies", nargs="+", default=["drain", "one", "adaptive"])
    p.add_argument("--replay", action="store_true")
    p.add_argument("--live", action="store_true")
    p.add_argument("--faults", action="store_true")
    p = sub.add_parser("browser")
    for name in ("run", "baseline", "r2"):
        p.add_argument("--" + name, required=True, type=Path)
    p.add_argument("--pairs", type=int, default=5)
    p.add_argument("--faults", action="store_true")
    p.add_argument("--atlas-identity")
    p = sub.add_parser("workers")
    for name in ("run", "baseline", "benchmark"):
        p.add_argument("--" + name, required=True, type=Path)
    p.add_argument("--counts", type=int, nargs="+", default=[0, 1, 2])
    p.add_argument("--pairs", type=int, default=5)
    p.add_argument("--faults", action="store_true")
    p = sub.add_parser("schedule")
    for name in ("run", "baseline"):
        p.add_argument("--" + name, required=True, type=Path)
    p.add_argument("--host", choices=("browser", "windows"), required=True)
    p.add_argument("--benchmark", type=Path)
    p.add_argument("--policy-test", type=Path)
    p.add_argument("--upload", choices=("one", "adaptive"), default="one")
    p.add_argument("--zero-dwell", action="store_true")
    p.add_argument("--wrong-prediction", action="store_true")
    p.add_argument("--faults", action="store_true")
    args = parser.parse_args()
    try:
        for name in ("run", "baseline", "r2", "r2_rebuilt", "diagnostic"):
            path = getattr(args, name, None)
            if path is not None:
                if not path.is_absolute() or not path.exists():
                    raise ValueError("Expected existing absolute path: " + name)
                setattr(args, name, path.resolve())
        if args.command == "schedule":
            if not args.zero_dwell or not args.wrong_prediction:
                raise ValueError("Schedule qualification requires zero dwell and wrong prediction")
            from r3_schedule import collect
            collect(args)
        elif args.command == "uploads":
            for path in (args.benchmark, args.replay_check):
                if not path.is_absolute() or not path.is_file():
                    raise ValueError("Expected absolute executable")
            uploads(args)
        elif args.command == "workers":
            if not args.benchmark.is_absolute() or not args.benchmark.is_file():
                raise ValueError("Expected absolute benchmark executable")
            workers(args)
        elif args.command == "browser":
            browser(args)
        else:
            trace(args)
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        print("DD_R3|INCOMPLETE|" + str(error), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
