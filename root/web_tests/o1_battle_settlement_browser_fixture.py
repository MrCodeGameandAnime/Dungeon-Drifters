"""Emit a valid low-health Floor-I-clear profile for settlement smoke tests."""

import sys
from pathlib import Path
from uuid import UUID


ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from app.persistence.envelope import build_profile_envelope, serialize_profile_envelope
from app.persistence.save_document import build_save_document
from game_test_support import completed_hub_game


PROFILE_ID = UUID("d4d4d4d4-0000-4000-8000-000000000001")
CLIENT_SAVE_ID = UUID("d4d4d4d4-0000-4000-8000-000000000002")


def main():
    game = completed_hub_game()
    party = game.party_state
    if not party.start_floor_one_run():
        raise AssertionError("the fixture could not start Floor I")
    if not party.complete_floor_one_boss(game.active_party_members):
        raise AssertionError("the fixture could not complete Floor I")
    game.overworld_state.return_to_surface_entrance()
    for member in game.active_party_members:
        member.health.take_damage(member.health.current - 1)

    envelope = build_profile_envelope(
        build_save_document(game),
        profile_id=PROFILE_ID,
        client_save_id=CLIENT_SAVE_ID,
    )
    sys.stdout.write(serialize_profile_envelope(envelope).decode("utf-8"))


if __name__ == "__main__":
    main()
