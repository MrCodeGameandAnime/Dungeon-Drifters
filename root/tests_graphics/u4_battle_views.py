"""Emit isolated, authoritative combat projections for the portable UI contract."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "native/python")]

from dd_native_game import GameHost
from app.persistence.save_port_contract import SaveLoadStatus
from types import SimpleNamespace


class MemoryPort:
    def inspect(self):
        return SimpleNamespace(status=SaveLoadStatus.MISSING)

    def load(self):
        return SimpleNamespace(status=SaveLoadStatus.MISSING)

    def save(self, _game):
        return SimpleNamespace(status=SaveLoadStatus.SAVED)


def projections():
    result = {}
    for drifter in ("branoc", "azhvielle", "zhaivra", "joruun"):
        host = GameHost(MemoryPort())
        host.execute({"version": 1, "op": "start", "drifter_id": drifter})
        combat = host.execute({"version": 1, "op": "enter"})["combat"]
        assert combat["action_opportunity"] and combat["offers"]
        result[drifter] = combat
    return result


if __name__ == "__main__":
    print(json.dumps(projections(), separators=(",", ":")))
