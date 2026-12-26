"""Native client contract tests against the real DD session and save codec."""

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "native/python")]

from app.browser.projection import project as browser_project
from app.commands.battle import ChooseAction
from app.game.battle_session_operations import get_session_battle_eligibility
from app.persistence.save_document import build_save_document
from app.persistence.envelope import parse_profile_envelope
from app.persistence.save_port_contract import SaveLoadStatus
from app.presentation.overworld_models import OverworldScreen
from dd_native_game import GameHost, project
import dd_native_game
import dd_native_json
from dd_native_storage import NativeSavePort


class Storage:
    def __init__(self):
        self.data = None
        self.fail = False
        self.writes = 0

    def read(self):
        return self.data

    def write(self, value):
        if self.fail:
            raise OSError("write failed")
        self.data = value
        self.writes += 1


class GameHostTests(unittest.TestCase):
    def setUp(self):
        self.storage = Storage()
        self.port = NativeSavePort(self.storage)
        self.host = GameHost(self.port)

    def op(self, op, **fields):
        return self.host.execute(dict(version=1, op=op, **fields))

    def action(self, action):
        return self.op("command", command={"kind": "overworld_action", "action": action})

    def test_startup_requires_explicit_replacement_confirmation(self):
        self.assertEqual(self.op("view")["profile_status"], "missing")
        self.assertTrue(self.op("startup_start", drifter_id="branoc", confirmed=False)["accepted"])
        self.action("options")
        self.action("save")
        saved = self.storage.data
        self.op("close")
        self.assertEqual(self.op("view")["profile_status"], "valid")
        self.assertFalse(self.op("startup_start", drifter_id="azhvielle", confirmed=False)["accepted"])
        self.assertIsNone(self.host.session)
        self.assertEqual(self.storage.data, saved)
        self.assertTrue(self.op("startup_start", drifter_id="azhvielle", confirmed=True)["accepted"])
        self.assertEqual(self.storage.data, saved)  # Replacement occurs only on a successful save.
        self.assertIsNotNone(self.host.session)

    def test_startup_rejects_invalid_or_changed_profile(self):
        self.storage.data = "invalid profile"
        self.assertEqual(self.op("view")["profile_status"], "invalid")
        self.assertTrue(self.op("view")["profile_error"])
        self.assertFalse(self.op("startup_start", drifter_id="branoc", confirmed=True)["accepted"])
        self.assertIsNone(self.host.session)
        self.assertEqual(self.storage.data, "invalid profile")
        self.storage.data = None
        self.assertFalse(self.op("startup_start", drifter_id="branoc", confirmed=True)["accepted"])
        self.assertIsNone(self.host.session)
        self.assertEqual(self.storage.writes, 0)

    def test_all_starters_and_battle_projection_match_classic(self):
        roster = self.op("view")["roster"]
        self.assertEqual(len(roster), 4)
        for drifter in roster:
            with self.subTest(drifter=drifter["id"]):
                self.op("start", drifter_id=drifter["id"])
                self.assertEqual(project(self.host.session.current_view()),
                                 browser_project(self.host.session.current_view()))
                battle = self.op("enter")
                self.assertTrue(battle["combat"]["offers"])
                self.assertEqual(project(get_session_battle_eligibility(self.host.session)),
                                 browser_project(get_session_battle_eligibility(self.host.session)))
                self.assertEqual(self.op("view"), self.op("view"))
                self.op("close")

    def test_save_load_uses_validated_document(self):
        self.op("start", drifter_id="branoc")
        self.action("options")
        self.action("save")
        self.assertEqual(self.storage.writes, 1)
        self.assertIs(self.port.inspect().status, SaveLoadStatus.VALID)
        envelope = parse_profile_envelope(self.storage.data.encode("utf-8"))
        expected = envelope.payload
        self.op("close")
        self.assertTrue(self.op("view")["can_continue"])
        self.op("continue")
        self.assertEqual(build_save_document(self.host.session.game_state), expected)
        self.action("options")
        self.action("save")
        updated = parse_profile_envelope(self.storage.data.encode("utf-8"))
        self.assertEqual(updated.profile_id, envelope.profile_id)
        self.assertEqual(updated.local_sequence, envelope.local_sequence + 1)
        self.assertNotEqual(updated.client_save_id, envelope.client_save_id)

    def test_failed_save_preserves_previous_document_and_live_state(self):
        self.op("start", drifter_id="azhvielle")
        self.action("options")
        self.action("save")
        previous = self.storage.data
        state = build_save_document(self.host.session.game_state)
        self.storage.fail = True
        self.action("save")
        self.assertEqual(self.storage.data, previous)
        self.assertEqual(build_save_document(self.host.session.game_state), state)
        self.storage.fail = False
        self.action("save")
        self.assertEqual(self.storage.writes, 2)

    def test_acknowledged_actions_reject_stale_state_and_unoffered_actions(self):
        initial = self.op("start", drifter_id="branoc")["view"]

        def submit(action, token):
            return self.op("command", command={"kind": "overworld_action", "action": action},
                           acknowledge=True, expected_state=token)

        token = initial["ui_state_token"]
        rejected = submit("rest", token)
        self.assertFalse(rejected["accepted"])
        self.assertEqual(rejected["reason"], "not_offered")
        self.assertEqual(rejected["view"]["ui_state_token"], token)
        self.action("options")
        self.action("save")
        self.action("back")
        before = self.op("view")["view"]
        self.host.session._load_saved_session()
        after = self.op("view")["view"]
        self.assertEqual(before["screen"], after["screen"])
        self.assertEqual(before["route_node_id"], after["route_node_id"])
        self.assertNotEqual(before["ui_state_token"], after["ui_state_token"])
        stale = submit("options", before["ui_state_token"])
        self.assertFalse(stale["accepted"])
        self.assertEqual(stale["reason"], "stale_state")
        self.assertEqual(stale["view"]["screen"], after["screen"])
        self.assertTrue(submit("options", after["ui_state_token"])["accepted"])

    def test_acknowledged_encounter_keeps_opening_batch(self):
        view = self.op("start", drifter_id="branoc")["view"]
        rejected = self.op("enter", acknowledge=True, expected_state="stale")
        self.assertFalse(rejected["accepted"])
        entered = self.op("enter", acknowledge=True, expected_state=view["ui_state_token"])
        self.assertTrue(entered["accepted"])
        self.assertTrue(entered["combat"]["offers"])
        self.assertTrue(entered["batch"]["batch_id"])

    def test_acknowledged_typed_overworld_commands_are_revision_bound(self):
        initial = self.op("start", drifter_id="branoc")["view"]
        self.action("character")
        view = self.op("view")["view"]
        command = {"kind": "character_target", "drifter_id": "branoc"}
        stale = self.op("command", command=command, acknowledge=True,
                        expected_state=initial["ui_state_token"])
        self.assertFalse(stale["accepted"])
        self.assertEqual(stale["reason"], "stale_state")
        accepted = self.op("command", command=command, acknowledge=True,
                           expected_state=view["ui_state_token"])
        self.assertTrue(accepted["accepted"])
        duplicate = self.op("command", command=command, acknowledge=True,
                            expected_state=view["ui_state_token"])
        self.assertFalse(duplicate["accepted"])
        self.assertEqual(duplicate["reason"], "stale_state")
        self.action("back")
        self.op("enter")
        token = self.host.session.presentation_state_token
        blocked = self.op("command", command=command, acknowledge=True, expected_state=token)
        self.assertFalse(blocked["accepted"])
        self.assertEqual(blocked["reason"], "battle_active")

    def test_navigation_normalization_rejects_the_old_acknowledgment(self):
        view = self.op("start", drifter_id="branoc")["view"]
        self.host.session._screen = OverworldScreen.COMPANION_SELECTION
        command = {"kind": "overworld_action", "action": "options"}
        rejected = self.op("command", command=command, acknowledge=True,
                           expected_state=view["ui_state_token"])
        self.assertFalse(rejected["accepted"])
        self.assertEqual(rejected["reason"], "stale_state")
        self.assertEqual(rejected["view"]["screen"], "hub")
        self.assertNotEqual(rejected["view"]["ui_state_token"], view["ui_state_token"])
        retried = self.op("command", command=command, acknowledge=True,
                          expected_state=rejected["view"]["ui_state_token"])
        self.assertTrue(retried["accepted"])

    def test_legacy_entry_and_settlement_invalidate_acknowledged_commands(self):
        initial = self.op("start", drifter_id="branoc")["view"]["ui_state_token"]
        self.op("enter")
        session = self.host.session
        in_battle = session.presentation_state_token
        self.assertNotEqual(initial, in_battle)
        battle = session.active_battle
        for enemy in battle.enemies:
            enemy.health.take_damage(enemy.health.current)
        battle.submit(ChooseAction("defend"))
        self.assertTrue(battle.is_complete)
        session.settle_completed_battle()
        current = self.op("view")["view"]["ui_state_token"]
        self.assertNotEqual(in_battle, current)
        self.assertNotEqual(initial, current)
        stale = self.op("enter", acknowledge=True, expected_state=initial)
        self.assertFalse(stale["accepted"])
        self.assertEqual(stale["reason"], "stale_state")
        self.assertIsNone(session.active_battle)

    def test_acknowledged_actions_cannot_cross_session_generations(self):
        first = self.op("start", drifter_id="branoc")["view"]["ui_state_token"]
        tokens = {first}
        for _ in range(5):
            self.op("close")
            view = self.op("start", drifter_id="branoc")["view"]
            self.assertNotIn(view["ui_state_token"], tokens)
            tokens.add(view["ui_state_token"])
        command = {"kind": "overworld_action", "action": "map"}
        rejected = self.op("command", command=command, acknowledge=True, expected_state=first)
        self.assertFalse(rejected["accepted"])
        self.assertEqual(rejected["reason"], "stale_state")
        retried = self.op("command", command=command, acknowledge=True,
                          expected_state=rejected["view"]["ui_state_token"])
        self.assertTrue(retried["accepted"])
        self.assertEqual(retried["view"]["screen"], "map")

    def test_invalid_save_is_not_offered_for_continue(self):
        self.storage.data = '{"schema_version": 999}'
        self.assertIs(self.port.inspect().status, SaveLoadStatus.INVALID)
        self.assertFalse(self.op("view")["can_continue"])
        self.assertEqual(self.op("view")["profile_status"], SaveLoadStatus.INVALID.value)
        with self.assertRaises(ValueError):
            self.op("continue")
        self.op("start", drifter_id="branoc")
        self.action("options")
        self.action("save")
        self.assertEqual(self.storage.data, '{"schema_version": 999}')

    def test_transport_replays_only_the_identical_request(self):
        with patch.multiple(dd_native_game, _host=None, _last_id=0,
                            _last_request=None, _last_response=None), \
             patch.object(dd_native_game, "GameHost", return_value=self.host):
            request = json.dumps({"version": 1, "id": 1, "op": "start", "drifter_id": "branoc"})
            first = dd_native_game.dispatch(request)
            self.assertTrue(json.loads(first)["ok"])
            self.assertEqual(dd_native_game.dispatch(request), first)
            conflicting = json.dumps({"version": 1, "id": 1, "op": "close"})
            self.assertFalse(json.loads(dd_native_game.dispatch(conflicting))["ok"])
            self.assertIsNotNone(self.host.session)

    def test_quit_requires_confirmation_and_returns_to_title(self):
        self.op("start", drifter_id="branoc")
        self.action("options")
        self.action("quit")
        self.assertIsNotNone(self.host.session)
        self.action("confirm")
        self.assertIsNone(self.host.session)
        self.assertIn("roster", self.op("view"))

    def test_profile_switch_requires_closed_journey(self):
        self.op("start", drifter_id="branoc")
        with self.assertRaises(ValueError):
            self.op("profile_changed")
        self.assertIsNotNone(self.host.session)
        self.op("close")
        other = NativeSavePort(Storage())
        with patch.object(dd_native_game, "NativeSavePort", return_value=other):
            self.assertFalse(self.op("profile_changed")["can_continue"])
        self.assertIs(self.host.port, other)

    def test_portable_canonical_json_and_duplicate_rejection(self):
        value = {"z": [True, None, 12, "\u00e9\n\\\""], "a": {"x": -3}}
        options = dict(ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))
        self.assertEqual(dd_native_json.dumps(value, **options), json.dumps(value, **options))
        def unique(pairs):
            result = {}
            for key, item in pairs:
                if key in result:
                    raise ValueError("duplicate")
                result[key] = item
            return result
        self.assertEqual(dd_native_json.loads(json.dumps(value), object_pairs_hook=unique), value)
        with self.assertRaises(ValueError):
            dd_native_json.loads('{"outer":{"a":1,"a":2}}', object_pairs_hook=unique)


if __name__ == "__main__":
    unittest.main()
