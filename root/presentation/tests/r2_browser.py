"""Independent browser startup comparison for the opt-in R2 package."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from p6 import ROOT, paired_ratio, sha, site, verify_baseline, write
from p6_report import ARMS, normalize


def verify(run, baseline, browser_site, proof):
    verify_baseline(baseline)
    outer = json.loads((proof / "manifest.json").read_text(encoding="utf-8"))
    manifest = proof / "compiled-assets/manifest.json"
    if sha(manifest) != outer["compiled_assets_sha256"]:
        raise ValueError("Compiled browser manifest changed")
    if any(sha(proof / name) != digest for name, digest in outer["files"].items()):
        raise ValueError("Browser proof package changed")
    compiled = json.loads(manifest.read_text(encoding="utf-8"))
    for artifact in compiled["artifacts"].values():
        path = (manifest.parent / artifact["path"]).resolve()
        if manifest.parent.resolve() not in path.parents or sha(path) != Path(artifact["path"]).stem:
            raise ValueError("Compiled browser image changed")
    return {"module": sha(browser_site / "woodland/presentation_wasm.mjs"), "manifest": sha(manifest),
            "proof": {name: sha(proof / name) for name in outer["files"]},
            "harness": sha(ROOT / "tests_graphics/p6_startup.mjs")}


def evaluate(raw):
    rows = normalize(raw, browser=True)
    ratios = {}
    for kind, (control, candidate) in ARMS.items():
        metrics = rows[kind][0][control].keys()
        ratios[kind] = {metric: paired_ratio([r[control][metric] for r in rows[kind]],
                                              [r[candidate][metric] for r in rows[kind]]) for metric in metrics}
    return ratios


def collect(run, baseline, browser_site, proof, output, fresh=False):
    identity = verify(run, baseline, browser_site, proof)
    output.mkdir(parents=True, exist_ok=False)
    combined = None
    for batch in range(2):
        folder = output / ("batch-" + str(batch + 1))
        args = ["node", ROOT / "tests_graphics/p6_startup.mjs", browser_site, proof, folder,
                "--cold-only", "--pairs=20", "--compiled-assets", "--frozen-site=" + str(site(baseline)),
                "--frozen-proof=" + str(baseline / "wasm")]
        if fresh:
            args.append("--fresh-process")
        subprocess.run([str(arg) for arg in args], check=True)
        raw = json.loads((folder / "browser-cold.json").read_text(encoding="utf-8"))
        if combined is None:
            combined = raw
        else:
            if (raw["browser"], raw["conditions"]) != (combined["browser"], combined["conditions"]):
                raise ValueError("Browser conditions changed")
            for kind in ARMS:
                combined["comparisons"][kind].extend(raw["comparisons"][kind])
            combined["pairs"] = 40
        ratios = evaluate(combined["comparisons"])
        if batch or not any(r["low"] <= 1.10 < r["high"] for group in ratios.values() for r in group.values()):
            break
    if identity != verify(run, baseline, browser_site, proof):
        raise ValueError("Browser candidate changed during collection")
    failed = [kind + "/" + metric for kind, group in ratios.items() for metric, r in group.items() if r["low"] > 1.10]
    uncertain = [kind + "/" + metric for kind, group in ratios.items() for metric, r in group.items()
                 if r["low"] <= 1.10 < r["high"]]
    decision = "REVISE" if failed else "HOLD" if uncertain else "PASS"
    write(output / "summary.json", {"schema": 1, "identity": identity, "browser": combined["browser"],
          "conditions": combined["conditions"], "decision": decision, "failed": failed,
          "uncertain": uncertain, "ratios": ratios})
    return decision


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "baseline", "site", "proof", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--fresh-process", action="store_true")
    args = parser.parse_args()
    try:
        decision = collect(args.run.resolve(), args.baseline.resolve(), args.site.resolve(), args.proof.resolve(),
                           args.out.resolve(), args.fresh_process)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 2
    print("DD_R2|BROWSER_COLD|" + decision)
    return {"PASS": 0, "REVISE": 1, "HOLD": 2}[decision]


if __name__ == "__main__":
    sys.exit(main())
