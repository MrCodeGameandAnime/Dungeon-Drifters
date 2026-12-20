"""Build a valid, isolated Rest save for live browser presentation screening."""

import json
from pathlib import Path
import sys
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

from app.game.new_game import create_new_game
from app.persistence.envelope import build_profile_envelope, serialize_profile_envelope
from app.persistence.save_document import build_save_document
from game_test_support import advance_surface_to


if __name__ == "__main__":
    starter = sys.argv[1]
    if starter not in ("branoc", "zhaivra"):
        raise ValueError("Unsupported screening starter")
    game = create_new_game(starter)
    advance_surface_to(game, "surface_rest_after_warrior_solo")
    profile_id = UUID("d4d4d4d4-0000-4000-8000-000000000001")
    envelope = build_profile_envelope(build_save_document(game), profile_id=profile_id,
                                      client_save_id=UUID("d4380000-0000-4000-9000-000000000001"))
    print(json.dumps({"key": f"dungeon-drifters.profile.v1.{profile_id}",
                      "value": serialize_profile_envelope(envelope).decode("utf-8")}))
