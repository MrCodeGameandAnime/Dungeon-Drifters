"""Evaluate P6 records against the actual built artifacts and frozen controls."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from p6 import ROOT, directory, revision, sha, site, verify_baseline, verify_workload, write
from p6_evidence import HOSTS, check_identity, decision, evaluate_host, read_physical


def identities(run, baseline):
    controls = verify_baseline(baseline)
    verify_workload(run, baseline)
    artifacts = {"site_module": site(run) / "woodland/presentation_wasm.mjs",
                 "wasm": run / "wasm/present.wasm", "glue": run / "wasm/present.mjs",
                 "manifest": run / "wasm/manifest.json",
                 "benchmark": run / "win/dd-native-presentation-benchmark.exe"}
    for key, path in (("image_cache", site(run) / "woodland/presentation_resources.mjs"),
                      ("image_index", site(run) / "woodland/presentation_image_index.mjs"),
                      ("image_test", run / "win/dd-native-proof-images-test.exe")):
        if path.is_file():
            artifacts[key] = path
    candidate = {"revision": revision(), "artifacts": {key: sha(path) for key, path in artifacts.items()}}
    control = {"revision": controls["revision"], "controls_sha256": sha(baseline / "p6-controls.json"),
               "assets_sha256": sha(baseline / "p6-assets.json"),
               "instrumented_exe_sha256": sha(baseline / "win/dd-native-presentation-benchmark.exe")}
    return candidate, control


def verify_raw(run, record):
    files = record.get("raw_files", {})
    folder = (run / record.get("raw_directory", "")).resolve()
    if not files or run / "results" not in folder.parents:
        raise ValueError("Qualification has no raw evidence")
    for name, expected in files.items():
        path = (run / name).resolve()
        if folder not in path.parents or not path.is_file() or sha(path) != expected:
            raise ValueError("Raw evidence changed: " + name)


def assess(run, baseline):
    candidate, control = identities(run, baseline)
    folder = run / "results/qualification"
    reports, physical, sources = [], {}, {}
    for host in HOSTS:
        path = folder / (host + ".json")
        if path.is_file():
            record = json.loads(path.read_text(encoding="utf-8"))
            if record.get("host") != host:
                raise ValueError("Qualification host mismatch: " + host)
            check_identity(record, candidate, control)
            verify_raw(run, record)
            for kind in ("resources", "stress"):
                extra_path = folder / (host + "-" + kind + ".json")
                if extra_path.is_file():
                    extra = json.loads(extra_path.read_text(encoding="utf-8"))
                    check_identity(extra, candidate, control)
                    if extra.get("host") != host:
                        raise ValueError("Qualification host mismatch: " + host)
                    verify_raw(run, extra)
                    sources[host + "-" + kind] = sha(extra_path)
                    if kind == "stress":
                        record["soak"] = extra["soak"]
                elif kind == "resources":
                    record.setdefault("checks", {})["lifecycle"] = None
                else:
                    record["soak"] = []
            reports.append(evaluate_host(record, candidate, control))
            sources[host] = sha(path)
    for host in ("android", "windows"):
        path = folder / (host + "-physical")
        if path.is_dir():
            physical[host] = read_physical(path, candidate, control, host)
            sources[host + "-physical"] = {name: sha(path / name) for name in ("manifest.json", "trials.csv")}
    return {**decision(reports, physical), "candidate": candidate, "baseline": control,
            "evidence_sha256": sources}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "baseline"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    try:
        run, baseline = directory(args.run), directory(args.baseline)
        if args.self_test:
            return subprocess.call([sys.executable, "-m", "unittest", "discover", "-s",
                                    str(ROOT / "presentation/tests"), "-p", "test_p6*.py"], cwd=ROOT)
        report = assess(run, baseline)
        if args.output:
            if args.output.exists():
                raise ValueError("Output must be a new file")
            write(args.output, report)
    except (ValueError, KeyError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    print(report["verdict"])
    return {"PROCEED": 0, "REVISE": 1, "HOLD": 2}[report["verdict"]]


def physical_main(argv=None):
    parser = argparse.ArgumentParser(description="Validate recorded physical input trials")
    for name in ("run", "baseline", "records"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--host", choices=("android", "windows"), required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        run, baseline = directory(args.run), directory(args.baseline)
        candidate, control = identities(run, baseline)
        rows = read_physical(directory(args.records), candidate, control, args.host)
        if args.output:
            if args.output.exists():
                raise ValueError("Output must be a new file")
            write(args.output, rows)
    except (ValueError, KeyError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    verdict = "REVISE" if any(r["verdict"] == "FAIL" for r in rows) else (
        "HOLD" if any(r["verdict"] != "PASS" for r in rows) else "PASS")
    print(verdict)
    return {"PASS": 0, "REVISE": 1, "HOLD": 2}[verdict]


if __name__ == "__main__":
    sys.exit(main())
