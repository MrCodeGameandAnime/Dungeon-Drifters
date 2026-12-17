"""Create or validate disposable profiles using the CPython save coordinator."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "native/python")]

from app.persistence.envelope import parse_profile_envelope, serialize_profile_envelope
from dd_native_game import GameHost
from dd_native_storage import NativeSavePort


class FixtureStorage:
    def __init__(self, path):
        self.path = path

    def read(self):
        return self.path.read_text("utf-8") if self.path.exists() else None

    def write(self, value):
        with self.path.open("x", encoding="utf-8", newline="") as output:
            output.write(value)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("create", "verify"))
    parser.add_argument("profile", type=Path)
    args = parser.parse_args()
    if args.mode == "create":
        host = GameHost(NativeSavePort(FixtureStorage(args.profile)))
        host.execute({"version": 1, "op": "start", "drifter_id": "azhvielle"})
        host.execute({"version": 1, "op": "command", "command": {
            "kind": "overworld_action", "action": "options"}})
        host.execute({"version": 1, "op": "command", "command": {
            "kind": "overworld_action", "action": "save"}})
        if not args.profile.is_file():
            raise AssertionError("fixture was not written")
    data = args.profile.read_bytes()
    envelope = parse_profile_envelope(data)
    assert serialize_profile_envelope(envelope) == data
    print(f"DD_NATIVE|CROSS_READ|PASS|sequence={envelope.local_sequence}")
