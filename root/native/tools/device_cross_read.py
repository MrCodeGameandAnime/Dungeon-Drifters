"""Prepare and verify synthetic cross-runtime save restores on Android."""

import argparse
import base64
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from compare import checkpoints
from qualify_bridge import equal, restore


def saved_checkpoint(path):
    trace = path.read_text(encoding="utf-8")
    return next(item for item in checkpoints(trace)
                if item["request"]["op"] == "save" and item["document"] is not None)


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("make")
    make.add_argument("--source-trace", required=True, type=Path)
    commands.add_parser("make-hub")
    stress = commands.add_parser("make-stress")
    stress.add_argument("--mode", choices=("inventory", "story"), required=True)
    settlement = commands.add_parser("verify-settlement")
    settlement.add_argument("--android-trace", required=True, type=Path)
    verify = commands.add_parser("verify")
    verify.add_argument("--source-trace", required=True, type=Path)
    verify.add_argument("--android-trace", required=True, type=Path)
    verify.add_argument("--host", required=True, type=Path)
    verify.add_argument("--package", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "verify-settlement":
        trace = args.android_trace.read_text(encoding="utf-8")
        prefix = "DD_NATIVE|RESTORE_RESPONSE|"
        responses = [json.loads(line[len(prefix):]) for line in trace.splitlines()
                     if line.startswith(prefix)]
        assert len(responses) == 1 and responses[0].get("ok")
        assert "DD_NATIVE|SETTLEMENT_RECOVERY|PASS" in trace
        assert "DD_NATIVE|ANDROID_STAGE|SCENARIO_OK" in trace
        print("DD_NATIVE|DEVICE_SETTLEMENT|PASS")
        return
    if args.command in ("make", "make-hub", "make-stress"):
        if args.command in ("make-hub", "make-stress"):
            root = Path(__file__).resolve().parents[2]
            sys.path[:0] = [str(root / "src"), str(root), str(root / "tests")]
            from game_test_support import completed_hub_game
            from app.persistence.save_document import build_save_document

            if args.command == "make-stress" and args.mode == "story":
                from test_m86_character_stories import _floor_four_midpoint_game

                game = _floor_four_midpoint_game(("azhvielle", "joruun"))
            else:
                game = completed_hub_game()
            if args.command == "make-stress":
                from app.content.hub_economy import SUPPLY_ITEMS

                game.party_state.add_shared_items({item.item_id: 3 for item in SUPPLY_ITEMS})
            document = build_save_document(game)
        else:
            document = saved_checkpoint(args.source_trace)["document"]
        request = {"version": 1, "id": 1, "op": "restore", "seed": 193,
                   "document": document}
        encoded = json.dumps(request, ensure_ascii=True, separators=(",", ":"))
        print(base64.b64encode(encoded.encode("ascii")).decode("ascii"))
        return

    saved = saved_checkpoint(args.source_trace)
    prefix = "DD_NATIVE|RESTORE_RESPONSE|"
    lines = args.android_trace.read_text(encoding="utf-8").splitlines()
    responses = [json.loads(line[len(prefix):]) for line in lines if line.startswith(prefix)]
    assert len(responses) == 4 and all(response.get("ok") for response in responses)
    equal(saved["state"], responses[1]["state"])
    assert responses[2]["view"]["eligibility"] is None
    assert responses[3]["view"]["eligibility"] is not None
    commands = ([sys.executable, str(Path(__file__).resolve().parents[1] / "tests" / "stdio_host.py")],
                [str(args.host.resolve()), str(args.package.resolve()), "--pipe"])
    with tempfile.TemporaryDirectory() as cwd:
        for command in commands:
            restore(command, cwd, saved["document"], saved["state"])
    print("DD_NATIVE|DEVICE_CROSS_READ|PASS|Android, CPython, Windows VM")


if __name__ == "__main__":
    main()
