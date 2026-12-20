"""Live R4 screening, qualification and evidence disposition."""

import json
import os
from collections import deque
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import uuid

from p6 import ROOT, command, directory, sha, site as control_site, verify_baseline, write
from r3 import digest, source_identity
from r4_gates import ARMS, STARTERS, cold_gate, disposition, integrity, screen as screen_gates


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def code_identity():
    names = checked(["git", "ls-files", "--cached", "--others", "--exclude-standard", "--",
                     "native", "presentation/src", "presentation/tests", "tests_graphics", "web/play/woodland"]).splitlines()
    return digest({name: sha(ROOT / name) for name in sorted(set(names)) if (ROOT / name).is_file()})


def fresh(run, stage, host):
    out = run / "results/r4" / stage / host / uuid.uuid4().hex
    out.mkdir(parents=True)
    return out


def checked(args, **kwargs):
    return command(args, cwd=ROOT, timeout=kwargs.pop("timeout", 3600), **kwargs)


def native_journey(api, baseline, run, data, out, starter, arm):
    """Time a real journey through the first Rest and into the Hub."""
    legacy = arm == "legacy"
    exe = (baseline / "win-default/dd-native-game-smoke.exe" if legacy else run / "win/dd-native-game-smoke.exe")
    data = baseline / "data" if legacy else data
    if legacy and (not exe.is_file() or "DD_PRESENTATION_PROOF:BOOL=FALSE" not in
                   (baseline / "win-default/CMakeCache.txt").read_text(encoding="utf-8")):
        raise ValueError("Missing proof-disabled historical control")
    policy = {"full": "queued-full", "original-drift": "original"}.get(arm, arm)
    with tempfile.TemporaryDirectory(dir=out) as profile:
        env = ({k: v for k, v in os.environ.items() if not k.startswith("DD_RESOURCE_")} if legacy else
               api.native_env(policy, upload=None if policy == "original" else "one"))
        start, first, rest, hub, receipt = time.perf_counter(), None, None, False, None
        tail = deque(maxlen=8)
        with subprocess.Popen([str(exe), "--data", str(data), "--profile-dir", profile,
                               "--journey", starter], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, errors="replace", env=env) as process:
            timer = threading.Timer(300, process.kill)
            timer.start()
            try:
                for line in process.stdout:
                    tail.append(line.strip())
                    if "DD_NATIVE|JOURNEY_NODE|" + starter + "|surface_goblin_solo|" in line and first is None:
                        first = (time.perf_counter() - start) * 1000
                    if "DD_NATIVE|JOURNEY_NODE|" + starter + "|surface_rest_" in line and rest is None:
                        rest = (time.perf_counter() - start) * 1000
                    if "DD_R4|JOURNEY_RECEIPT|" in line:
                        receipt = json.loads(line.split("DD_R4|JOURNEY_RECEIPT|", 1)[1].strip())
                    if "DD_R4|RESOURCE_ERROR" in line or "DD_R4|RESOURCE_FALLBACK" in line:
                        raise ValueError("Native journey fell back")
                    hub |= "DD_NATIVE|JOURNEY|" + starter + "|HUB" in line
                code = process.wait()
            finally:
                timer.cancel()
        if code or not hub or first is None or rest is None:
            raise ValueError(f"Native journey did not reach the first scene, Rest and Hub: exit={code}, "
                             f"first={first is not None}, rest={rest is not None}, hub={hub}, tail={list(tail)}")
        save = Path(profile) / "profile.json"
        if not legacy and (not receipt or not receipt.get("saved_rests") or receipt.get("fallbacks") or not save.is_file()):
            raise ValueError(f"Native journey did not preserve a saved Rest: receipt={receipt is not None}, "
                             f"rests={receipt and receipt.get('saved_rests')}, "
                             f"fallbacks={receipt and receipt.get('fallbacks')}, save={save.is_file()}")
        if not legacy:
            envelope = read(save)
            receipt["save"] = digest(envelope.get("payload", envelope.get("save_document")))
    return {"starter": starter, "arm": arm, "first_scene_ms": first, "rest_ready_ms": rest,
            "journey_ms": (time.perf_counter()-start)*1000, "hub": True, "recovered": True, "receipt": receipt}


def visual(api, run, data, site, out, mutations):
    env = dict(os.environ, DD_TEST_PYTHON=sys.executable)
    checker = run / "core/dd-present-check.exe"
    bench = run / "win/dd-native-presentation-benchmark.exe"
    proof = site / "presentation-proof"
    log = checked(["node", "tests_graphics/presentation_wasm_smoke.mjs", site, proof,
                   out / "browser-visual", "--require-built-module"], env=env)
    if "WASM_PARITY|PASS" not in log or "WASM_LIVE|PASS|branoc" not in log or "WASM_LIVE|PASS|zhaivra" not in log:
        raise ValueError("Browser parity or live visual check missing")
    native_env = dict(env, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software")
    times = {"branoc": 1540, "zhaivra": 730, "woodland-rest": 0}
    for case, stamp in times.items():
        for width in (1280, 1920):
            height = width*9//16
            checked([bench, "--data", data, "--fixture", ROOT / "presentation/tests/fixtures/browser-reference.inputs.json",
                     "--mode", "proof", "--seconds", "0", "--case", case, "--sample-ms", str(stamp),
                     "--width", str(width), "--height", str(height), "--capture", out / f"sdl-{case}-{width}x{height}.png"],
                    env=native_env)
    checked([bench, "--data", data, "--fixture", ROOT / "presentation/tests/fixtures/browser-reference.inputs.json",
             "--mode", "proof", "--seconds", "0", "--case", "branoc", "--sample-ms", "1540", "--width", "1280",
             "--height", "720", "--shift-actor-px", "2", "--capture", out / "shift.png"], env=native_env)
    checked(["node", "tests_graphics/presentation_visual_compare.mjs", out / "browser-visual", out / "sdl",
             out / "visual-diff", out / "shift.png"], env=env)
    if mutations:
        checked([sys.executable, "presentation/tests/make_mutations.py", "--wasm", proof, "--output", out / "mutations"])
        log = checked(["node", "tests_graphics/presentation_wasm_smoke.mjs", site, proof, out / "negative",
                       "--mutations", out / "mutations", checker, "--require-built-module"], env=env)
        if "SHARED_EDIT|PASS" not in log:
            raise ValueError("Mutation check missing")
    return {"parity": "pass", "live": "pass", "visual": "pass", "mutations": "pass" if mutations else "incomplete",
            "visual_metrics": read(out / "visual-diff/metrics.json"), "checker_sha256": sha(checker)}


def browser_screen(api, site, baseline, out, pairs, trace):
    env = dict(os.environ, DD_TEST_PYTHON=sys.executable)
    args = ["node", ROOT / "tests_graphics/r4_browser_smoke.mjs", site, out,
            "--screen", "--pairs=" + str(pairs), "--baseline-site=" + str(control_site(baseline))]
    if not trace:
        args.append("--no-trace")
    try:
        checked(args, env=env, timeout=10800)
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or error.stdout or "no output")[-1600:].replace(str(ROOT), "<root>")
        raise api.MeasuredFailure("Browser screen failed: " + detail) from error
    raw = read(out)
    errors = [{k: r[k] for k in ("starter", "arm", "pair", "error")} for r in raw["records"] if r.get("error")]
    for row in errors:
        row["error"] = row["error"].replace(str(ROOT), "<root>")
    historical = [r for r in raw["records"] if r["arm"] == "legacy" and not r.get("error")]
    current = [r for r in raw["records"] if r["arm"] != "legacy" and not r.get("error")]
    old = api.browser_rows({**raw, "records": historical}, trace=False)
    new = api.browser_rows({**raw, "records": current}, trace=trace)
    for (starter, _, _), row in old.items():
        if row["outcome"] != next(r["outcome"] for (s, _, _), r in new.items() if s == starter):
            raise api.MeasuredFailure("Historical browser gameplay differs")
    rows = list(old.values()) + list(new.values()) + errors
    if trace:
        for row in rows:
            if row["arm"] != "legacy" and not row.get("error"):
                gaps = row["frame_gaps_ms"]
                row["refresh_ms"] = sorted(gaps)[len(gaps)//2]
    return rows, raw["rests"]


def browser_preflight(site, out):
    """Reject a selector that falls back during a real campaign before timing it."""
    env = dict(os.environ, DD_TEST_PYTHON=sys.executable)
    results = {}
    for policy in ("visible", "deadline"):
        results[policy] = []
        for starter in STARTERS:
            args = ["node", "tests_graphics/r4_browser_smoke.mjs", site, out / (policy + "-" + starter + ".json"),
                    "--journey-only", "--journey-policy=" + policy, "--starters=" + starter]
            run = subprocess.run([str(a) for a in args], cwd=ROOT, env=env, capture_output=True,
                                 text=True, timeout=900)
            failures = [line.replace(str(ROOT), "<root>")[:500] for line in run.stdout.splitlines()
                        if "DD_R4|JOURNEY_FALLBACK|" in line]
            status = "pass" if run.returncode == 0 else "fail" if failures else "incomplete"
            results[policy].append({"starter": starter, "status": status, "exit": run.returncode, "fallbacks": failures})
            if status != "pass":
                break
    return results


def preflight_result(results):
    candidates = {}
    for policy in ("visible", "deadline"):
        rows = results.get(policy, [])
        failed = any(r["status"] == "fail" and r.get("fallbacks") for r in rows)
        candidates[policy] = {"status": "rejected" if failed else "incomplete", "reasons":
                              ["Live journey fell back"] if failed else ["Five-pair screen not completed"]}
    candidates["full"] = {"status": "not-screened", "reasons": ["Control only"]}
    return {"comparisons": {}, "candidates": candidates}


def report_result(report):
    if report.get("status") == "rejected":
        return preflight_result(report["preflight"])
    if report.get("status") != "measured":
        raise ValueError("Incomplete screen")
    return screen_gates(report["host"], report["samples"], report["rests"], report["pairs"])


def screen(args, api):
    if not args.full_screen:
        raise api.Incomplete("Campaign screen deferred; use r4_browser_residency for isolated development checks")
    run, baseline = directory(args.run), directory(args.baseline)
    control = verify_baseline(baseline)
    if args.pairs < 5 or not args.live:
        raise ValueError("A live screen requires at least five pairs")
    data = directory(args.data or run / "data")
    site = api.browser_site(run, args.site) if args.host == "browser" or args.visual else None
    identity = source_identity()
    out = fresh(run, "screen", args.host)
    evidence = {"schema": 1, "host": args.host, "source": identity, "code": code_identity(), "baseline_revision": control["revision"],
                "pairs": args.pairs, "artifacts": {}, "checks": {}, "samples": [], "rests": []}
    try:
        if args.host == "windows":
            exe = run / "win/dd-native-game-smoke.exe"
            evidence["artifacts"] = {"client": sha(exe), "data": sha(data / "game-manifest.json"),
                "legacy": sha(baseline / "win-default/dd-native-game-smoke.exe"),
                "legacy_data": sha(baseline / "data/game-manifest.json")}
            for index, starter in enumerate(STARTERS):
                for pair in range(args.pairs):
                    arms = list(ARMS)
                    if (index+pair) % 2:
                        arms.reverse()
                    for arm in arms:
                        try:
                            journey = native_journey(api, baseline, run, data, out, starter, arm)
                            evidence["rests"].append({**journey, "pair": pair})
                            if arm == "legacy":
                                row = journey
                            else:
                                policy = {"full": "queued-full", "original-drift": "original"}.get(arm, arm)
                                row = api.live_sample(exe, data, out, "canonical", starter, policy,
                                                      None if policy == "original" else "one")
                        except (ValueError, api.MeasuredFailure, subprocess.SubprocessError) as error:
                            message = str(error).replace(str(ROOT), "<root>")[:500]
                            row = {"error": message}
                            if not any(r["starter"] == starter and r["arm"] == arm and r["pair"] == pair for r in evidence["rests"]):
                                evidence["rests"].append({"starter": starter, "arm": arm, "pair": pair,
                                                          "recovered": False, "error": message})
                        evidence["samples"].append({**row, "starter": starter, "arm": arm, "pair": pair})
                receipts = [r["receipt"] for r in evidence["rests"] if r["starter"] == starter and r["arm"] != "legacy" and r.get("receipt")]
                comparable = [{k: r[k] for k in ("commands", "batches", "view", "save", "saved_rests")} for r in receipts]
                if comparable and any(r != comparable[0] for r in comparable):
                    raise ValueError("Native journey state differs across delivery policies")
        else:
            evidence["artifacts"] = {"manifest": sha(site / "presentation-proof/manifest.json"),
                "client": sha(site / "woodland/presentation_delivery.mjs"),
                "selector": sha(site / "woodland/presentation_client.mjs")}
            evidence["preflight"] = browser_preflight(site, out)
            if all(any(r["status"] == "fail" for r in rows) for rows in evidence["preflight"].values()):
                if identity != source_identity() or evidence["code"] != code_identity():
                    raise ValueError("Source changed during browser preflight")
                verify_baseline(baseline)
                evidence["status"] = "rejected"
                evidence["screen"] = preflight_result(evidence["preflight"])
                write(out / "screen.json", evidence)
                print("DD_R4|SCREEN|REJECTED|" + str(out / "screen.json"))
                return 1
            samples, rests = browser_screen(api, site, baseline, out / "traced.json", args.pairs, True)
            evidence["samples"], evidence["rests"] = samples, rests
            samples, rests = browser_screen(api, site, baseline, out / "untraced.json", args.pairs, False)
            untraced = {(r["starter"], r["arm"], r["pair"]): r for r in samples}
            for row in evidence["samples"]:
                other = untraced[row["starter"], row["arm"], row["pair"]]
                if other.get("error"):
                    row["error"] = "Untraced: " + other["error"]
            evidence["untraced"] = [{k: r.get(k) for k in ("starter", "arm", "pair", "next_ready_ms", "fallback")}
                                    for r in samples]
            evidence["untraced_rests"] = rests
        if args.visual or args.mutations:
            if site is None:
                site = api.browser_site(run, args.site)
            evidence["checks"] = visual(api, run, data, site, out, args.mutations)
        evidence["screen"] = screen_gates(args.host, evidence["samples"], evidence["rests"], args.pairs)
        if identity != source_identity() or evidence["code"] != code_identity():
            raise ValueError("Source changed during screening")
        verify_baseline(baseline)
        evidence["status"] = "measured"
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        evidence.update(status="failed", error=type(error).__name__)
        write(out / "screen.json", evidence)
        raise
    write(out / "screen.json", evidence)
    print("DD_R4|SCREEN|MEASURED|" + str(out / "screen.json"))


def select(args, api):
    run, baseline = directory(args.run), directory(args.baseline)
    control = verify_baseline(baseline)
    identity = source_identity()
    reports = {}
    for host in ("windows", "browser"):
        explicit = getattr(args, host)
        paths = [explicit] if explicit else sorted((run / "results/r4/screen" / host).glob("*/screen.json"))
        matches = [(p, read(p)) for p in paths if p.is_file()]
        matches = [(p, r) for p, r in matches if r.get("status") in ("measured", "rejected") and r.get("source") == identity]
        if len(matches) > 1:
            raise ValueError("Ambiguous " + host + " screen; select an explicit report")
        if not matches:
            continue
        path, report = matches[0]
        if report["baseline_revision"] != control["revision"] or report["code"] != code_identity():
            raise ValueError("Wrong screen baseline")
        result = report_result(report)
        exported = args.out.parent / ("screen-" + host + ".json")
        write(exported, report)
        if sha(exported) != sha(path):
            raise ValueError("Screen export changed its digest")
        reports[host] = {"sha256": sha(path), "artifacts": report["artifacts"], "screen": result,
                         "checks": report["checks"]}
    choices = {}
    for host, report in reports.items():
        eligible = [p for p in ("visible", "deadline") if report["screen"]["candidates"][p]["status"] == "screened"]
        if eligible:
            choices[host] = eligible[0]
    result = {"schema": 1, "source": identity, "code": code_identity(), "baseline_revision": control["revision"], "reports": reports,
              "choices": choices, "status": "selected" if len(choices) == 2 else "none" if len(reports) == 2 and not choices else "incomplete",
              "configuration": {"representation": "canonical", "native_workers": 2, "native_upload": "one",
                                "native_budget_mib": 256, "browser_budget_mib": 256, "speculation": False}}
    write(args.out, result)
    print("DD_R4|SELECT|" + result["status"].upper())


def controller(args, api):
    if args.device != "dualsense":
        raise ValueError("Unsupported controller")
    if not args.selection.is_file():
        raise api.Incomplete("No selection manifest")
    choice = read(args.selection)
    if not choice.get("choices", {}).get("windows"):
        raise api.Incomplete("No Windows finalist; physical controller remains unqualified")
    raise api.Incomplete("Physical controller requires an operator and calibrated external recording")


def qualify(args, api):
    run, baseline = directory(args.run), directory(args.baseline)
    control = verify_baseline(baseline)
    if not args.selection.is_file(): raise api.Incomplete("No selection manifest")
    selection = read(args.selection)
    if selection.get("baseline_revision") != control["revision"] or selection.get("code") != code_identity():
        raise ValueError("Selection does not match the current code or control")
    policy = selection.get("choices", {}).get(args.host)
    if policy not in ("visible", "deadline"):
        raise api.Incomplete("No screened finalist for " + args.host)
    raise api.Incomplete("Final qualification is deferred until a stable finalist and bounded collectors exist")


def assess(args, api):
    work, baseline = directory(args.work), directory(args.baseline)
    control = verify_baseline(baseline)
    index = work / "finalist.json"
    if not index.is_file():
        raise ValueError("Missing selection evidence")
    selected = read(index)
    if selected.get("schema") != 1 or selected.get("baseline_revision") != control["revision"]:
        raise ValueError("Unlinked selection evidence")
    reports = selected.get("reports", {})
    if any(host not in ("windows", "browser") for host in reports):
        raise ValueError("Invalid host evidence")
    for host, entry in reports.items():
        path = work / ("screen-" + host + ".json")
        if not path.is_file() or sha(path) != entry["sha256"]:
            raise ValueError("Missing or changed " + host + " evidence")
        report = read(path)
        if (report["source"] != selected["source"] or report["code"] != selected["code"] or
                report["baseline_revision"] != control["revision"] or report_result(report) != entry["screen"]):
            raise ValueError("Mixed or altered " + host + " evidence")
    rejected = any(all(r["screen"]["candidates"][p]["status"] == "rejected" for p in ("visible", "deadline"))
                   for r in reports.values())
    gates = {"screen": "fail"} if rejected else {"correctness": "incomplete"}
    result = {"schema": 1, "selection_sha256": sha(index), "baseline_revision": control["revision"],
              "disposition": disposition(gates, linked=True, finalist=selected.get("status") == "selected"),
              "gates": gates, "hardware": {"android": "unverified", "dualsense": "unverified", "external_video": "unavailable"},
              "choices": selected.get("choices", {}), "reports": {h: r["sha256"] for h, r in reports.items()}}
    if args.self_test:
        assert disposition({"pacing": "fail"}, linked=True, finalist=True) == "REVISE"
        assert disposition({"correctness": "pass"}, linked=True, finalist=True) == "HOLD"
        assert cold_gate([100]*20, [111]*20)["status"] == "fail"
        valid = dict(revision="candidate", artifact="digest", fallbacks=0, duplicate_uploads=0,
                     leaked_leases=0, missing_cues=0, max_unexplained_gap_ms=16, refresh_ms=16.7, worst_ratio=1)
        assert integrity(valid) == "pass" and integrity({}) == "incomplete"
        for key, value in (("fallbacks", 1), ("duplicate_uploads", 1), ("leaked_leases", 1),
                           ("missing_cues", 1), ("max_unexplained_gap_ms", 100), ("worst_ratio", 1.11)):
            assert integrity({**valid, key: value}) == "fail"
        try:
            disposition({"correctness": "pass"}, linked=False, finalist=True)
        except ValueError:
            pass
        else:
            raise AssertionError("Mixed evidence accepted")
    if args.out:
        write(args.out, result)
    print("DD_R4|ASSESS|" + result["disposition"])
    return 0 if result["disposition"] == "PROCEED" else 1 if result["disposition"] == "REVISE" else 2


def configure(sub):
    s = sub.add_parser("screen")
    s.add_argument("--run", type=Path, required=True); s.add_argument("--baseline", type=Path, required=True)
    s.add_argument("--host", choices=("windows", "browser"), required=True); s.add_argument("--pairs", type=int, default=5)
    s.add_argument("--data", type=Path); s.add_argument("--site", type=Path)
    for flag in ("live", "visual", "mutations", "full-screen"): s.add_argument("--" + flag, action="store_true")
    s = sub.add_parser("select")
    s.add_argument("--run", type=Path, required=True); s.add_argument("--baseline", type=Path, required=True)
    s.add_argument("--out", type=Path, required=True); s.add_argument("--windows", type=Path); s.add_argument("--browser", type=Path)
    s = sub.add_parser("controller")
    s.add_argument("--run", type=Path, required=True); s.add_argument("--selection", type=Path, required=True)
    s.add_argument("--device", required=True)
    s = sub.add_parser("qualify")
    s.add_argument("--run", type=Path, required=True); s.add_argument("--baseline", type=Path, required=True)
    s.add_argument("--selection", type=Path, required=True); s.add_argument("--host", choices=("windows", "browser", "android"), required=True)
    s.add_argument("--data", type=Path); s.add_argument("--site", type=Path); s.add_argument("--serial")
    s.add_argument("--cold", action="store_true"); s.add_argument("--pairs", type=int, default=20)
    s.add_argument("--extend-once", action="store_true"); s.add_argument("--warm", type=int)
    s.add_argument("--seconds", type=int, default=60); s.add_argument("--cycles", type=int, default=100)
    s.add_argument("--soaks", type=int, default=3); s.add_argument("--minutes", type=int, default=30)
    s = sub.add_parser("assess")
    s.add_argument("--work", type=Path, required=True); s.add_argument("--baseline", type=Path, required=True)
    s.add_argument("--out", type=Path); s.add_argument("--self-test", action="store_true")


def execute(args, api):
    result = {"screen": screen, "select": select, "controller": controller, "qualify": qualify, "assess": assess}[args.command](args, api)
    return result or 0
