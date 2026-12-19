"""Compare matched native captures without retaining generated artwork."""

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageStat


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def difference(a, b):
    if a.size != b.size:
        raise ValueError("Capture dimensions differ")
    diff = ImageChops.difference(a, b)
    r, g, blue = diff.split()
    histogram = ImageChops.lighter(ImageChops.lighter(r, g), blue).histogram()
    return {"mae": sum(ImageStat.Stat(diff).mean) / 3, "maximum": diff.getextrema(),
            "fraction_over_16": sum(histogram[17:]) / sum(histogram),
            "fraction_over_64": sum(histogram[65:]) / sum(histogram)}


def compare(folder):
    results = []
    for control in sorted(folder.glob("*-control.png")):
        candidate = control.with_name(control.name.replace("-control.png", "-atlas.png"))
        with Image.open(control) as first, Image.open(candidate) as second:
            a, b = first.convert("RGB"), second.convert("RGB")
            metrics = difference(a, b)
            # A two-pixel translation must be distinguishable from a matching frame.
            shifted = ImageChops.offset(b, 2, 0)
            if difference(a, shifted)["mae"] <= metrics["mae"]:
                raise ValueError("Visual negative control was not detected")
            results.append({"frame": control.name.removesuffix("-control.png"), "size": a.size,
                            "control_sha256": digest(control), "candidate_sha256": digest(candidate), **metrics})
    if len(results) != 12:
        raise ValueError("Expected twelve matched captures")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--captures", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with args.out.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump({"schema": 1, "frames": compare(args.captures)}, stream, sort_keys=True, separators=(",", ":"))
        stream.write("\n")


if __name__ == "__main__":
    main()
