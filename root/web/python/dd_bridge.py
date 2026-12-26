"""Thin Pyodide entry point preserving established browser function names."""

import json

from app.browser.commands import command_to_input as _command_to_input, _required
from app.browser.profile_store import (
    BROWSER_PROFILE_ID as _BROWSER_PROFILE_ID,
    BROWSER_PROFILE_KEY as _BROWSER_PROFILE_KEY,
    BrowserLocalProfileStore,
    ProfileStoreError,
    ProfileStoreResult,
    ProfileStoreStatus,
    get_browser_storage as _get_browser_storage,
)
from app.browser.projection import project as _project, drifter_roster
from app.combat.battle import Battle
from app.commands.battle_intent import BattleIntent
from app.content.catalog import create_enemy_state
from app.game.browser_test_scenarios import build_browser_test_scenario
from app.game.new_game import create_new_game
from app.game.overworld_session import OverworldSession
from app.persistence.coordinator import SaveCoordinator
from app.persistence.envelope import parse_profile_envelope
from app.persistence.save_port_contract import SaveLoadStatus

def _activate_session(runtime, game, drifter_id, adventure_text=None):
    runtime._game = game
    runtime._session = OverworldSession(
        game,
        ui=None,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
        battle_ui_factory=None,
        save_port=runtime._save_port,
        capture_opening_results=True,
    )
    runtime._session._adventure_text = adventure_text
    runtime._drifter_id = drifter_id


class BrowserRuntime:
    def __init__(self, storage=None):
        self._game = None
        self._session = None
        self._drifter_id = None
        self._storage = _get_browser_storage() if storage is None else storage
        self._profile_store = (
            None
            if self._storage is None
            else BrowserLocalProfileStore(self._storage)
        )
        self._save_port = (
            None
            if self._profile_store is None
            else SaveCoordinator(self._profile_store, _BROWSER_PROFILE_ID)
        )
        self._new_game_confirmed = False
        self._new_game_session_authorized = False

    def startup_status(self):
        if self._save_port is None:
            return {"status": "missing"}
        result = self._save_port.inspect()
        if result.status is SaveLoadStatus.VALID:
            return {"status": "valid"}
        if result.status is SaveLoadStatus.INVALID:
            return {
                "status": "invalid",
                "error": result.error or "The browser save could not be read.",
            }
        return {"status": "missing"}

    def request_new_game(self):
        status = self.startup_status()
        if status["status"] == "valid":
            return {"status": "confirmation"}
        if status["status"] == "invalid":
            return {"status": "blocked", "error": status["error"]}
        return {"status": "selection"}

    def _revoke_startup_authorization(self):
        self._new_game_confirmed = False
        self._new_game_session_authorized = False
        if self._profile_store is not None:
            self._profile_store.revoke_write_authorization()

    def confirm_new_game(self, confirmed):
        if not isinstance(confirmed, bool):
            raise TypeError("confirmed must be a bool")
        self._revoke_startup_authorization()
        if not confirmed:
            return self.startup_status()
        status = self.startup_status()
        if status["status"] == "invalid":
            return {"status": "blocked", "error": status["error"]}
        if status["status"] == "missing":
            return status
        if status["status"] == "valid":
            if not self._profile_store.authorize_existing_profile():
                status = self.startup_status()
                if status["status"] == "missing":
                    return status
                return {
                    "status": "blocked",
                    "error": "The browser save changed and could not be confirmed.",
                }
        self._new_game_confirmed = True
        return {"status": "selection"}

    def continue_game(self):
        self._revoke_startup_authorization()
        status = self.startup_status()
        if status["status"] != "valid":
            return {
                "status": status["status"],
                "error": status.get("error"),
            }
        if not self._profile_store.authorize_existing_profile():
            status = self.startup_status()
            if status["status"] == "missing":
                return status
            return {
                "status": "invalid",
                "error": "The browser save changed and could not be loaded.",
            }
        result = self._save_port.load()
        if result.status is not SaveLoadStatus.LOADED:
            self._profile_store.revoke_write_authorization()
            status = self.startup_status()
            if status["status"] == "missing":
                return status
            return {"status": "invalid", "error": result.error}
        game = result.game_state
        drifter_id = game.player_state.character.profile.drifter_id
        self._new_game_confirmed = False
        self._new_game_session_authorized = False
        _activate_session(self, game, drifter_id)
        return {"status": "loaded", "view": self.current_view()}

    def _authorize_new_game_start(self, *, allow_current_new_game=False):
        status = self.startup_status()
        if status["status"] == "invalid":
            raise ProfileStoreError(status["error"])
        if status["status"] == "valid":
            if self._new_game_confirmed:
                if not self._profile_store.authorize_existing_profile():
                    raise ProfileStoreError(
                        "the browser save changed before replacement was confirmed"
                    )
            elif not (
                allow_current_new_game and self._new_game_session_authorized
            ):
                raise ProfileStoreError(
                    "continue the saved game or confirm starting a new game"
                )
        self._new_game_confirmed = False
        self._new_game_session_authorized = True

    def start_game(self, drifter_id="branoc"):
        game = create_new_game(drifter_id)
        self._authorize_new_game_start()
        _activate_session(self, game, drifter_id)
        return self.current_view()

    def load_scenario(self, code):
        game, drifter_id, adventure_text = build_browser_test_scenario(code)
        self._authorize_new_game_start(allow_current_new_game=True)
        _activate_session(self, game, drifter_id, adventure_text)
        return self.current_view()

    def current_view(self):
        if self._session is None:
            raise RuntimeError("browser runtime has not started")
        return self._project_view(self._session.current_view())

    def _project_view(self, view):
        result = _project(view)
        if isinstance(result, dict) and "screen" in result and self._session is not None:
            result["ui_state_token"] = self._session.presentation_state_token
        return result

    def combat_eligibility(self):
        if self._session is None:
            raise RuntimeError("browser runtime has not started")
        from app.game.battle_session_operations import (
            get_session_battle_eligibility,
        )

        return _project(get_session_battle_eligibility(self._session))

    def combat_result_batch(self):
        if self._session is None:
            raise RuntimeError("browser runtime has not started")
        from app.game.battle_session_operations import (
            get_session_battle_result_batch,
        )

        return _project(get_session_battle_result_batch(self._session))

    def current_view_json(self):
        return json.dumps(self.current_view(), separators=(",", ":"))

    def current_expedition_clock_text(self):
        if self._session is None:
            raise RuntimeError("browser runtime has not started")
        return self._session.current_expedition_clock_text()

    def submit(self, command):
        if self._session is None:
            raise RuntimeError("browser runtime has not started")
        session_input = _command_to_input(command)
        if isinstance(session_input, BattleIntent):
            return self._submit_battle_intent(session_input)
        return self._project_view(self._session.submit(session_input))

    def submit_acknowledged(self, command, expected_state):
        if self._session is None:
            raise RuntimeError("browser runtime has not started")
        accepted, reason, view = self._session.submit_overworld_command(
            _command_to_input(command), expected_state
        )
        return {"accepted": accepted, "reason": reason, "view": self._project_view(view)}

    def submit_battle_intent(self, command):
        if self._session is None:
            raise RuntimeError("browser runtime has not started")
        intent = command if isinstance(command, BattleIntent) else _command_to_input(command)
        if not isinstance(intent, BattleIntent):
            raise TypeError("command must describe a complete battle intent")
        return self._submit_battle_intent(intent)

    def _submit_battle_intent(self, intent):
        from app.game.battle_session_operations import (
            submit_session_battle_intent,
        )

        result = submit_session_battle_intent(self._session, intent)
        return {
            "accepted": result.accepted,
            "rejection_reason": result.rejection_reason,
            "result_batch": _project(result.result_batch),
            "view": self.current_view(),
        }

    def submit_json(self, command_json):
        return self.submit(json.loads(command_json))

    def recover_battle_settlement(self):
        if self._session is None:
            raise RuntimeError("browser runtime has not started")
        return self._project_view(self._session.recover_battle_settlement())

    def restart_game(self):
        return self.start_game(self._drifter_id or "branoc")


_runtime = BrowserRuntime()


def start_game(drifter_id="branoc"):
    return _runtime.start_game(drifter_id)


def current_view():
    return _runtime.current_view()


def combat_eligibility():
    return _runtime.combat_eligibility()


def combat_result_batch():
    return _runtime.combat_result_batch()


def current_expedition_clock_text():
    return _runtime.current_expedition_clock_text()


def submit(command):
    return _runtime.submit(command)


def submit_acknowledged(command, expected_state):
    return _runtime.submit_acknowledged(command, expected_state)


def submit_battle_intent(command):
    return _runtime.submit_battle_intent(command)


def recover_battle_settlement():
    return _runtime.recover_battle_settlement()


def restart_game():
    return _runtime.restart_game()


def startup_status():
    return _runtime.startup_status()


def request_new_game():
    return _runtime.request_new_game()


def confirm_new_game(confirmed):
    return _runtime.confirm_new_game(confirmed)


def continue_game():
    return _runtime.continue_game()


def load_scenario(code):
    return _runtime.load_scenario(code)
