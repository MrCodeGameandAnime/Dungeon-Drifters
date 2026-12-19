"""Publish a deterministic, path-free R3 browser screening record."""

import argparse
import gzip
import json
from pathlib import Path

from r3 import ROOT, browser_summary, digest, read, require_hash, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    summary = read(args.run / "summary.json")
    require_hash(args.run / "raw.json", summary["raw_sha256"])
    raw = read(args.run / "raw.json")
    if browser_summary(raw, summary["pairs"], True) != summary["summary"]:
        raise ValueError("Browser summary does not match the raw pairs")
    docs = ROOT.parent / "docs/current/native"
    require_hash(docs / "p6-r3-r2-overlap.patch", summary["identity"]["overlap_patch"])
    require_hash(ROOT / "tests_graphics/fixtures/r3_verified_images.mjs", raw["identity"]["helper"])
    if raw["identity"]["atlas_module"] != summary["identity"]["atlas_overlap_module"]:
        raise ValueError("Atlas identity mismatch")
    value = {"schema": 1, "scope": "five paired screening runs, not adoption qualification",
             "canonical_patch_sha256": sha(docs / "p6-r3-browser-overlap.patch"),
             "summary": summary, "raw": raw}
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
    with args.out.open("xb") as out:
        with gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as archive:
            archive.write(data)
    print("DD_R3|BROWSER_EVIDENCE|PASS|" + digest(value))


if __name__ == "__main__":
    main()
