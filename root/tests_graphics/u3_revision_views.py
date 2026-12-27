"""Generate authoritative Python views for the focused portable UI regression."""

from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests"), str(ROOT / "native/python")]

from app.content.catalog import get_drifter_spec
from app.game.expeditions import ExpeditionLaunchStatus, ExpeditionService
from app.game.overworld_session import OverworldSession
from app.items.equipment import EquipmentInstance
from app.persistence.save_port_contract import SaveLoadStatus
from app.persistence.envelope import build_profile_envelope, serialize_profile_envelope
from app.persistence.save_document import build_save_document
from app.player.player_state import PlayerState
from app.ui.overworld_ui import (
    ChooseEquipmentAction, ChooseEquipmentInstance, ChooseOverworldAction, EquipmentOperation,
)
from app.presentation.overworld_models import OverworldAction, OverworldScreen
from dd_native_game import GameHost
from game_test_support import completed_hub_game, three_member_hub_game

START = datetime(2026, 11, 20, 12, tzinfo=timezone.utc)


class MemoryPort:
    def inspect(self):
        return SimpleNamespace(status=SaveLoadStatus.MISSING)

    def load(self):
        return SimpleNamespace(status=SaveLoadStatus.MISSING)

    def save(self, _game):
        return SimpleNamespace(status=SaveLoadStatus.SAVED)


def session_for(game, now=START):
    return OverworldSession(game, battle_factory=lambda *a, **k: None,
        enemy_factory=lambda *a, **k: None, save_port=MemoryPort(), now_factory=lambda: now)


def active_game(start):
    game = three_member_hub_game()
    assert game.party_state.recruit_companion(game.player_state,
        PlayerState(get_drifter_spec("zhaivra").create_character()), cost=0)
    game.party_state._floor_one_cleared = True
    game.party_state._floor_two_cleared = True
    game.party_state._floor_three_cleared = True
    launched = ExpeditionService(MemoryPort(), now_factory=lambda: start).launch(
        game, outing_floor_id="floor_two", destination_floor_id="floor_two",
        category="training", confirmed=True,
    )
    assert launched.status is ExpeditionLaunchStatus.LAUNCHED
    return launched.game_state


def views():
    game = completed_hub_game(gold=200)
    armor = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000863", definition_id="field_helm",
        source_id="floor_two_reward_armor_sale", secured=True,
        stat_bonuses={"constitution": 1}, modifier_slots={"I": "bastion_grade_i"},
    )
    game.party_state.add_equipment_instance(armor)
    session = session_for(game)
    session.submit(ChooseOverworldAction(OverworldAction.VENDORS))
    merchant = session.submit(ChooseOverworldAction(OverworldAction.MERCHANT))
    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    session.submit(ChooseOverworldAction(OverworldAction.BLACKSMITH))
    session.submit(ChooseEquipmentInstance(armor.instance_id))
    confirmation = session.submit(ChooseEquipmentAction(
        target_drifter_id="branoc", equipment_instance_id=armor.instance_id,
        operation=EquipmentOperation.SELL,
    ))

    game = active_game(START)
    session = session_for(game, START + timedelta(minutes=1))
    outing = session.current_view()
    host = GameHost(MemoryPort())
    host.session = session
    clock = host.execute({"version": 1, "op": "expedition_clock"})["clock"]
    host.session = session_for(game, START + timedelta(minutes=1, seconds=1))
    later_clock = host.execute({"version": 1, "op": "expedition_clock"})["clock"]
    # Inspect the expedition panel with a real active assignment, without changing gameplay state.
    session._screen = OverworldScreen.EXPEDITIONS
    expedition = session.current_view()
    return {"merchant": asdict(merchant), "confirmation": asdict(confirmation),
            "outing": asdict(outing), "expedition": asdict(expedition), "clock": clock,
            "later_clock": later_clock}


def live_profile():
    game = active_game(datetime.now(timezone.utc))
    envelope = build_profile_envelope(build_save_document(game),
        profile_id=UUID("d4d4d4d4-0000-4000-8000-000000000001"),
        client_save_id=UUID("e5000000-0000-4000-8000-000000000006"))
    return serialize_profile_envelope(envelope).decode("utf-8")


if __name__ == "__main__":
    print(json.dumps(live_profile() if "--live-profile" in sys.argv else views()))
