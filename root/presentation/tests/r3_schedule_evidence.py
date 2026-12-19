"""Export validated scheduling screens without machine-local paths."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from r3 import digest, read, sha
from r3_schedule import summarize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screen", type=Path, required=True)
    parser.add_argument("--initial-browser", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    value = read(args.screen)
    upload = value["identity"].get("upload", "one")
    if value["schema"] != 1 or value["summary"] != summarize(value["rows"], upload):
        raise ValueError("Incomplete scheduling evidence")
    result = {"schema": 1, "screen_sha256": sha(args.screen), "screen": value}
    if args.initial_browser:
        if value["identity"]["host"] != "browser":
            raise ValueError("Preliminary browser evidence requires a browser screen")
        preliminary = read(args.initial_browser)
        def keys(rows):
            return [(r["name"], r["policy"], r["pair"], tuple(sorted(r["condition"].items()))) for r in rows]

        initial_keys = keys(preliminary["rows"])
        if len(set(initial_keys)) != len(initial_keys) or set(initial_keys) != set(keys(value["rows"])):
            raise ValueError("Incomplete preliminary screen")
        result["preliminary"] = {"sha256": sha(args.initial_browser), "source_identity": None,
                                 "description": "Earlier prototype; no frozen source identity",
                                 "screen": preliminary}
    data = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
    with args.out.open("xb") as out:
        with gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as archive:
            archive.write(data)
    print("DD_R3|SCHEDULE_EVIDENCE|PASS|" + hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
