"""Publish a path-free, deterministic bundle of the measured R3 traces."""

import argparse
import gzip
import json
import os
import statistics
from collections import defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile

from r3 import digest, read, require_hash


def distribution(values):
    if not values:
        return None
    return {"n": len(values), "median": statistics.median(values),
            "min": min(values), "max": max(values)}


def summarize(windows, browser):
    result = {"windows": {}, "browser": {}}
    for arm in ("canonical", "r2"):
        for case in ("branoc", "zhaivra", "woodland-rest"):
            for traced in (False, True):
                rows = [r["sample"] for r in windows if r.get("arm") == arm and r.get("case") == case
                        and r.get("trace") is traced and "fault" not in r]
                if len(rows) != 5:
                    raise ValueError("Incomplete native trace pairs")
                key = arm + "/" + case + ("/trace" if traced else "/plain")
                result["windows"][key] = {
                    "scene_ms": distribution([r["first_scene_ms"] for r in rows]),
                    "interaction_ms": distribution([r["first_scene_ms"] + r["first_action_ms"] for r in rows]),
                    "texture_bytes": distribution([r["texture_bytes"] for r in rows]),
                }
            records = [r for r in browser[arm]["records"] if r["name"] == case and not r["fault"]]
            for traced in (False, True):
                rows = [r for r in records if r["instrument"] is traced]
                if len(rows) != 5:
                    raise ValueError("Incomplete browser trace pairs")
                key = arm + "/" + case + ("/trace" if traced else "/plain")
                result["browser"][key] = {field: distribution([r[field] for r in rows if r[field] is not None])
                                          for field in ("ready_ms", "pose_ms", "feedback_ms", "complete_ms")}
    return result


def rank(records, host):
    groups = defaultdict(list)
    for record in records:
        if record.get("fault") or not record.get("trace", record.get("instrument", False)):
            continue
        arm, case = record.get("arm", ""), record.get("case", record.get("name", ""))
        sample = record.get("sample", record)
        rows = sample["trace"] if host == "windows" else sample["rows"]
        exclusive = {r["id"]: r["exclusive_ms"] for r in sample["exclusive"]}
        totals = defaultdict(float)
        for row in rows:
            if host == "windows":
                root = row
                while root.get("parent", -1) != -1:
                    root = rows[root["parent"]]
                phase = root["name"]
            else:
                phase = row["phase"]
            totals[phase, row["name"]] += exclusive[row["id"]]
        for (phase, name), value in totals.items():
            groups[arm, case, phase, name].append(value)
    by_phase = defaultdict(list)
    for (arm, case, phase, name), values in groups.items():
        by_phase["/".join((arm, case, phase))].append({"name": name, "ms": statistics.median(values)})
    return {key: sorted(values, key=lambda r: (-r["ms"], r["name"])) for key, values in sorted(by_phase.items())}


def bundle(windows_path, browser_path):
    windows, browser = read(windows_path), read(browser_path)
    for field in ("source", "baseline", "fixture", "r2"):
        if windows["identity"][field] != browser["identity"][field]:
            raise ValueError("Trace identities differ: " + field)
    w, b = windows["windows"], browser["browser"]
    summary = summarize(w, b)
    browser_records = [dict(record, arm=arm) for arm, data in b.items() for record in data["records"]]
    summary["exclusive_rankings"] = {"windows": rank(w, "windows"), "browser": rank(browser_records, "browser")}
    faults = {}
    for host, records in (("windows", w), ("browser", browser_records)):
        for record in records:
            fault = record.get("fault")
            if not fault:
                continue
            rows = record.get("sample", record).get("trace" if host == "windows" else "rows")
            durations = [r["end_ms"] - r["start_ms"] for r in rows if r["name"] == fault]
            faults[host + "/" + fault] = max(durations)
    summary["fault_span_ms"] = faults
    actions = windows.get("windows_actions", [])
    for arm in ("canonical", "r2"):
        for case in ("branoc", "zhaivra"):
            selected = [r["timing"] for r in actions if r["arm"] == arm and r["case"] == case]
            if len(selected) != 5:
                raise ValueError("Incomplete presented-action timing")
            summary["windows"]["/".join((arm, case, "action"))] = {
                field: distribution([r[field] for r in selected]) for field in selected[0]}
    return {"schema": 1, "identity": windows["identity"], "conditions": windows["conditions"],
            "browser_version": b["canonical"]["browser"], "summary": summary,
            "trace_sha256": {"windows": digest(windows), "browser": digest(browser)},
            "windows": w, "windows_actions": actions, "browser": b}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("windows", "browser", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--replace-sha256")
    args = parser.parse_args()
    value = bundle(args.windows, args.browser)
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
    if args.replace_sha256:
        require_hash(args.out, args.replace_sha256.lower())
        with NamedTemporaryFile(dir=args.out.parent, delete=False) as out:
            temporary = Path(out.name)
    else:
        temporary = args.out
    try:
        with temporary.open("wb" if args.replace_sha256 else "xb") as out:
            with gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as archive:
                archive.write(data)
        if args.replace_sha256:
            os.replace(temporary, args.out)
    finally:
        if args.replace_sha256:
            temporary.unlink(missing_ok=True)
    print("DD_R3|EVIDENCE|PASS|" + digest(value))


if __name__ == "__main__":
    main()
