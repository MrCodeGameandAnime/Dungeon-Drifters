"""Capture SDL frames at the browser reference's controlled timestamps."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from PIL import Image, ImageChops, ImageStat, ImageDraw
from packaged_provenance import cache_values, check_configuration, verify_data

CATALOG_MODULE_SOURCE = Path(__file__).resolve().parents[2] / "web/play/woodland/catalog.mjs"
REPOSITORY = Path(__file__).resolve().parents[3]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_frames(manifest, directory):
    expected = {f"{case['name']}-{time}.png" for case in manifest["captures"] for time in case["frameTimes"]}
    if set(manifest.get("frames_sha256", {})) != expected:
        raise ValueError("browser frame inventory mismatch")
    for name in expected:
        if Path(name).name != name or digest(directory / name) != manifest["frames_sha256"][name]:
            raise ValueError("browser frame identity mismatch: " + name)


def verify_sources(data, site, browser_manifest, cache, benchmark, product):
    check_configuration("authored", cache_values(cache))
    if any(exe.resolve().parent != cache.resolve().parent for exe in (benchmark, product)):
        raise ValueError("capture executables do not share the declared build directory")
    verify_data(data / "game-manifest.json")
    bundle = json.loads((data / "presentation-proof/bundle.json").read_text("utf-8"))
    catalog = json.loads((data / "art/catalog.json").read_text("utf-8"))
    for key in ("catalog_sha256", "projection_sha256", "formations", "boss_formation", "actors", "actions", "scenes"):
        if key not in bundle or catalog.get(key) != bundle[key]:
            raise ValueError("packaged catalog metadata mismatch: " + key)
    if catalog.get("movementFootprints") != bundle.get("footprints"):
        raise ValueError("packaged catalog metadata mismatch: footprints")
    hashes = browser_manifest["hashes"]
    module_hash = browser_manifest["catalog_module_sha256"]
    if module_hash != digest(site / "woodland/catalog.mjs") or module_hash != digest(CATALOG_MODULE_SOURCE):
        raise ValueError("browser catalog module identity mismatch")
    for key, name in (("scene", "scene.mjs"), ("projection", "projection.mjs"), ("catalog", "catalog.json")):
        if hashes[key] != digest(site / "woodland" / name):
            raise ValueError("browser and native source identity mismatch: " + key)
        if key != "catalog" and hashes[key] != bundle[key + "_sha256"]:
            raise ValueError("browser and native source identity mismatch: " + key)
    # The browser build expands environment layers before serializing the catalog.
    resolved = json.loads((site / "woodland/catalog.json").read_text("utf-8"))
    encoded = (json.dumps(resolved, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    if hashlib.sha256(encoded).hexdigest() != bundle["resolved_catalog_sha256"]:
        raise ValueError("browser and native source identity mismatch: resolved catalog")
    if set(bundle["clips"]) != set(catalog["clips"]):
        raise ValueError("packaged artwork inventory differs from bundle")
    browser_art = (site / "assets/woodland").resolve()
    checked_art = {}
    for key, clip in bundle["clips"].items():
        asset = catalog["clips"][key]
        ends, elapsed = [], 0
        for duration in asset["times"]:
            elapsed += duration
            ends.append(elapsed)
        if any(asset[field] != clip[field] for field in ("cell", "pivot", "columns")) or ends != clip["ends"]:
            raise ValueError("packaged catalog clip mismatch: " + key)
        path = (data / "art" / asset["path"]).resolve()
        if not path.is_relative_to((data / "art").resolve()) or digest(path) != clip["sha256"]:
            raise ValueError("packaged artwork identity mismatch: " + key)
        browser_path = (browser_art / resolved["clips"][key]["path"]).resolve()
        if not browser_path.is_relative_to(browser_art):
            raise ValueError("browser artwork path outside asset root: " + key)
        if browser_path not in checked_art:
            checked_art[browser_path] = digest(browser_path)
        if checked_art[browser_path] != clip["sha256"]:
            raise ValueError("browser artwork identity mismatch: " + key)


def verify_native_source(sha, repository=REPOSITORY):
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("native source must be a full commit SHA")

    def git(*args):
        return subprocess.run(["git", *args], cwd=repository, capture_output=True, text=True)

    commit = git("rev-parse", "--verify", sha + "^{commit}")
    if commit.returncode or commit.stdout.strip() != sha:
        raise ValueError("native source commit is unavailable")
    # Capture tooling and documentation may be added after the runtime checkpoint.
    paths = (".", ":(exclude)docs/**", ":(exclude)root/native/tests_game/presentation_frames.py",
             ":(exclude)root/native/tests_game/test_presentation_frames.py")
    diff = git("diff", "--quiet", sha, "--", *paths)
    untracked = git("ls-files", "--others", "--exclude-standard", "--", *paths)
    if diff.returncode or untracked.returncode or untracked.stdout.strip():
        raise ValueError("native source differs from the declared commit")
    tree = git("rev-parse", sha + "^{tree}")
    if tree.returncode:
        raise ValueError("native source tree is unavailable")
    return tree.stdout.strip()


def bind_existing():
    parser = argparse.ArgumentParser(description="Bind verified capture files to a checked source tree.")
    for name in ("report", "native-frames", "browser-frames", "data", "exe", "product-exe", "build-cache", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--native-source-sha", required=True)
    args = parser.parse_args(sys.argv[2:])
    tree = verify_native_source(args.native_source_sha)
    report = json.loads(args.report.read_text("utf-8"))
    manifest_path = args.browser_frames / "manifest.json"
    manifest = json.loads(manifest_path.read_text("utf-8"))
    verify_frames(manifest, args.browser_frames)
    check_configuration("authored", cache_values(args.build_cache))
    identities = {"browser_manifest_sha256": manifest_path, "data_manifest_sha256": args.data / "game-manifest.json",
                  "bundle_sha256": args.data / "presentation-proof/bundle.json", "native_executable_sha256": args.exe,
                  "product_executable_sha256": args.product_exe, "build_cache_sha256": args.build_cache}
    if any(report[key] != digest(path) for key, path in identities.items()):
        raise ValueError("capture artifact identity mismatch")
    if report["source_revision"] != manifest["revision"]:
        raise ValueError("browser revision mismatch")
    for case in report["cases"]:
        for frame in case["frames"]:
            name = f"{case['name']}-{frame['ms']}.png"
            if Path(name).name != name or digest(args.native_frames / name) != frame["native_sha256"]:
                raise ValueError("native frame identity mismatch: " + name)
            if digest(args.browser_frames / name) != frame["browser_sha256"]:
                raise ValueError("browser frame identity mismatch: " + name)
    binding = {"native_source_sha": args.native_source_sha, "native_source_tree": tree,
               "capture_report_sha256": digest(args.report), "browser_reference_revision": manifest["revision"],
               **{key: digest(path) for key, path in identities.items()},
               "scope": "Runtime source equality checked at binding; artifact hashes are not a hermetic build attestation."}
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(binding, out, indent=2)
        out.write("\n")
    print("DD_PRESENTATION|SOURCE_BINDING|PASS|" + args.native_source_sha)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    parser.add_argument("--product-exe", required=True, type=Path)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--browser-frames", required=True, type=Path)
    parser.add_argument("--browser-site", required=True, type=Path)
    parser.add_argument("--build-cache", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="new output directory")
    parser.add_argument("--sheets-output", type=Path, help="optional new directory for review sheets and report")
    args = parser.parse_args()
    manifest = json.loads((args.browser_frames / "manifest.json").read_text("utf-8"))
    if manifest["inputs_sha256"] != digest(args.inputs):
        raise ValueError("browser and native input fixtures differ")
    verify_frames(manifest, args.browser_frames)
    verify_sources(args.data, args.browser_site, manifest, args.build_cache, args.exe, args.product_exe)
    data_manifest = json.loads((args.data / "game-manifest.json").read_text("utf-8"))
    for name in ("art/catalog.json", "presentation-proof/bundle.json"):
        if data_manifest[name] != digest(args.data / name):
            raise ValueError("packaged data identity mismatch: " + name)
    args.output.mkdir(parents=True, exist_ok=False)
    if args.sheets_output:
        args.sheets_output.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_RENDER_DRIVER="software", SDL_AUDIODRIVER="dummy")
    report = {"browser_manifest_sha256": digest(args.browser_frames / "manifest.json"),
              "browser_source_hashes": manifest["hashes"], "source_revision": manifest["revision"],
              "browser_catalog_module_sha256": manifest["catalog_module_sha256"],
              "inputs_sha256": digest(args.inputs), "data_manifest_sha256": digest(args.data / "game-manifest.json"),
              "bundle_sha256": digest(args.data / "presentation-proof/bundle.json"),
              "native_executable_sha256": digest(args.exe), "product_executable_sha256": digest(args.product_exe),
              "build_cache_sha256": digest(args.build_cache),
              "disposition": "captures only; visual acceptance requires review", "cases": []}
    for case in manifest["captures"]:
        name = case["name"]
        rows, results = [], []
        for time in case["frameTimes"]:
            native = args.output / f"{name}-{time}.png"
            browser = args.browser_frames / f"{name}-{time}.png"
            command = [str(args.exe.resolve()), "--data", str(args.data.resolve()), "--fixture", str(args.inputs.resolve()),
                       "--mode", "proof", "--case", name, "--width", "1920", "--height", "1080",
                       "--sample-ms", str(time), "--capture", str(native.resolve())]
            subprocess.run(command, env=env, check=True, capture_output=True, text=True)
            with Image.open(browser) as b, Image.open(native) as n:
                a, c = b.convert("RGB"), n.convert("RGB")
                if a.size != (1920, 1080) or c.size != a.size:
                    raise ValueError("unexpected frame size")
                difference = ImageStat.Stat(ImageChops.difference(a, c)).mean
                rows.append((time, a.resize((640, 360)), c.resize((640, 360))))
            results.append({"ms": time, "browser_sha256": digest(browser), "native_sha256": digest(native),
                            "mean_absolute_rgb": difference})
        sheet = Image.new("RGB", (1280, len(rows) * 384), "#171b16")
        draw = ImageDraw.Draw(sheet)
        for i, (time, browser, native) in enumerate(rows):
            y = i * 384
            draw.text((8, y + 4), f"Web | {time} ms", fill="white")
            draw.text((648, y + 4), "SDL native", fill="white")
            sheet.paste(browser, (0, y + 24)); sheet.paste(native, (640, y + 24))
        sheet.save((args.sheets_output or args.output) / f"{name}-comparison.jpg", quality=87)
        report["cases"].append({"name": name, "scene": case["sceneId"], "frames": results})
    (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n", "utf-8")
    if args.sheets_output:
        (args.sheets_output / "report.json").write_text(json.dumps(report, indent=2) + "\n", "utf-8")
    print(f"DD_PRESENTATION|FRAMES|CAPTURE_COMPLETE|{len(report['cases'])} sequences")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--bind-existing"]:
        bind_existing()
    else:
        main()
