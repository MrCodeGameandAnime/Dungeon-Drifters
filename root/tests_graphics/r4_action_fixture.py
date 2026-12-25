"""Authored encounter identities for isolated R4 presentation diagnostics."""

import json
from pathlib import Path
import sys
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

from app.content.catalog import get_encounter_spec


def profiles(encounters, drifter_id="branoc"):
    from app.game.new_game import create_new_game
    from app.persistence.envelope import build_profile_envelope, serialize_profile_envelope
    from app.persistence.save_document import build_save_document
    from game_test_support import advance_surface_to

    profile_id = UUID("d4d4d4d4-0000-4000-8000-000000000001")
    result = {}
    for node in encounters:
        game = advance_surface_to(create_new_game(drifter_id), node)
        envelope = build_profile_envelope(
            build_save_document(game), profile_id=profile_id,
            client_save_id=UUID("d4380000-0000-4000-9000-000000000001"),
        )
        result[node] = {"key": f"dungeon-drifters.profile.v1.{profile_id}",
                        "value": serialize_profile_envelope(envelope).decode("utf-8")}
    return result


if __name__ == "__main__":
    encounters = ("surface_warrior_pair", "surface_shaman_pair",
                  "surface_elite_patrol", "surface_goblin_lord")
    if "--profiles" in sys.argv:
        print(json.dumps(profiles(encounters)))
    else:
        print(json.dumps({key: get_encounter_spec(key).enemy_archetype_ids for key in encounters}))
