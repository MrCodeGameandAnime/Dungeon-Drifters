"""Emit valid saved profiles at the standalone Surface presentation locations."""

import json
from pathlib import Path
import sys
from uuid import UUID


ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from app.game.new_game import create_new_game
from app.persistence.envelope import build_profile_envelope, serialize_profile_envelope
from app.persistence.save_document import build_save_document
from game_test_support import advance_surface_to, hub_game


LOCATIONS = (
    ("surface_rest_after_warrior_solo", "Woodland Rest", "woodland-rest", "overworld"),
    ("surface_rest_after_shaman_pair", "Ritual Clearing Rest", "ritual-rest", "overworld"),
    ("surface_rest_before_goblin_lord", "Final Approach Rest", "final-rest", "overworld"),
    ("surface_dungeon_entrance", "Floor 1 Hub", "dungeon-entrance", "hub"),
)
PROFILE_ID = UUID("d4d4d4d4-0000-4000-8000-000000000001")


def profile(node_id, number):
    game = hub_game() if node_id == "surface_dungeon_entrance" else create_new_game("branoc")
    if node_id != "surface_dungeon_entrance":
        advance_surface_to(game, node_id)
    envelope = build_profile_envelope(
        build_save_document(game),
        profile_id=PROFILE_ID,
        client_save_id=UUID(f"d4380000-0000-4000-9000-{number:012d}"),
    )
    return {
        "key": f"dungeon-drifters.profile.v1.{PROFILE_ID}",
        "value": serialize_profile_envelope(envelope).decode("utf-8"),
    }


if __name__ == "__main__":
    print(json.dumps({
        "locations": [
            {
                "route_node_id": node_id,
                "location_label": label,
                "scene_id": scene_id,
                "screen": screen,
                **profile(node_id, index + 1),
            }
            for index, (node_id, label, scene_id, screen) in enumerate(LOCATIONS)
        ]
    }))
