"""Exercise large Hub projections and save recovery with a valid test fixture."""

import argparse
import sys
import tempfile
from pathlib import Path

from qualify_bridge import equal
from soak import MemoryHost

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

from app.content.hub_economy import SUPPLY_ITEMS
from app.persistence.save_document import build_save_document
from game_test_support import completed_hub_game


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", required=True, type=Path)
    parser.add_argument("--package", required=True, type=Path)
    parser.add_argument("--iterations", type=int, default=20)
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("iterations must be positive")

    # Existing valid Hub setup isolates menu load; it is not a campaign journey.
    game = completed_hub_game()
    items = {item.item_id: 3 for item in SUPPLY_ITEMS}
    game.party_state.add_shared_items(items)
    document = build_save_document(game)

    with tempfile.TemporaryDirectory() as cwd:
        host = MemoryHost([str(args.host.resolve()), str(args.package.resolve()),
                           "--pipe-stats"], cwd)
        try:
            for index in range(args.iterations):
                host.call("restore", document=document, seed=193 + index)
                initial = host.call("inspect")["state"]
                assert initial["party"]["shared_items"] == items
                for action in ("vendors", "merchant", "back", "back", "hub_inventory",
                               "back", "options"):
                    host.call("overworld", action=action)
                host.call("fail_next_save")
                failed, _ = host.send("save")
                assert not failed["ok"] and failed["document"] is None
                document = host.call("save")["document"]
                state = host.call("inspect")["state"]
                assert state["party"]["shared_items"] == items
                host.call("close")
                host.call("restore", document=document, seed=193 + index)
                equal(state, host.call("inspect")["state"])
                host.call("close")
            print("DD_NATIVE|HUB_STRESS|PASS|iterations=%d|items=%d|samples=%d|"
                  "max_retained=%d|largest_free_min=%d|max_gc_us=%d" % (
                      args.iterations, len(items), host.samples, host.max_retained,
                      host.min_largest_free, host.max_gc_us))
        finally:
            host.close()


if __name__ == "__main__":
    main()
