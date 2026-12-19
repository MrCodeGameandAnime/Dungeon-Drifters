"""Rebuild the R3 decision from immutable screens; screens are not adoption gates."""

import argparse
import gzip
import json
import re
import sys
import unittest
from pathlib import Path

from p6 import ROOT, verify_baseline, verify_workload
from r3 import browser_summary, digest, require_hash, sha, upload_summary
from r3_atlas_screen import summary as atlas_summary
from r3_evidence import distribution, rank, summarize as trace_summary
from r3_native_evidence import verify_workers
from r3_schedule import summarize as schedule_summary

DOCS = ROOT.parent / "docs/current/native"
INDEX = DOCS / "p6-r3-evidence-index.json"
TRACKS = {"atlas", "browser", "browser_schedule", "native_one", "native_adaptive", "trace", "uploads", "workers"}


def load_index(path):
    index = json.loads(path.read_text(encoding="utf-8"))
    if index.get("schema") != 1 or set(index["tracks"]) != TRACKS:
        raise ValueError("Incomplete experiment index")
    return index


def artifact(folder, name, expected):
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+", name) or not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("Invalid artifact identity")
    path = folder / name
    require_hash(path, expected)
    return path


def validate_visual(frames):
    if len(frames) != 18 or any(f["shifted_mae"] <= f["mae"] for f in frames):
        raise ValueError("Atlas visual negative control failed")


def require_equal(control, candidate, label):
    if control != candidate:
        raise ValueError(label + " mismatch")


def evidence(folder, entry, track):
    path = artifact(folder, entry["file"], entry["sha256"])
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        data = json.load(stream)
    if data.get("schema") != 1:
        raise ValueError("Unsupported evidence schema: " + track)
    if track == "atlas":
        source = data["source"]
        if data["browser_summary"] != atlas_summary(data["browser"]["rows"], True):
            raise ValueError("Browser atlas summary mismatch")
        if data["native_summary"] != atlas_summary(data["native"], False):
            raise ValueError("Native atlas summary mismatch")
        validate_visual(data["browser_visual"]["frames"])
        if len(data["native_visual"]["frames"]) != 12:
            raise ValueError("Atlas visual negative control failed")
    elif track == "browser":
        source = data["summary"]["identity"]["source"]
        require_equal(data["summary"]["summary"], browser_summary(data["raw"], data["summary"]["pairs"], True),
                      "Browser summary")
    elif track.endswith("schedule") or track.startswith("native_"):
        screen = data["screen"]
        source = screen["identity"]["source"]
        if screen["summary"] != schedule_summary(screen["rows"], screen["identity"].get("upload", "one")):
            raise ValueError("Schedule summary mismatch")
    elif track == "trace":
        source = data["identity"]["source"]
        summary = trace_summary(data["windows"], data["browser"])
        actions = data["windows_actions"]
        for arm in ("canonical", "r2"):
            for case in ("branoc", "zhaivra"):
                rows = [r["timing"] for r in actions if r["arm"] == arm and r["case"] == case]
                if len(rows) != 5:
                    raise ValueError("Incomplete action trace pairs")
                summary["windows"]["/".join((arm, case, "action"))] = {
                    field: distribution([r[field] for r in rows]) for field in rows[0]}
        browser = [dict(r, arm=arm) for arm, rows in data["browser"].items() for r in rows["records"]]
        rankings = {"windows": rank(data["windows"], "windows"), "browser": rank(browser, "browser")}
        if any(data["summary"][key] != value for key, value in summary.items()) or rankings != data["summary"]["exclusive_rankings"]:
            raise ValueError("Trace summary mismatch")
    elif track == "workers":
        source = data["identity"]["source"]
        verify_workers(data)
    else:
        source = data["identity"]["source"]
        if data["summary"] != upload_summary(data["records"]):
            raise ValueError("Upload summary mismatch")
        for row in data["records"]:
            sample = row["sample"]
            if sum(f["uploads"] for f in sample["frames"]) + sample["early_count"] != sample["jobs"]:
                raise ValueError("Incomplete upload evidence")
    if source["revision"] != entry["source"]:
        raise ValueError("Source identity mismatch: " + track)
    return data


def assess(index, folder):
    for name, expected in index["patches"].items():
        artifact(folder, name, expected)
    tracks = {name: evidence(folder, index["tracks"][name], name) for name in sorted(TRACKS)}
    atlas = tracks["atlas"]
    # A grouped atlas was measured on the isolated R2 host, not the production renderer.
    failures = ["native grouped atlas: " + case + " scene interval above 1.10"
                for case, fields in atlas["native_summary"].items() if fields["scene"]["low"] > 1.10]
    schedules = {name: tracks[name]["screen"]["summary"] for name in
                 ("browser_schedule", "native_one", "native_adaptive")}
    return {
        "schema": 1, "verdict": "REVISE" if failures else "HOLD",
        "baseline_source": index["baseline_source"], "atlas_host_source": index["atlas_host_source"],
        "index_sha256": digest(index), "tracks": index["tracks"], "patches": index["patches"],
        "failures": sorted(failures), "finalist": None,
        "screening": {"browser": tracks["browser"]["summary"]["summary"],
                      "workers": tracks["workers"]["summary"], "uploads": tracks["uploads"]["summary"],
                      "schedule": schedules, "atlas_browser": atlas["browser_summary"],
                      "atlas_native": atlas["native_summary"]},
        "correctness": {"visual_browser_frames": len(atlas["browser_visual"]["frames"]),
                        "visual_native_frames": len(atlas["native_visual"]["frames"]),
                        "scope": "isolated atlas hosts and diagnostic screens"},
        "unrun": ["frozen integrated finalist", "20/40-pair cold gates", "full warm and soak gates",
                  "physical Android and Windows controller gates"],
        "default": "unchanged", "adoption": "not authorized",
    }


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(name) for name in
                                   ("test_r3_assess", "test_p6_evidence"))
        return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 2
    try:
        verify_baseline(args.baseline)
        verify_workload(args.run, args.baseline)
        result = assess(load_index(INDEX), DOCS)
        output = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
        if args.out:
            with args.out.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(output)
        else:
            print(output, end="")
        print("DD_R3|ASSESS|" + result["verdict"], file=sys.stderr)
        return 1 if result["verdict"] == "REVISE" else 2
    except (ValueError, KeyError, OSError) as error:
        print("DD_R3|INVALID|" + str(error), file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
