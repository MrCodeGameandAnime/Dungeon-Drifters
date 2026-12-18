"""Collect balanced P6 cold diagnostics; a completed run is not a qualification pass."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from p6 import FIXTURE, ROOT, directory, paired_ratio, revision, sha, site, verify_baseline, verify_workload, write
from p6_report import ARMS, METRICS, normalize


def execute(args, output, name):
    result = subprocess.run([str(a) for a in args], cwd=ROOT, capture_output=True, text=True)
    (output / (name + ".stdout")).write_text(result.stdout, encoding="utf-8")
    (output / (name + ".stderr")).write_text(result.stderr, encoding="utf-8")
    if result.returncode:
        raise ValueError(f"{name} failed ({result.returncode}); logs retained")
    return result.stdout


def windows(run, baseline, output, start=0, visible=False):
    output.mkdir(exist_ok=True)
    roots = {"legacy": (run, "legacy"), "proof": (run, "proof"),
             "frozen-legacy": (baseline, "legacy"), "frozen-proof": (baseline, "proof")}
    result = {}
    for kind, arms in ARMS.items():
        result[kind] = []
        for i in range(start, start + 20):
            order = list(arms if i % 2 == 0 else reversed(arms))
            pair = {"order": order}
            for arm in order:
                root, mode = roots[arm]
                args = [root / "win/dd-native-presentation-benchmark.exe", "--data", run / "data", "--fixture", FIXTURE,
                        "--mode", mode, "--seconds", "0", "--startup"]
                if visible:
                    args.append("--visible")
                sample = json.loads(execute(args, output, f"{kind}-{i}-{arm}"))
                if sample["mode"] != mode:
                    raise ValueError("Windows benchmark mode mismatch")
                pair[arm] = {"scene_ms": sample["first_scene_ms"],
                             "interaction_ms": sample["first_scene_ms"] + sample["first_action_ms"],
                             "texture_bytes": sample["texture_bytes"]}
            result[kind].append(pair)
    return result


def needs_extension(comparisons, launch=False):
    for kind, (a, b) in ARMS.items():
        for metric in METRICS + (("launch_scene_ms", "launch_interaction_ms") if launch else ()):
            rows = comparisons[kind]
            ratio = paired_ratio([r[a][metric] for r in rows], [r[b][metric] for r in rows])
            if ratio["low"] <= 1.10 < ratio["high"]:
                return True
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "baseline", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--host", choices=("browser", "windows"), required=True)
    parser.add_argument("--visible", action="store_true")
    parser.add_argument("--fresh-process", action="store_true")
    args = parser.parse_args()
    if (args.visible and args.host != "windows") or (args.fresh_process and args.host != "browser"):
        parser.error("--visible is Windows-only; --fresh-process is browser-only")
    try:
        run, baseline = directory(args.run), directory(args.baseline)
        controls = verify_baseline(baseline)
        verify_workload(run, baseline)
        artifacts = {"fixture": FIXTURE, "wasm": run / "wasm/present.wasm", "glue": run / "wasm/present.mjs",
                     "manifest": run / "wasm/manifest.json", "site_module": site(run) / "woodland/presentation_wasm.mjs",
                     "instrumented_control": baseline / "win/dd-native-presentation-benchmark.exe"}
        if args.host == "windows":
            artifacts["benchmark"] = run / "win/dd-native-presentation-benchmark.exe"
        before = {name: sha(path) for name, path in artifacts.items()}
        output = args.output.resolve()
        output.mkdir(parents=False, exist_ok=False)
        if args.host == "windows":
            name = "visible" if args.visible else "hidden"
            folder = output / ("visible" if args.visible else "cold")
            result = windows(run, baseline, folder, visible=args.visible)
            if needs_extension(normalize(result)):
                extra = windows(run, baseline, folder, start=20, visible=args.visible)
                for kind in ARMS:
                    result[kind].extend(extra[kind])
            write(output / (name + ".json"), result)
        else:
            def browser_batch(label):
                folder = output / label
                cmd = ["node", ROOT / "tests_graphics/p6_startup.mjs", site(run), run / "wasm", folder,
                       "--cold-only", "--pairs=20", f"--frozen-site={site(baseline)}",
                       f"--frozen-proof={baseline / 'wasm'}"]
                if args.fresh_process:
                    cmd.append("--fresh-process")
                execute(cmd, output, label)
                return json.loads((folder / "browser-cold.json").read_text(encoding="utf-8"))

            raw = browser_batch("browser-20")
            if needs_extension(normalize(raw["comparisons"], browser=True), launch=args.fresh_process):
                extra = browser_batch("browser-extra-20")
                if raw["browser"] != extra["browser"] or raw["conditions"] != extra["conditions"]:
                    raise ValueError("Browser conditions changed between batches")
                for kind in ARMS:
                    raw["comparisons"][kind].extend(extra["comparisons"][kind])
                raw["pairs"] = 40
            write(output / "browser-cold.json", raw)
        if before != {name: sha(path) for name, path in artifacts.items()}:
            raise ValueError("Candidate or instrumented control changed during collection")
        write(output / "identity.json", {"revision": revision(), "control_revision": controls["revision"],
              "controls_sha256": sha(baseline / "p6-controls.json"),
              "artifacts": before, "host": args.host,
              "visible": args.visible, "fresh_process": args.fresh_process})
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 2
    print("Cold diagnostics collected; complete qualification is separate.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
