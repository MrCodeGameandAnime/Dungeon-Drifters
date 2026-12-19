"""Measure decoded-page amplification from authoritative evaluator samples."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import uuid

from r3 import ROOT, FIXTURE, digest, read, sha, source_identity, verify_baseline, write

sys.path.insert(0, str(ROOT / "tools"))
from compile_presentation_demand import build_demand
from package_presentation_assets import project

CAPACITY = 256 * 1024 * 1024


def area(rectangles):
    """Union area in pixels; overlapping or repeated rectangles count once."""
    rects = set(tuple(r) for r in rectangles)
    if any(min(w, h) <= 0 or min(x, y) < 0 for x, y, w, h in rects):
        raise ValueError("Invalid rectangle")
    xs = sorted({v for x, _, w, _ in rects for v in (x, x + w)})
    total = 0
    for left, right in zip(xs, xs[1:]):
        spans = sorted((y, y + h) for x, y, w, h in rects if x < right and x + w > left)
        end = covered = 0
        for start, stop in spans:
            covered += max(0, stop - max(start, end))
            end = max(end, stop)
        total += (right - left) * covered
    return total


def page_measure(trace, demand, capacity=CAPACITY):
    clips, pages = demand["clips"], demand["pages"]
    required = set(trace["required"])
    if len(required) != len(trace["required"]) or not set(trace["frames"]) <= required:
        raise ValueError("Invalid demand dependency")
    all_rects, used = {}, {}
    for clip in clips.values():
        page = clip["page"]
        width, height = pages[page]["size"]
        for frame in clip["frames"]:
            x, y, w, h = frame["rect"]
            if min(x, y) < 0 or min(w, h) <= 0 or x+w > width or y+h > height:
                raise ValueError("Invalid page rectangle")
            all_rects.setdefault(page, set()).add((x, y, w, h))
    for key, frames in trace["frames"].items():
        clip = clips[key]
        for index, first_ms in frames:
            if not 0 <= index < len(clip["frames"]) or not 0 <= first_ms <= trace["horizon_ms"]:
                raise ValueError("Invalid demand frame")
            used.setdefault(clip["page"], set()).add(tuple(clip["frames"][index]["rect"]))
    loaded = {clips[key]["page"] for key in required}
    if not used or not set(used) <= loaded:
        raise ValueError("Empty or foreign demand")
    decoded = sum(pages[p]["rgba_bytes"] for p in loaded)
    needed = sum(area(rects) * 4 for rects in used.values())
    padding = sum(pages[p]["rgba_bytes"] - area(all_rects[p]) * 4 for p in loaded)
    unused = sum((area(all_rects[p]) - area(used.get(p, ()))) * 4 for p in loaded)
    zero = loaded - set(used)
    if needed + padding + unused != decoded or min(padding, unused) < 0:
        raise ValueError("Invalid page accounting")
    resident, seen, clock = {}, set(), 0
    loads = reloads = evictions = peak = 0
    for _, pictures in trace["changes"]:
        active = {clips[key]["page"] for key, _ in pictures}
        if sum(pages[p]["rgba_bytes"] for p in active) > capacity:
            raise ValueError("Active set exceeds replay cache")
        for page in sorted(active):
            clock += 1
            if page not in resident:
                while sum(pages[p]["rgba_bytes"] for p in resident) + pages[page]["rgba_bytes"] > capacity:
                    victim = min((p for p in resident if p not in active), key=lambda p: (resident[p], p))
                    del resident[victim]
                    evictions += 1
                loads += 1
                reloads += int(page in seen)
                seen.add(page)
            resident[page] = clock
        peak = max(peak, sum(pages[p]["rgba_bytes"] for p in resident))
    return {"required_pages": len(loaded), "used_pages": len(used), "zero_demand_pages": sorted(zero),
            "decoded_bytes": decoded, "needed_bytes": needed, "padding_bytes": padding,
            "unused_cell_bytes": unused, "zero_demand_bytes": sum(pages[p]["rgba_bytes"] for p in zero),
            "encoded_bytes": sum(pages[p]["bytes"] for p in loaded), "amplification": decoded / needed,
            "first_needed_ms": min(t for frames in trace["frames"].values() for _, t in frames),
            "peak_draws": trace["peak_draws"], "draw_ms": trace["draw_ms"],
            "replay_cache": {"capacity": capacity, "loads": loads, "reloads": reloads,
                             "evictions": evictions, "peak_bytes": peak}}


def sparse_control():
    page = "a"
    demand = {"pages": {page: {"size": [1024, 1024], "rgba_bytes": 4194304, "bytes": 100}},
              "clips": {"x": {"page": page, "frames": [{"rect": [0, 0, 8, 8]}]}}}
    trace = {"required": ["x"], "frames": {"x": [[0, 0]]}, "horizon_ms": 0,
             "changes": [[0, [["x", 0]]]], "peak_draws": 1, "draw_ms": 1}
    result = page_measure(trace, demand)
    if result["amplification"] != 16384 or result["unused_cell_bytes"] != 0:
        raise ValueError("Sparse page control failed")
    return result


def collect_traces(checker, bundle):
    reference = read(ROOT / "presentation/tests/fixtures/browser-reference.json")
    inputs = read(FIXTURE)["inputs"]
    traces = {}
    for case in reference["cases"]:
        source = next(i for i in inputs if i["name"] == case["name"])
        request = {"scene": case["sceneId"], "actors": source.get("combatants", case["actors"])}
        workloads = [("startup", "0", request), ("scene", "5120", request)]
        if "event" in source:
            for hit in (True, False):
                workloads.append(("action-hit" if hit else "action-miss", "auto",
                                  dict(request, event=dict(source["event"], hit=hit))))
        for scope, horizon, payload in workloads:
            result = subprocess.run([str(checker), "--demand-trace", str(bundle), horizon],
                                    input=json.dumps(payload), text=True, capture_output=True, check=True)
            traces[case["name"] + "/" + scope] = json.loads(result.stdout)
    return traces


def measure(traces, compiled, bundle):
    manifest, _ = project(compiled, bundle.parent)
    demand = build_demand(read(bundle), manifest)
    return demand, {key: page_measure(trace, demand) for key, trace in traces.items()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "run", "checker", "bundle", "compiled"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--grouped", type=Path)
    parser.add_argument("--sparse-control", action="store_true", required=True)
    parser.add_argument("--compare-if-warranted", action="store_true", required=True)
    args = parser.parse_args(argv)
    verify_baseline(args.baseline)
    identity = {"source": source_identity(), "checker": sha(args.checker), "bundle": sha(args.bundle),
                "compiled": sha(args.compiled / "manifest.json"), "fixture": sha(FIXTURE)}
    traces = collect_traces(args.checker, args.bundle)
    demand, baseline = measure(traces, args.compiled, args.bundle)
    result = {"schema": 1, "identity": identity, "traces": traces, "baseline": baseline,
              "demand_sha256": digest(demand), "sparse_control": sparse_control(),
              "limits": "Logical RGBA, not GPU residency; LRU is a deterministic replay model; scene window 5120ms"}
    if args.grouped:
        grouped_demand, result["grouped"] = measure(traces, args.grouped, args.bundle)
        result["grouped_manifest_sha256"] = sha(args.grouped / "manifest.json")
        result["grouped_demand_sha256"] = digest(grouped_demand)
    if identity["source"] != source_identity():
        raise ValueError("Source changed during demand measurement")
    verify_baseline(args.baseline)
    out = args.run / "results/r3/amplification" / uuid.uuid4().hex
    out.mkdir(parents=True, exist_ok=False)
    write(out / "amplification.json", result)
    print("DD_R3|AMPLIFICATION|PASS|" + str(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
