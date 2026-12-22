"""R4 qualification driver. Incomplete evidence never qualifies a live candidate."""

import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

from p6 import FIXTURE, ROOT, command, directory, paired_ratio, percentile, sha, verify_baseline, write
from r3 import digest, source_identity


class Incomplete(ValueError):
    pass


class MeasuredFailure(ValueError):
    pass


def marker(output, prefix):
    matches = [line.split(prefix, 1)[1].strip() for line in output.splitlines() if prefix in line]
    if len(matches) != 1:
        raise MeasuredFailure("Expected exactly one " + prefix)
    return matches[0]


def native_env(policy, representation="canonical", upload=None, fault=None):
    env = {k: v for k, v in os.environ.items() if k not in
           ("DD_RESOURCE_POLICY", "DD_RESOURCE_REPRESENTATION", "DD_RESOURCE_UPLOAD",
            "DD_RESOURCE_WORKERS", "DD_RESOURCE_CONTROL_MIB", "DD_R4_DELAY")}
    env.update(DD_RESOURCE_POLICY=policy, DD_RESOURCE_REPRESENTATION=representation)
    if upload:
        env["DD_RESOURCE_UPLOAD"] = upload
    if fault:
        env["DD_R4_DELAY"] = fault
    if policy == "queued-full":
        env["DD_RESOURCE_CONTROL_MIB"] = "768"
    return env


def live_sample(exe, data, output, representation, starter, policy="queued-full", upload=None, fault=None):
    with tempfile.TemporaryDirectory(prefix="profile-", dir=output) as profile:
        env = native_env(policy, representation, upload, fault)
        run = subprocess.run([str(exe), "--data", str(data), "--profile-dir", profile, "--r4-probe", starter],
                             capture_output=True, text=True, env=env, timeout=60)
    log = run.stdout + "\n" + run.stderr
    if fault:
        if run.returncode or "DD_R4|FAULT|" + fault not in log:
            raise MeasuredFailure("Native fault not exercised: " + fault)
        if fault == "timeout":
            marker(log, "DD_R4|TIMEOUT_RECOVERY|PASS|no-resubmit")
            return {"starter": starter, "fault": fault, "recovered": True}
    if run.returncode or "DD_R4|RESOURCE_ERROR" in log or "DD_R4|RESOURCE_FALLBACK" in log:
        raise MeasuredFailure("Live native probe failed: " + representation + "/" + starter)
    workers = "0-workers" if policy == "original" else "2-workers"
    if "DD_R4|RESOURCE_MODE|" + policy + "|" + representation + "|" + workers not in log:
        raise MeasuredFailure("Requested native resource selector was not active")
    row = json.loads(marker(log, "DD_R4|LIVE_SAMPLE|"))
    if (row.get("starter") != starter or row.get("seed") != 431 or row.get("fallbacks") != 0 or
            not row.get("intent") or any(not isinstance(row.get(k), (int, float)) or
            not math.isfinite(row[k]) or row[k] <= 0 for k in
            ("first_scene_ms", "dispatch_ms", "pose_ms", "complete_ms", "next_ready_ms",
             "peak_texture_bytes", "process_peak_bytes", "uploads", "draws")) or
            (policy != "original" and row.get("peak_reserved_bytes", 0) <= 0) or
            row["first_scene_ms"] > row["dispatch_ms"] or
            not row["pose_ms"] <= row.get("impact_ms", 0) <= row["complete_ms"] <= row["next_ready_ms"] or
            (fault and not row.get("fault_injected"))):
        raise MeasuredFailure("Invalid live native measurements")
    if fault:
        row["fault"] = fault
    return row


def native_journey(exe, data, output, starter, policy, upload=None):
    with tempfile.TemporaryDirectory(prefix="journey-", dir=output) as profile:
        run = subprocess.run([str(exe), "--data", str(data), "--profile-dir", profile, "--journey", starter],
                             capture_output=True, text=True, env=native_env(policy, upload=upload), timeout=240)
        log = run.stdout + "\n" + run.stderr
        if (run.returncode or "DD_NATIVE|JOURNEY|" + starter + "|HUB" not in log or
                "DD_R4|RESOURCE_ERROR" in log or "DD_R4|RESOURCE_FALLBACK" in log):
            raise MeasuredFailure("Native journey failed: " + starter + "/" + policy)
        receipt = json.loads(marker(log, "DD_R4|JOURNEY_RECEIPT|"))
        profile_file = Path(profile) / "profile.json"
        if not profile_file.is_file() or not receipt["saved_rests"] or receipt["fallbacks"]:
            raise MeasuredFailure("Journey did not exercise a clean saved Rest")
        envelope = json.loads(profile_file.read_text(encoding="utf-8"))
        # Profile identity and timestamps belong to the local store, not the gameplay payload.
        payload = envelope.get("payload", envelope.get("save_document"))
        if not isinstance(payload, dict):
            raise MeasuredFailure("Unrecognized saved gameplay document")
        return {**receipt, "save": digest(payload), "policy": policy}


def native(args):
    run, baseline = directory(args.run), directory(args.baseline)
    control = verify_baseline(baseline)
    data = directory(args.data or run / "data")
    exe = run / "win/dd-native-game-smoke.exe"
    if not exe.is_file():
        raise Incomplete("Native proof client is missing")
    identity = source_identity()
    output = run / "results/r4/native" / uuid.uuid4().hex
    output.mkdir(parents=True)
    evidence = {"schema": 1, "source": identity, "baseline_revision": control["revision"],
                "artifacts": {exe.name: sha(exe), "game_manifest": sha(data / "game-manifest.json")},
                "journeys": [], "samples": [], "faults": []}
    try:
        for starter in args.starters:
            reference = None
            for policy in ("queued-full", "visible", "deadline"):
                row = native_journey(exe, data, output, starter, policy, "one")
                comparable = {k: row[k] for k in ("commands", "batches", "view", "save", "saved_rests")}
                if reference is not None and reference != comparable:
                    raise MeasuredFailure("Native journey state changed: " + starter + "/" + policy)
                reference = comparable
                evidence["journeys"].append(row)
                if args.live:
                    evidence["samples"].append({"policy": policy, **live_sample(
                        exe, data, output, "canonical", starter, policy, "one")})
            if args.faults:
                for fault in ("opening", "late", "timeout"):
                    evidence["faults"].append({"policy": "deadline", **live_sample(
                        exe, data, output, "canonical", starter, "deadline", "one", fault)})
        if identity != source_identity():
            raise ValueError("Source changed during native qualification")
        verify_baseline(baseline)
        evidence["status"] = "pass"
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        evidence.update(status="failed", error=type(error).__name__)
        write(output / "native.json", evidence)
        raise
    write(output / "native.json", evidence)
    print("DD_R4|NATIVE_QUALIFICATION|PASS|" + str(output))


def page_inventory(data, representation):
    native = json.loads((data / "presentation-proof/assets.native.json").read_text(encoding="utf-8"))
    if representation == "canonical":
        pages = {a["sha256"]: (a["width"], a["height"], a["encoded_bytes"]) for a in native.values()}
        logical = sum(a["width"] * a["height"] * 4 for a in native.values())
    else:
        manifest = json.loads((data / "presentation-assets/manifest.json").read_text(encoding="utf-8"))
        if manifest.get("representation") != representation:
            raise ValueError("Packed representation mismatch")
        pages = {key: (*a["size"], a["bytes"]) for key, a in manifest["artifacts"].items()}
        logical = sum(a["width"] * a["height"] * 4 for a in native.values())
    resident = sum(w * h * 4 for w, h, _ in pages.values())
    return {"clips": len(native), "pages": len(pages), "logical_source_bytes": logical,
            "physical_rgba_bytes": resident, "encoded_bytes": sum(b for _, _, b in pages.values()),
            "physical_to_source_ratio": resident / logical}


def pages(args):
    run, baseline = directory(args.run), directory(args.baseline)
    control = verify_baseline(baseline)
    if args.pairs < 1 or len(set(args.representations)) != len(args.representations):
        raise ValueError("Invalid page comparison")
    paths = {rep: directory(getattr(args, rep + "_data") or run / ("data" if rep == "canonical" else rep + "-data"))
             for rep in args.representations}
    exe, test = run / "win/dd-native-game-smoke.exe", run / "win/dd-native-pages-test.exe"
    if not exe.is_file() or not test.is_file():
        raise Incomplete("Missing native page artifacts")
    identity = source_identity()
    output = run / "results/r4/pages" / uuid.uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    evidence = {"schema": 1, "source": identity, "baseline_revision": control["revision"],
                "artifacts": {exe.name: sha(exe), test.name: sha(test)}, "inventory": {}, "checks": {}, "samples": []}
    try:
        for rep, data in paths.items():
            evidence["inventory"][rep] = page_inventory(data, rep)
            evidence["inventory"][rep]["game_manifest_sha256"] = sha(data / "game-manifest.json")
            check = command([test, data, rep])
            if "DD_R4|PAGES|PASS|" + rep not in check:
                raise MeasuredFailure("Missing page correctness marker")
            evidence["checks"][rep] = marker(check, "DD_R4|PAGES|PASS|")
        if args.faults:
            check = command([run / "win/dd-native-delivery-test.exe"])
            if "DD_R4|DELIVERY|PASS" not in check:
                raise MeasuredFailure("Delivery faults not qualified")
        intents = {}
        reps = list(paths)
        for starter in ("branoc", "zhaivra"):
            for pair in range(args.pairs):
                order = reps[pair % len(reps):] + reps[:pair % len(reps)]
                if pair % 2:
                    order = list(reversed(order))
                for rep in order:
                    row = live_sample(exe, paths[rep], output, rep, starter)
                    if starter in intents and intents[starter] != row["intent"]:
                        raise MeasuredFailure("Live page comparison changed the accepted intent")
                    intents[starter] = row["intent"]
                    evidence["samples"].append({"representation": rep, "pair": pair, **row})
        evidence["ratios"] = {}
        if "canonical" in paths:
            for starter in ("branoc", "zhaivra"):
                for rep in reps:
                    if rep == "canonical":
                        continue
                    def values(arm, field):
                        return [next(r[field] for r in evidence["samples"] if r["starter"] == starter and
                                     r["representation"] == arm and r["pair"] == i) for i in range(args.pairs)]
                    evidence["ratios"][starter + "/" + rep] = {
                        field: paired_ratio(values("canonical", field), values(rep, field))
                        for field in ("first_scene_ms", "dispatch_ms", "pose_ms", "next_ready_ms",
                                      "peak_texture_bytes", "process_peak_bytes")}
        if identity != source_identity():
            raise ValueError("Source changed during page qualification")
        verify_baseline(baseline)
        evidence["status"] = "pass"
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        evidence["status"] = "failed"
        evidence["error"] = type(error).__name__
        write(output / "pages.json", evidence)
        raise
    write(output / "pages.json", evidence)
    print("DD_R4|PAGES_QUALIFICATION|PASS|" + str(output))


def export_pages(args):
    evidence = json.loads(args.input.read_text(encoding="utf-8"))
    if (evidence.get("schema") != 1 or evidence.get("status") != "pass" or
            set(evidence.get("inventory", {})) != {"canonical", "atlas", "grouped"} or
            len(evidence.get("samples", [])) < 6):
        raise ValueError("Incomplete page evidence")
    # Publish only reproducible identities and measured fields, never local paths.
    fields = ("representation", "pair", "starter", "seed", "intent", "first_scene_ms", "dispatch_ms",
              "pose_ms", "complete_ms", "next_ready_ms", "peak_texture_bytes", "peak_reserved_bytes",
              "process_peak_bytes", "uploads", "draws", "fallbacks")
    clean = {key: evidence[key] for key in ("schema", "status", "source", "baseline_revision",
                                             "artifacts", "inventory", "checks", "ratios")}
    clean["samples"] = [{key: row[key] for key in fields} for row in evidence["samples"]]
    if any("\\" in str(value) or "/" in str(value) for value in clean["checks"].values()):
        raise ValueError("Nonportable check evidence")
    write(args.out, clean)
    print("DD_R4|PAGES_EXPORT|PASS")


def export_native(args):
    runs = [json.loads(path.read_text(encoding="utf-8")) for path in args.input]
    if not runs or any(r.get("schema") != 1 or r.get("status") != "pass" for r in runs):
        raise ValueError("Incomplete native evidence")
    first = runs[0]
    if any(any(r[k] != first[k] for k in ("source", "baseline_revision", "artifacts")) for r in runs):
        raise ValueError("Mixed native artifacts")
    samples = [row for run in runs for row in run["samples"]]
    journeys = [row for run in runs for row in run["journeys"]]
    faults = [row for run in runs for row in run["faults"]]
    for starter in ("branoc", "zhaivra"):
        for rows in (samples, journeys):
            if sorted(row["policy"] for row in rows if row["starter"] == starter) != ["deadline", "queued-full", "visible"]:
                raise ValueError("Missing or duplicate native arm")
        if sorted(row["fault"] for row in faults if row["starter"] == starter) != ["late", "opening", "timeout"]:
            raise ValueError("Missing native fault")
        comparable = [{k: row[k] for k in ("commands", "batches", "view", "save", "saved_rests")}
                      for row in journeys if row["starter"] == starter]
        if any(row != comparable[0] for row in comparable[1:]):
            raise ValueError("Native journey mismatch")
    clean = {k: first[k] for k in ("schema", "status", "source", "baseline_revision", "artifacts")}
    clean.update(samples=samples, journeys=journeys, faults=faults)
    if "\\" in json.dumps(clean) or any("/" in key for key in clean["artifacts"]):
        raise ValueError("Nonportable native evidence")
    write(args.out, clean)
    print("DD_R4|NATIVE_EXPORT|PASS")


def browser_rows(raw, *, faults=False, trace=True):
    if raw.get("schema") != 1 or not raw.get("records"):
        raise Incomplete("Missing browser observations")
    rows, outcomes = {}, {}
    for row in raw["records"]:
        key = (row.get("starter"), row.get("arm", row.get("policy")), row.get("pair"))
        if (key in rows or key[0] not in ("branoc", "zhaivra") or
                key[1] not in ("legacy", "original", "original-drift", "full", "visible", "deadline") or
                row.get("effective") != ("original" if key[1] == "original-drift" else key[1]) or
                row.get("fallback") != 0 or row.get("accepted") != 1):
            raise MeasuredFailure("Invalid browser selector or duplicate observation")
        if key[0] in outcomes and outcomes[key[0]] != row.get("outcome"):
            raise MeasuredFailure("Browser gameplay outcomes differ")
        outcomes[key[0]] = row.get("outcome")
        if not outcomes[key[0]] or row.get("trace") != trace or row.get("next_ready_ms", 0) <= 0:
            raise MeasuredFailure("Invalid browser timing")
        events = row.get("events", [])
        if trace:
            if not all(any(e.get("type") == kind for e in events) for kind in ("scene-ready", "dispatch", "cue", "complete")):
                raise MeasuredFailure("Missing browser lifecycle marker")
            if any(e.get("type") == "fallback" for e in events):
                raise MeasuredFailure("Browser fallback is not qualification")
            frames = [e["time"] for e in events if e.get("type") == "raf" and row["input_at"] <= e["at"] <= row["ready_at"]]
            gaps = [b-a for a, b in zip(frames, frames[1:])]
            if not gaps or any(g <= 0 for g in gaps):
                raise MeasuredFailure("Missing continuous browser frame trace")
            row = {**row, "frame_gaps_ms": gaps, "frame_p95_ms": percentile(gaps, 95),
                   "frame_p99_ms": percentile(gaps, 99),
                   "sample_p95_ms": percentile([e["end"]-e["start"] for e in events if e.get("type") == "wasm-sample"], 95)
                   if any(e.get("type") == "wasm-sample" for e in events) else None,
                   "longtasks": sum(e.get("type") == "longtask" for e in events)}
        rows[key] = {k: v for k, v in row.items() if k != "events"}
    if faults:
        checks = {row.get("fault"): row for row in raw.get("checks", [])}
        if set(checks) != {"block", "late", "corrupt"}:
            raise Incomplete("Browser fault evidence incomplete")
        if (checks["block"].get("max_gap_ms", 0) < 80 or not checks["late"].get("holds") or
                max(checks["late"]["holds"]) < 250 or checks["corrupt"].get("fallback") != 1):
            raise MeasuredFailure("Browser fault evidence failed")
    return rows


def browser_site(run, site):
    candidate = directory(site) if site else run / "site"
    if not (candidate / "presentation-proof/manifest.json").is_file():
        raise Incomplete("Built browser site with presentation proof is missing; supply --site")
    for name in ("presentation_client.mjs", "presentation_delivery.mjs", "presentation_wasm.mjs",
                 "deadline_schedule.mjs", "verified_images.mjs", "battle.mjs", "batch_projection.mjs"):
        if sha(candidate / "woodland" / name) != sha(ROOT / "web/play/woodland" / name):
            raise ValueError("Browser site does not match source: " + name)
    for name in ("deadline_queue.mjs", "verified_images.mjs", "select_resource_uses.mjs", "batch_preparation.mjs"):
        if sha(candidate / "resources" / name) != sha(ROOT / "web/play/resources" / name):
            raise ValueError("Browser resource pipeline does not match source: " + name)
    manifest = json.loads((candidate / "presentation-proof/manifest.json").read_text(encoding="utf-8"))
    for name, expected in manifest["files"].items():
        if sha(candidate / "presentation-proof" / name) != expected:
            raise ValueError("Browser proof digest mismatch: " + name)
    return candidate


def export_browser(args):
    evidence = json.loads(args.input.read_text(encoding="utf-8"))
    if (evidence.get("schema") != 1 or evidence.get("status") != "pass" or
            [r.get("packaged") for r in evidence.get("runs", [])] != [False, True]):
        raise Incomplete("Both live and packaged browser results are required")
    site = browser_site(args.input.parent, args.site)
    if evidence["manifest"] != sha(site / "presentation-proof/manifest.json"):
        raise ValueError("Browser manifest changed")
    for run in evidence["runs"]:
        if ({r["starter"] for r in run["rows"]} != {"branoc", "zhaivra"} or
                any(r["effective"] != "deadline" or r["fallback"] for r in run["rows"]) or
                {r["fault"] for r in run["checks"]} != {"block", "late", "corrupt"}):
            raise MeasuredFailure("Incomplete browser arms or fault checks")
    evidence["artifacts"] = {name: sha(site / "woodland" / name) for name in
        ("presentation_client.mjs", "presentation_delivery.mjs", "presentation_wasm.mjs",
         "deadline_schedule.mjs", "verified_images.mjs", "battle.mjs", "batch_projection.mjs")}
    evidence["artifacts"].update({"resources/" + name: sha(site / "resources" / name) for name in
        ("deadline_queue.mjs", "verified_images.mjs", "select_resource_uses.mjs", "batch_preparation.mjs")})
    write(args.out, evidence)
    print("DD_R4|BROWSER_EXPORT|PASS")


def run_browser(site, output, policies, pairs=1, packaged=False, trace=True, faults=False, lifecycle=False, journeys=False):
    cmd = ["node", ROOT / "tests_graphics/r4_browser_smoke.mjs", site, output,
           "--policies=" + ",".join(policies), "--pairs=" + str(pairs)]
    if packaged: cmd.append("--packaged")
    if not trace: cmd.append("--no-trace")
    if faults: cmd.append("--faults")
    if lifecycle: cmd.append("--lifecycle")
    if journeys: cmd.append("--journey")
    try:
        result = subprocess.run([str(a) for a in cmd], check=True, capture_output=True, text=True,
                                timeout=3600 if pairs > 1 or journeys else 900)
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or error.stdout or "no diagnostic output")[-2000:]
        raise MeasuredFailure("Live browser qualification failed: " + detail.replace(str(ROOT), "<root>")) from error
    raw = json.loads(output.read_text(encoding="utf-8"))
    rows = browser_rows(raw, faults=faults, trace=trace)
    expected = {(s, p, i) for s in ("branoc", "zhaivra") for p in policies for i in range(pairs)}
    if set(rows) != expected:
        raise Incomplete("Missing browser arms")
    if journeys and {j["starter"] for j in raw.get("journeys", []) if j.get("hub")} != {
            "branoc", "azhvielle", "zhaivra", "joruun"}:
        raise Incomplete("Incomplete browser journeys")
    return raw, rows, result.stdout


def browser(args):
    run, baseline = directory(args.run), directory(args.baseline)
    control = verify_baseline(baseline)
    site = browser_site(run, args.site)
    identity = source_identity()
    output = run / "results/r4/browser" / uuid.uuid4().hex
    output.mkdir(parents=True)
    evidence = {"schema": 1, "source": identity, "baseline_revision": control["revision"],
                "manifest": sha(site / "presentation-proof/manifest.json"), "runs": []}
    try:
        for packaged in ((False, True) if args.packaged else (False,)):
            raw, rows, _ = run_browser(site, output / ("packaged.json" if packaged else "live.json"),
                                       ("deadline",), packaged=packaged, faults=args.faults,
                                       lifecycle=not packaged, journeys=args.journeys and not packaged)
            evidence["runs"].append({"packaged": packaged, "rows": list(rows.values()),
                                     "checks": [{k: v for k, v in c.items() if k != "events"} for c in raw["checks"]],
                                     "journeys": raw.get("journeys", [])})
        if identity != source_identity(): raise ValueError("Source changed during browser qualification")
        verify_baseline(baseline); evidence["status"] = "pass"
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        evidence.update(status="failed", error=type(error).__name__)
        write(output / "browser.json", evidence); raise
    write(output / "browser.json", evidence)
    print("DD_R4|BROWSER_QUALIFICATION|PASS|" + str(output))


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
    p = sub.add_parser("pages")
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--baseline", type=Path, required=True)
    p.add_argument("--representations", nargs="+", choices=("canonical", "atlas", "grouped"),
                   default=("canonical", "atlas", "grouped"))
    for rep in ("canonical", "atlas", "grouped"):
        p.add_argument("--" + rep + "-data", type=Path)
    p.add_argument("--faults", action="store_true")
    p.add_argument("--pairs", type=int, default=5)
    n = sub.add_parser("native")
    n.add_argument("--run", type=Path, required=True)
    n.add_argument("--baseline", type=Path, required=True)
    n.add_argument("--data", type=Path)
    n.add_argument("--starters", nargs="+", choices=("branoc", "zhaivra"), default=("branoc", "zhaivra"))
    n.add_argument("--live", action="store_true")
    n.add_argument("--zero-dwell", action="store_true", help="Dispatch at the first eligible frame (the live default)")
    n.add_argument("--faults", action="store_true")
    b = sub.add_parser("browser")
    b.add_argument("--run", type=Path, required=True)
    b.add_argument("--baseline", type=Path, required=True)
    b.add_argument("--site", type=Path)
    b.add_argument("--live", action="store_true")
    b.add_argument("--packaged", action="store_true")
    b.add_argument("--trace-gaps", action="store_true")
    b.add_argument("--faults", action="store_true")
    b.add_argument("--journeys", action="store_true")
    e = sub.add_parser("export-pages")
    e.add_argument("--input", type=Path, required=True)
    e.add_argument("--out", type=Path, required=True)
    e = sub.add_parser("export-native")
    e.add_argument("--input", type=Path, nargs="+", required=True)
    e.add_argument("--out", type=Path, required=True)
    e = sub.add_parser("export-browser")
    e.add_argument("--input", type=Path, required=True)
    e.add_argument("--site", type=Path, required=True)
    e.add_argument("--out", type=Path, required=True)
    import r4_stages
    r4_stages.configure(sub)
    args = parser.parse_args()
    try:
        if args.command in ("screen", "select", "controller", "qualify", "assess"):
            return r4_stages.execute(args, sys.modules[__name__])
        {"delivery": delivery, "pages": pages, "native": native, "browser": browser, "export-pages": export_pages,
         "export-native": export_native, "export-browser": export_browser}[args.command](args)
    except Incomplete as error:
        print("DD_R4|INCOMPLETE|" + str(error), file=sys.stderr)
        return 2
    except MeasuredFailure as error:
        print("DD_R4|FAIL|" + str(error), file=sys.stderr)
        return 1
    except (ValueError, subprocess.SubprocessError, OSError) as error:
        print("DD_R4|FAIL|" + str(error), file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
