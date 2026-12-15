"""Developed Rest profile for the overworld prototype browser check."""

import json
from pathlib import Path
import sys
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "web_tests"))

from m8_discovery_browser_fixtures import _game_at
from app.game.new_game import create_new_game
from app.items.equipment import EquipmentInstance
from app.persistence.envelope import build_profile_envelope, serialize_profile_envelope
from app.persistence.save_document import build_save_document


game = (
    create_new_game("branoc")
    if "--woodland" in sys.argv
    else _game_at("floor_four_rest_midpoint")
)
player = game.player_state
player.gain_experience(player.level_state.next_threshold)
for number, bonus in ((1, 1), (2, 2)):
    game.party_state.add_equipment_instance(EquipmentInstance.create(
        instance_id=f"e5100000-0000-4000-8000-{number:012d}",
        definition_id="field_helm",
        source_id=f"overworld_preview_helm_{number}",
        stat_bonuses={"constitution": bonus},
        rarity="common",
        secured=True,
    ))
player.set_equipped_equipment_ids({
    **player.equipped_equipment_ids, "helm": "e5100000-0000-4000-8000-000000000001",
})
game.refresh_equipment_projection()
player.health.current -= 5
game.party_state.restore_carried_supplies_checkpoint({"healing_potion": 2})
profile_id = UUID("d4d4d4d4-0000-4000-8000-000000000001")
envelope = build_profile_envelope(
    build_save_document(game),
    profile_id=profile_id,
    client_save_id=UUID("e5100000-0000-4000-8000-000000000010"),
)
print(json.dumps({
    "key": f"dungeon-drifters.profile.v1.{profile_id}",
    "value": serialize_profile_envelope(envelope).decode("utf-8"),
}))
