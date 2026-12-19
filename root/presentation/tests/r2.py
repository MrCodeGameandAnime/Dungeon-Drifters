"""R2 build-time diagnostics. Never imported by the game or presentation runtime."""

import argparse
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time

from PIL import Image
import PIL

from p6 import ROOT, sha, verify_baseline, verify_workload


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


def safe_asset(root, name):
    relative = Path(name)
    path = (root / relative).resolve()
    if relative.is_absolute() or ".." in relative.parts or root.resolve() not in path.parents:
        raise ValueError("Invalid asset path: " + name)
    return path


def references(value, clips, counts):
    if isinstance(value, str) and value in clips:
        counts[value] = counts.get(value, 0) + 1
    elif isinstance(value, dict):
        for child in value.values():
            references(child, clips, counts)
    elif isinstance(value, list):
        for child in value:
            references(child, clips, counts)


def scan(art):
    catalog = read(art / "catalog.json")
    clips = catalog["clips"]
    counts = {}
    references({k: v for k, v in catalog.items() if k != "clips"}, clips, counts)
    records = {}
    for key, spec in sorted(clips.items()):
        path = safe_asset(art, spec["path"])
        cell_w, cell_h = spec["cell"]
        columns = spec["columns"]
        durations = spec["times"]
        if min(cell_w, cell_h, columns) <= 0:
            raise ValueError("Invalid grid: " + key)
        with Image.open(path) as source:
            start = time.perf_counter()
            source.load()
            decode_ms = (time.perf_counter() - start) * 1000
            image = source.convert("RGBA")
            width, height = image.size
            pixel_hash = hashlib.sha256(image.tobytes()).hexdigest()
            frames = []
            for index in range(len(durations) or 1):
                x, y = index % columns * cell_w, index // columns * cell_h
                if x + cell_w > width or y + cell_h > height:
                    raise ValueError("Frame outside source: " + key)
                frame = image.crop((x, y, x + cell_w, y + cell_h))
                frames.append({
                    "rect": [x, y, cell_w, cell_h],
                    "alpha_bounds": frame.getchannel("A").getbbox(),
                    "rgba_bounds": frame.getbbox(alpha_only=False),
                })
            profile = source.info.get("icc_profile")
            records[key] = {
                "path": spec["path"], "sha256": sha(path), "bytes": path.stat().st_size,
                "size": [width, height], "rgba_bytes": width * height * 4,
                "rgba_sha256": pixel_hash, "mode": source.mode, "cell": spec["cell"],
                "pivot": spec["pivot"], "columns": columns, "times": durations,
                "icc_sha256": hashlib.sha256(profile).hexdigest() if profile else None,
                "color_metadata": {k: source.info[k] for k in ("gamma", "srgb", "chromaticity")
                                   if k in source.info},
                "static_references": counts.get(key, 0), "frames": frames,
                "pillow_decode_ms": decode_ms,
            }
            image.close()
    return records


def run_probe(benchmark, data, keys, samples):
    observations = {key: [] for key in read(keys)}
    devices = []
    for _ in range(samples):
        result = subprocess.run(
            [str(benchmark), "--data", str(data), "--measure-assets", str(keys)],
            check=True, capture_output=True, text=True, encoding="utf-8")
        probe = json.loads(result.stdout)
        devices.append(probe["device"])
        spans = {}
        for row in probe["trace"]:
            name, key = row["name"], row["resource"]
            if name not in ("read", "decode", "upload"):
                continue
            if key not in observations or (key, name) in spans or row["end_ms"] < row["start_ms"]:
                raise ValueError("Invalid native span: " + key)
            spans[key, name] = [row["end_ms"] - row["start_ms"], row["bytes"]]
        for key, values in observations.items():
            if any((key, name) not in spans for name in ("read", "decode", "upload")):
                raise ValueError("Missing native spans: " + key)
            values.append({name: spans[key, name] for name in ("read", "decode", "upload")})
    return {"devices": devices, "samples": observations}


def inventory(args):
    run, baseline, out = args.run.resolve(), args.baseline.resolve(), args.out.resolve()
    control = verify_baseline(baseline)
    verify_workload(run, baseline)
    if args.samples < 3:
        raise ValueError("At least three isolated native samples are required")
    out.mkdir(parents=False, exist_ok=False)
    art = run / "data/art"
    records = scan(art)
    keys = out / "keys.json"
    write(keys, sorted(records))
    native = run_probe(run / "win/dd-native-presentation-benchmark.exe", run / "data", keys, args.samples)
    write(out / "native.json", native)
    if args.browser:
        subprocess.run(["node", str(ROOT / "tests_graphics/r2_asset_probe.mjs"),
                        str(art), str(keys), str(out / "browser.json"), str(args.samples)], check=True)
        validate_browser(out / "browser.json", [
            {"key": key, "sha256": c["sha256"], "width": c["size"][0], "height": c["size"][1]}
            for key, c in records.items()], args.samples)
    write(out / "inventory.json", {
        "schema": 1, "control_revision": control["revision"],
        "catalog_sha256": sha(art / "catalog.json"), "pillow": PIL.__version__,
        "tool_sha256": sha(Path(__file__)), "samples": args.samples,
        "benchmark_sha256": sha(run / "win/dd-native-presentation-benchmark.exe"),
        "browser_probe_sha256": sha(ROOT / "tests_graphics/r2_asset_probe.mjs"),
        "native_probe": "SDL hidden renderer, read/decode/upload; fresh process per sample",
        "browser_probe": "local no-store HTTP; fresh context per sample" if args.browser else "not run",
        "gpu_residency": "unmeasured; rgba_bytes and upload bytes are estimates",
        "clips": records,
    })
    print("DD_R2|INVENTORY|PASS|" + str(len(records)))


def validate_browser(path, entries, samples):
    rows = read(path)["rows"]
    if set(rows) != {e["key"] for e in entries}:
        raise ValueError("Browser probe keys differ")
    for entry in entries:
        values = rows[entry["key"]]
        if len(values) != samples or any(
                r["sha256"] != entry["sha256"] or r["width"] != entry["width"] or
                r["height"] != entry["height"] for r in values):
            raise ValueError("Browser probe identity mismatch: " + entry["key"])


def audit(args):
    inventory = read(args.inventory / "inventory.json")
    native = read(args.inventory / "native.json")["samples"]
    clips = inventory["clips"]
    by_file, by_pixels = {}, {}
    for key, clip in clips.items():
        by_file.setdefault(clip["sha256"], []).append(key)
        identity = (tuple(clip["size"]), clip["rgba_sha256"], clip["icc_sha256"],
                    json.dumps(clip["color_metadata"], sort_keys=True))
        by_pixels.setdefault(identity, []).append(key)
    ranked = sorted(clips, key=lambda k: -statistics.median(s["decode"][0] for s in native[k]))
    rows = [{
        "clip": key, "decode_median_ms": statistics.median(s["decode"][0] for s in native[key]),
        "upload_median_ms": statistics.median(s["upload"][0] for s in native[key]),
        "rgba_bytes": clips[key]["rgba_bytes"], "static_references": clips[key]["static_references"],
    } for key in ranked]
    trim = []
    for key, clip in clips.items():
        bounds = [f["rgba_bounds"] for f in clip["frames"] if f["rgba_bounds"]]
        if not bounds:
            continue
        left = min(b[0] for b in bounds)
        top = min(b[1] for b in bounds)
        right = max(b[2] for b in bounds)
        bottom = max(b[3] for b in bounds)
        columns = min(clip["columns"], len(clip["frames"]))
        rows_count = (len(clip["frames"]) + columns - 1) // columns
        size = (right - left) * columns * (bottom - top) * rows_count * 4
        trim.append({"clip": key, "bounds": [left, top, right, bottom],
                     "original_rgba": clip["rgba_bytes"], "estimated_rgba": size,
                     "saved_rgba": max(0, clip["rgba_bytes"] - size)})
    trim.sort(key=lambda row: -row["saved_rgba"])
    summary = {
        "encoded_bytes_per_clip": sum(c["bytes"] for c in clips.values()),
        "rgba_bytes_per_clip": sum(c["rgba_bytes"] for c in clips.values()),
        "native_serial_sum_of_medians_ms": {
            name: sum(statistics.median(s[name][0] for s in samples) for samples in native.values())
            for name in ("read", "decode", "upload")},
        "uniform_lossless_trim_estimated_saved_rgba": sum(r["saved_rgba"] for r in trim),
        "trimmed_clips": sum(r["saved_rgba"] > 0 for r in trim),
        "note": "Per-clip sums are not simultaneous residency or startup critical-path time.",
    }
    result = {
        "schema": 1, "inventory_sha256": sha(args.inventory / "inventory.json"),
        "clip_count": len(clips), "distinct_encoded": len(by_file), "distinct_pixel_keys": len(by_pixels),
        "encoded_duplicate_groups": [v for v in by_file.values() if len(v) > 1],
        "pixel_duplicate_groups": [v for v in by_pixels.values() if len(v) > 1],
        "ranked_by_native_decode": rows, "summary": summary, "uniform_trim_estimates": trim,
        "note": "Potential sharing only. Clip-keyed host caches and actual live ownership need separate traces.",
    }
    if args.run or args.baseline:
        if not args.run or not args.baseline:
            raise ValueError("Both --run and --baseline are required for runtime ownership traces")
        verify_baseline(args.baseline.resolve())
        verify_workload(args.run.resolve(), args.baseline.resolve())
        result["runtime_ownership"] = runtime_ownership(args.run.resolve(), clips)
    write(args.out, result)
    print("DD_R2|AUDIT|PASS|" + str(len(clips)))


def runtime_ownership(run, clips):
    benchmark = run / "win/dd-native-presentation-benchmark.exe"
    fixture = ROOT / "presentation/tests/fixtures/browser-reference.inputs.json"
    result = []
    # The existing SDL benchmark passes the rest case name as a Drifter preview
    # in legacy mode. Rest is covered by the separate visual smoke instead.
    for case in ("branoc", "zhaivra"):
        for mode in ("legacy", "proof"):
            command = [str(benchmark), "--data", str(run / "data"), "--fixture", str(fixture),
                       "--case", case, "--mode", mode, "--seconds", "0", "--trace"]
            probe = json.loads(subprocess.run(command, check=True, capture_output=True,
                                              text=True, encoding="utf-8").stdout)
            uploads = [r for r in probe["trace"] if r["name"] == "upload" and r["resource"]]
            by_hash = {}
            for row in uploads:
                key = row["resource"]
                if key not in clips or not row["bytes"]:
                    raise ValueError("Unknown or failed runtime upload: " + key)
                by_hash.setdefault(clips[key]["sha256"], []).append(key)
            result.append({"case": case, "mode": mode, "uploads": len(uploads),
                           "logical_upload_bytes": sum(r["bytes"] for r in uploads),
                           "duplicate_upload_groups": [keys for keys in by_hash.values() if len(keys) > 1]})
    return result


def compile_profile(args):
    run, baseline = args.run.resolve(), args.baseline.resolve()
    verify_baseline(baseline)
    verify_workload(run, baseline)
    keys = (args.keys or run / "inventory/keys.json").resolve()
    subprocess.run([sys.executable, str(ROOT / "tools/compile_presentation_assets.py"),
                    "--art", str(run / "data/art"), "--keys", str(keys),
                    "--profile", args.profile, "--out", str(args.out.resolve())], check=True)


def native_artifact_probe(benchmark, entries, output):
    spec = output / "probe-input.json"
    write(spec, entries)
    probe = json.loads(subprocess.run([str(benchmark), "--measure-r2", str(spec)],
                                     check=True, capture_output=True, text=True, encoding="utf-8").stdout)
    spans = {}
    for row in probe["trace"]:
        name, key = row["name"], row["resource"]
        if name not in ("read", "decode", "upload") or (key, name) in spans:
            raise ValueError("Unexpected R2 native span")
        spans[key, name] = row["end_ms"] - row["start_ms"]
    if len(spans) != len(entries) * 3 or any(
            (entry["key"], name) not in spans for entry in entries for name in ("read", "decode", "upload")):
        raise ValueError("Incomplete R2 native trace")
    return {"device": probe["device"],
            "spans_ms": {entry["key"]: {name: spans[entry["key"], name] for name in ("read", "decode", "upload")}
                         for entry in entries}}


def artifact_entries(directory, source_clips):
    manifest = read(directory / "manifest.json")
    if manifest["schema"] != 1 or set(manifest["clips"]) != set(source_clips):
        raise ValueError("Incompatible candidate manifest")
    entries = []
    for key, source in sorted(source_clips.items()):
        clip = manifest["clips"][key]
        if clip["source_sha256"] != source["sha256"]:
            raise ValueError("Candidate source changed: " + key)
        artifact = manifest["artifacts"][clip["artifact"]]
        path = safe_asset(directory, artifact["path"])
        if sha(path) != clip["artifact"] or path.stat().st_size != artifact["bytes"]:
            raise ValueError("Invalid candidate artifact: " + key)
        entries.append({"key": key, "path": str(path), "format": artifact["format"],
                        "width": artifact["size"][0], "height": artifact["size"][1]})
    return manifest, entries


def compare_assets(args):
    run, baseline = args.run.resolve(), args.baseline.resolve()
    verify_baseline(baseline)
    verify_workload(run, baseline)
    if args.samples < 3:
        raise ValueError("At least three paired probes are required")
    inventory = read(run / "inventory/inventory.json")["clips"]
    keys = run / "inventory/keys.json"
    out = args.out.resolve()
    out.mkdir(parents=False, exist_ok=False)
    control = [{"key": key, "path": str(safe_asset(run / "data/art", c["path"])),
                "format": "png", "width": c["size"][0], "height": c["size"][1]}
               for key, c in sorted(inventory.items())]
    arms = {"original": control}
    manifests = {}
    for index, directory in enumerate(args.candidate):
        manifest, entries = artifact_entries(directory.resolve(), inventory)
        label = manifest["profile"] + "-" + str(index)
        manifests[label] = manifest
        arms[label] = entries
    raw = {label: [] for label in arms}
    labels = list(arms)
    for sample in range(args.samples):
        for label in (labels if sample % 2 == 0 else list(reversed(labels))):
            folder = out / (label + "-sample-" + str(sample))
            folder.mkdir()
            raw[label].append(native_artifact_probe(run / "win/dd-native-presentation-benchmark.exe",
                                                   arms[label], folder))
    browser = {}
    if args.browser:
        for label, entries in arms.items():
            if any(e["format"] != "png" for e in entries):
                browser[label] = {"status": "unsupported raw browser representation"}
                continue
            # The browser probe resolves paths through the isolated staged catalog.
            art = run / "data/art" if label == "original" else args.candidate[int(label.rsplit("-", 1)[1])].resolve() / "data/art"
            target = out / (label + "-browser.json")
            subprocess.run(["node", str(ROOT / "tests_graphics/r2_asset_probe.mjs"),
                            str(art), str(keys), str(target), str(args.samples)], check=True)
            validate_browser(target, [{
                **e, "sha256": sha(Path(e["path"]))
            } for e in entries], args.samples)
            browser[label] = {"path": target.name, "sha256": sha(target)}
    summary = {}
    for label, entries in arms.items():
        samples = raw[label]
        unique = {e["path"]: e for e in entries}
        summary[label] = {
            "artifact_bytes": sum(Path(p).stat().st_size for p in unique),
            "logical_rgba_bytes": sum(e["width"] * e["height"] * 4 for e in unique.values()),
            "serial_sum_of_clip_medians_ms": {
                name: sum(statistics.median(s["spans_ms"][e["key"]][name] for s in samples) for e in entries)
                for name in ("read", "decode", "upload")},
        }
    write(out / "measurements.json", {"schema": 1, "samples": args.samples, "native": raw,
                                      "browser": browser, "summary": summary,
                                      "tool_sha256": sha(Path(__file__)),
                                      "manifest_sha256": {k: sha(d / "manifest.json")
                                                          for k, d in zip(list(manifests), args.candidate)},
                                      "benchmark_sha256": sha(run / "win/dd-native-presentation-benchmark.exe"),
                                      "note": "Serial per-clip sums, not scene latency or GPU residency."})
    print("DD_R2|COMPARE|PASS|" + str(len(arms)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inv = commands.add_parser("inventory")
    for name in ("run", "baseline", "out"):
        inv.add_argument("--" + name, required=True, type=Path)
    inv.add_argument("--samples", type=int, default=3)
    inv.add_argument("--browser", action="store_true")
    au = commands.add_parser("audit")
    au.add_argument("--inventory", required=True, type=Path)
    au.add_argument("--out", required=True, type=Path)
    au.add_argument("--run", type=Path)
    au.add_argument("--baseline", type=Path)
    comp = commands.add_parser("compile")
    for name in ("run", "baseline", "out"):
        comp.add_argument("--" + name, required=True, type=Path)
    comp.add_argument("--keys", type=Path)
    comp.add_argument("--profile", required=True, choices=("control", "reencode", "trim", "atlas", "raw"))
    compare = commands.add_parser("compare-assets")
    for name in ("run", "baseline", "out"):
        compare.add_argument("--" + name, required=True, type=Path)
    compare.add_argument("--candidate", required=True, type=Path, action="append")
    compare.add_argument("--samples", type=int, default=3)
    compare.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    if args.command == "inventory":
        inventory(args)
    elif args.command == "audit":
        audit(args)
    elif args.command == "compile":
        compile_profile(args)
    else:
        compare_assets(args)


if __name__ == "__main__":
    main()
