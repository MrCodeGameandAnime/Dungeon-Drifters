"""Run isolated SDL proof measurements; does not qualify physical input or display."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", required=True, type=Path)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--fixture", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--visible", action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be a new file")
    base = [str(args.exe.resolve()), "--data", str(args.data.resolve()),
            "--fixture", str(args.fixture.resolve())]
    if args.visible:
        base.append("--visible")
    result = {"exe_sha256": hashlib.sha256(args.exe.read_bytes()).hexdigest(),
              "fixture_sha256": hashlib.sha256(args.fixture.read_bytes()).hexdigest(),
              "visible": args.visible, "cold": [], "warm": [], "equal_packet_replay": None}

    def run(mode, seconds):
        completed = subprocess.run(base + ["--mode", mode, "--seconds", str(seconds)],
                                   capture_output=True, text=True, check=True)
        return json.loads(completed.stdout)

    def save():
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    for pair in range(5):
        order = ("legacy", "proof") if pair % 2 == 0 else ("proof", "legacy")
        for mode in order:
            result["cold"].append(run(mode, 0))
        save()
    for pair in range(5):
        order = ("legacy", "proof") if pair % 2 == 0 else ("proof", "legacy")
        for mode in order:
            result["warm"].append(run(mode, 60))
            save()
        print(f"Completed warm pair {pair + 1}/5", flush=True)
    result["equal_packet_replay"] = run("replay", 10)
    save()


if __name__ == "__main__":
    main()
