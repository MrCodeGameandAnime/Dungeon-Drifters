"""Summarize retained R2 startup observations using P6 percentiles."""

import argparse
import json
import statistics
from pathlib import Path

from p6 import percentile, write
from p6_report import normalize


def stats(values):
    return {"count": len(values), "median": statistics.median(values), "p95": percentile(values, 95),
            "p99": percentile(values, 99), "max": max(values)}


def summarize(run):
    native = {}
    for line in (run / "r2-native-cold/pairs.jsonl").read_text(encoding="utf-8").splitlines():
        pair = json.loads(line)
        rows = native.setdefault(pair["workload"], [])
        if pair["pair"] != len(rows) or pair["order"] != (["control", "candidate"] if len(rows) % 2 == 0 else ["candidate", "control"]):
            raise ValueError("Invalid native pair order")
        rows.append(pair)
    if not native or any(len(rows) not in (20, 40) for rows in native.values()):
        raise ValueError("Incomplete native pairs")
    result = {"native": {name: {arm: {metric: stats([row[arm][metric] for row in rows])
        for metric in ("scene_ms", "interaction_ms", "texture_bytes")} for arm in ("control", "candidate")}
        for name, rows in native.items()}}
    batches = sorted((run / "r2-browser-cold").glob("batch-*/browser-cold.json"))
    combined = None
    for batch in batches:
        raw = json.loads(batch.read_text(encoding="utf-8"))["comparisons"]
        if combined is None:
            combined = raw
        else:
            for name in combined:
                combined[name].extend(raw[name])
    if combined:
        browser = normalize(combined, browser=True)
        result["browser"] = {name: {arm: {metric: stats([row[arm][metric] for row in rows])
            for metric in rows[0][arm]} for arm in rows[0] if arm != "order"} for name, rows in browser.items()}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    write(args.out, {"schema": 1, "statistics": summarize(args.run)})

if __name__ == "__main__":
    main()
