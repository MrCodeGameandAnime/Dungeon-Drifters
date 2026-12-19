"""Publish path-free R3 native worker screening evidence."""

import argparse
import gzip
import json
from pathlib import Path

from r3 import digest, read, upload_summary, worker_summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--uploads", action="store_true")
    args = parser.parse_args()
    if args.uploads:
        value = read(args.run / "uploads.json")
        if value["summary"] != upload_summary(value["records"]):
            raise ValueError("Incomplete upload evidence")
        for row in value["records"]:
            sample = row["sample"]
            if sum(f["uploads"] for f in sample["frames"]) + sample["early_count"] != sample["jobs"]:
                raise ValueError("Missing upload")
    else:
        value = read(args.run / "workers.json")
        verify_workers(value)
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
    with args.out.open("xb") as out:
        with gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as archive:
            archive.write(data)
    print("DD_R3|NATIVE_EVIDENCE|PASS|" + digest(value))


def verify_workers(value):
    if value["summary"] != worker_summary(value["records"], 5) or len(value["verification"]) != 9:
        raise ValueError("Incomplete worker evidence")
    for case in ("branoc", "zhaivra", "woodland-rest"):
        samples = [s for s in value["verification"] if s["case"] == case]
        if {s["workers"] for s in samples} != {0, 1, 2} or any(
                not s["checks"] or not s["reference_pixels_match"] or s["pixels"] != samples[0]["pixels"]
                for s in samples):
            raise ValueError("Worker pixel or lifecycle verification failed")


if __name__ == "__main__":
    main()
