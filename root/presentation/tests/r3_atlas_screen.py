"""Compare two packaged atlases with a fixed native barrier and publish evidence."""

import argparse
import gzip
import json
from pathlib import Path
import subprocess

from r3 import FIXTURE, digest, read, sha, source_identity, verify_baseline
from p6 import paired_ratio

CASES = ("branoc", "zhaivra", "woodland-rest")
ARMS = ("control", "group")


def summary(rows, browser):
    indexed = {(r["name"], r["arm"], r["pair"]): r for r in rows}
    expected = {(name, arm, pair) for name in CASES for arm in ARMS for pair in range(5)}
    if len(indexed) != len(rows) or set(indexed) != expected:
        raise ValueError("Incomplete atlas pairs")
    result = {}
    for name in CASES:
        fields = ("scene", "imageRequests", "encodedBytes") if browser else ("scene", "textureBytes")
        if name != "woodland-rest":
            fields += ("pose", "actionReady") if browser else ("actionSetup",)
        result[name] = {field: paired_ratio([indexed[name, "control", i][field] for i in range(5)],
                                             [indexed[name, "group", i][field] for i in range(5)])
                        for field in fields}
    return result


def native_rows(exe, control, group):
    rows = []
    for pair in range(5):
        for name in CASES:
            for arm in (ARMS if pair % 2 == 0 else reversed(ARMS)):
                data = control if arm == "control" else group
                args = [str(exe), "--data", str(data), "--fixture", str(FIXTURE), "--case", name,
                        "--seconds", "0", "--startup"]
                sample = json.loads(subprocess.run(args, capture_output=True, text=True, check=True).stdout)
                if sample["case"] != name or sample["mode"] != "proof" or sample["first_scene_ms"] <= 0:
                    raise ValueError("Invalid native atlas sample")
                row = {"name": name, "arm": arm, "pair": pair, "scene": sample["first_scene_ms"],
                       "textureBytes": sample["texture_bytes"], "renderer": sample["renderer"]}
                if name != "woodland-rest":
                    row["actionSetup"] = sample["first_action_ms"]
                rows.append(row)
    return rows


def package_identity(data):
    root = data / "presentation-assets"
    manifest = read(root / "manifest.json")
    package = read(data / "game-manifest.json")
    if sha(root / "manifest.json") != package["presentation-assets/manifest.json"]:
        raise ValueError("Native atlas manifest is not registered")
    for key, page in manifest["artifacts"].items():
        if sha(root / page["path"]) != key or package["presentation-assets/" + page["path"]] != key:
            raise ValueError("Native atlas image identity mismatch")
    return {"manifest": sha(root / "manifest.json"), "bundle": manifest["bundle_sha256"],
            "pages": len(manifest["artifacts"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "native-control", "native-group", "benchmark", "browser", "native-visual",
                 "browser-visual", "amplification", "repeat-manifest", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    verify_baseline(args.baseline)
    identities = [package_identity(p) for p in (args.native_control, args.native_group)]
    if identities[0]["bundle"] != identities[1]["bundle"] or identities[0]["manifest"] == identities[1]["manifest"]:
        raise ValueError("Atlas comparison identity mismatch")
    browser = read(args.browser)
    native_visual, browser_visual = read(args.native_visual), read(args.browser_visual)
    if len(native_visual["frames"]) != 12 or len(browser_visual["frames"]) != 18 or any(
            r["shifted_mae"] <= r["mae"] for r in browser_visual["frames"]):
        raise ValueError("Incomplete atlas visual evidence")
    amplification = read(args.amplification)
    if amplification["grouped_manifest_sha256"] != sha(args.repeat_manifest):
        raise ValueError("Grouped builds differ")
    native = native_rows(args.benchmark, args.native_control, args.native_group)
    result = {"schema": 1, "source": source_identity(), "benchmark_sha256": sha(args.benchmark),
              "packages": identities, "amplification_sha256": sha(args.amplification),
              "amplification": amplification, "browser": browser, "native": native,
              "browser_summary": summary(browser["rows"], True), "native_summary": summary(native, False),
              "native_visual": native_visual, "browser_visual": browser_visual,
              "limits": "R2 experimental atlas host; fixed full barrier; OS caches retained; logical bytes, not GPU residency"}
    data = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
    with args.out.open("xb") as out:
        with gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as archive:
            archive.write(data)
    print("DD_R3|ATLAS_SCREEN|PASS|" + sha(args.out))


if __name__ == "__main__":
    main()
