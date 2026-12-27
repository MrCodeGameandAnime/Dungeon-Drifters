"""Native presentation transport. DD owns every operation and its result."""

import json
import sys
from enum import StrEnum

if sys.implementation.name == "micropython":
    import dd_native_bootstrap

from app.browser.commands import command_to_input
from app.combat.battle import Battle
from app.commands.overworld import ChooseOverworldAction
from app.content.catalog import DRIFTER_SPECS, create_enemy_state
from app.game.battle_session_operations import (
    get_session_battle_eligibility,
    get_session_battle_result_batch,
    submit_session_battle_intent,
)
from app.game.new_game import create_new_game
from app.game.overworld_session import OverworldSession, OverworldSessionResult
from app.persistence.save_port_contract import SaveLoadStatus
from dd_native_storage import NativeSavePort


def project(value):
    """Project the same authoritative records on CPython and MicroPython."""
    if isinstance(value, StrEnum):
        return value.value
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (tuple, list)):
        return [project(item) for item in value]
    if isinstance(value, dict):
        return {project(key): project(item) for key, item in value.items()}
    module = getattr(value.__class__, "__module__", "")
    if module == "app.combat.battle_results" and hasattr(value, "_field_names"):
        return {name: project(getattr(value, name)) for name in value._field_names}
    if (
        module.startswith("app.presentation.")
        or module in {"app.combat.result", "app.combat.battle_operations",
                      "app.commands.battle", "app.commands.battle_intent"}
    ) and hasattr(value, "__dict__"):
        return {name: project(item) for name, item in value.__dict__.items()}
    raise TypeError("unsupported native projection value")


def roster():
    return [{
        "id": profile.drifter_id,
        "name": profile.short_name,
        "archetype": profile.archetype_name,
        "role": profile.combat_role,
        "summary": profile.selection_summary,
    } for profile in DRIFTER_SPECS]


class GameHost:
    def __init__(self, port=None):
        self.session = None
        self.port = port if port is not None else NativeSavePort()

    def attach(self, game):
        self.session = OverworldSession(
            game, battle_factory=Battle, enemy_factory=create_enemy_state,
            save_port=self.port, capture_opening_results=True,
        )

    def projection(self):
        if self.session is None:
            inspection = self.port.inspect()
            return {
                "roster": roster(),
                "can_continue": inspection.status is SaveLoadStatus.VALID,
                "profile_status": inspection.status.value,
                "profile_error": inspection.error or "",
            }
        view = project(self.session.current_view())
        if isinstance(view, dict) and "screen" in view:
            view["ui_state_token"] = self.session.presentation_state_token
        return {
            "view": view,
            "combat": project(get_session_battle_eligibility(self.session)),
        }

    def execute(self, request):
        if request.get("version") != 1:
            raise ValueError("unsupported protocol version")
        op = request.get("op")
        batch = None
        accepted = True
        reason = None
        if op == "startup_start":
            if self.session is not None:
                raise ValueError("session already open")
            inspection = self.port.inspect()
            confirmed = request.get("confirmed") is True
            if inspection.status is SaveLoadStatus.INVALID:
                accepted, reason = False, inspection.error or "The local profile is invalid."
            elif inspection.status is SaveLoadStatus.VALID and not confirmed:
                accepted, reason = False, "Confirm replacement of the existing save."
            elif inspection.status is SaveLoadStatus.MISSING and confirmed:
                accepted, reason = False, "The profile changed. Check it before starting."
            else:
                self.attach(create_new_game(request["drifter_id"]))
        elif op == "start":
            if self.session is not None:
                raise ValueError("session already open")
            self.attach(create_new_game(request["drifter_id"]))
        elif op == "continue":
            if self.session is not None:
                raise ValueError("session already open")
            loaded = self.port.load()
            if loaded.status is not SaveLoadStatus.LOADED:
                raise ValueError(loaded.error or "No saved game is available.")
            self.attach(loaded.game_state)
        elif op == "close":
            self.session = None
        elif op == "profile_changed":
            if self.session is not None:
                raise ValueError("close the current journey before switching profiles")
            self.port = NativeSavePort()
        elif op == "view":
            pass
        elif self.session is None:
            raise ValueError("no session")
        elif op == "expedition_clock":
            return {"ok": True, "clock": self.session.current_expedition_clock_text()}
        elif op == "enter" or op == "retry":
            if request.get("acknowledge") is True:
                action = "enter_encounter" if op == "enter" else "retry"
                accepted, reason, _ = self.session.submit_overworld_action(
                    ChooseOverworldAction(action), request.get("expected_state")
                )
            elif op == "enter":
                self.session.enter_encounter()
            else:
                self.session.retry_encounter()
            if accepted:
                batch = get_session_battle_result_batch(self.session)
        elif op == "recover":
            self.session.recover_battle_settlement()
        elif op == "command":
            command = command_to_input(request["command"])
            if request.get("acknowledge") is True:
                accepted, reason, result = self.session.submit_overworld_command(
                    command, request.get("expected_state")
                )
                if accepted and result in (OverworldSessionResult.QUIT, OverworldSessionResult.SELECT_DRIFTER):
                    self.session = None
            elif request["command"]["kind"] == "battle_intent":
                result = submit_session_battle_intent(self.session, command)
                accepted, reason, batch = result.accepted, result.rejection_reason, result.result_batch
            else:
                result = self.session.submit(command)
                if result in (OverworldSessionResult.QUIT, OverworldSessionResult.SELECT_DRIFTER):
                    self.session = None
        else:
            raise ValueError("unknown operation")
        response = {"ok": True, "accepted": accepted, "reason": reason}
        response.update(self.projection())
        if batch is not None:
            response["batch"] = project(batch)
        return response


_host = None
_last_id = 0
_last_request = None
_last_response = None


def dispatch(text):
    global _host, _last_id, _last_request, _last_response
    try:
        request = json.loads(text)
        if not isinstance(request, dict):
            raise ValueError("request must be an object")
        request_id = request.get("id")
        if isinstance(request_id, bool) or not isinstance(request_id, int):
            raise ValueError("request id must be an integer")
        if request_id == _last_id and request == _last_request:
            return _last_response
        if request_id != _last_id + 1:
            raise ValueError("stale or conflicting request id")
    except (TypeError, ValueError) as error:
        return json.dumps({"ok": False, "reason": str(error)})
    try:
        if _host is None:
            _host = GameHost()
        response = _host.execute(request)
    except (KeyError, TypeError, ValueError) as error:
        response = {"ok": False, "reason": str(error)}
    encoded = json.dumps(response)
    _last_id, _last_request, _last_response = request_id, request, encoded
    return encoded
