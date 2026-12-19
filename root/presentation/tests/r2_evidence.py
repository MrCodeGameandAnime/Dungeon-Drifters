"""Bundle R2 measurements without local paths, generated art or executables."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sanitize(value):
    if isinstance(value, dict):
        return {sanitize(k): sanitize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize(v) for v in value]
    if isinstance(value, str):
        value = re.sub(r"http://127\.0\.0\.1:\d+", "http://localhost", value)
        if re.match(r"^[A-Za-z]:[\\/]", value):
            raise ValueError("Absolute local path in evidence")
    return value


def bundle(run):
    files = {"inventory": run / "inventory-v2/inventory.json", "inventory_native": run / "inventory-v2/native.json",
             "inventory_browser": run / "inventory-v2/browser.json", "ownership": run / "audit-v2.json",
             "asset_comparison": run / "r2-comparison-v2/measurements.json", "visual": run / "r2-visual.json",
             "startup_statistics": run / "r2-statistics.json", "sampled_usage": run / "r2-usage.json",
             "browser_visual": run / "r2-browser-visual.json",
             "native_summary": run / "r2-native-cold/summary.json"}
    for name in ("reencode", "trim", "atlas", "raw", "atlas-repeat"):
        files["manifest_" + name] = run / ("r2-" + name) / "manifest.json"
    for name in ("original", "reencode-0", "trim-1", "atlas-2"):
        files["browser_assets_" + name] = run / "r2-comparison-v2" / (name + "-browser.json")
    for folder in sorted((run / "r2-browser-cold").glob("batch-*")):
        files["browser_" + folder.name] = folder / "browser-cold.json"
    files["browser_summary"] = run / "r2-browser-cold/summary.json"
    native_pairs = run / "r2-native-cold/pairs.jsonl"
    content = {name: read(path) for name, path in files.items()}
    content["native_pairs"] = [json.loads(line) for line in native_pairs.read_text(encoding="utf-8").splitlines()]
    if sha(files["manifest_atlas"]) != sha(files["manifest_atlas-repeat"]):
        raise ValueError("Atlas repeat is not identical")
    controls = read(run / "p6-controls.json")
    content["control"] = {key: controls[key] for key in ("revision", "frozen_executables", "conditions")}
    content["original_file_sha256"] = {name: sha(path) for name, path in files.items()}
    content["original_file_sha256"]["native_pairs"] = sha(native_pairs)
    content["original_file_sha256"]["p6_controls"] = sha(run / "p6-controls.json")
    content["original_file_sha256"]["p6_assets"] = sha(run / "p6-assets.json")
    patch = Path(__file__).resolve().parents[3] / "docs/current/native/p6-r2-rejected-host.patch"
    content["original_file_sha256"]["rejected_host_patch"] = sha(patch)
    return sanitize({"schema": 1, "evidence": content})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--replace-sha256", help="Replace only an existing generated file with this digest")
    args = parser.parse_args()
    data = json.dumps(bundle(args.run), sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
    if args.replace_sha256:
        if not args.out.is_file() or sha(args.out) != args.replace_sha256.lower():
            raise ValueError("Existing evidence digest does not match")
        with NamedTemporaryFile(dir=args.out.parent, delete=False) as output:
            temporary = Path(output.name)
            with gzip.GzipFile(filename="", mode="wb", fileobj=output, mtime=0) as compressed:
                compressed.write(data)
        try:
            os.replace(temporary, args.out)
        finally:
            temporary.unlink(missing_ok=True)
    else:
        with args.out.open("xb") as output:
            with gzip.GzipFile(filename="", mode="wb", fileobj=output, mtime=0) as compressed:
                compressed.write(data)
    print("DD_R2|EVIDENCE|PASS|" + sha(args.out))


if __name__ == "__main__":
    main()
