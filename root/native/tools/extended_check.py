"""Run the same focused inventory and story checks against the Windows host."""

import argparse
import base64
import json
import subprocess
import sys
import tempfile
from pathlib import Path

NATIVE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NATIVE / "tests"))
from extended_stress import run
from soak import MemoryHost


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", required=True, type=Path)
    parser.add_argument("--package", required=True, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as cwd:
        host = MemoryHost([str(args.host.resolve()), str(args.package.resolve()), "--pipe-stats"], cwd)
        try:
            for mode in ("inventory", "story"):
                encoded = subprocess.check_output([
                    sys.executable, str(NATIVE / "tools" / "device_cross_read.py"),
                    "make-stress", "--mode", mode,
                ])
                request = json.loads(base64.b64decode(encoded))
                host.call("restore", document=request["document"], seed=request["seed"])
                run(host)
                host.call("close")
        finally:
            host.close()


if __name__ == "__main__":
    main()
