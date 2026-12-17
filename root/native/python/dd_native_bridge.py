"""N0 diagnostic bridge. The session and all game decisions remain in DD."""

import json
import sys

if sys.implementation.name == "micropython":
    import dd_native_bootstrap

from app.combat.battle import Battle
from app.commands.battle_intent import BattleIntent
from app.commands.overworld import ChooseOverworldAction
from app.content.catalog import create_enemy_state, get_drifter_spec
from app.game.battle_session_operations import (
    get_session_battle_eligibility,
    submit_session_battle_intent,
)
from app.game.game_state import GameState
from app.game.overworld_session import OverworldSession
from app.persistence.save_port_contract import SaveLoadStatus
from app.player.player_state import PlayerState


class ScenarioRng:
    """Portable deterministic test input, not a replacement combat resolver."""

    def __init__(self, seed):
        self.state = seed & 0x7fffffff
        self.draws = 0

    def randint(self, low, high):
        self.state = (1103515245 * self.state + 12345) & 0x7fffffff
        self.draws += 1
        return low + self.state % (high - low + 1)

    def choice(self, values):
        return values[self.randint(0, len(values) - 1)]


class _PortResult:
    def __init__(self, status, game_state=None):
        self.status = status
        self.game_state = game_state
        self.error = None


class MemorySavePort:
    """Synthetic N0 storage using the real save codec, never user profiles."""

    def __init__(self):
        self.document = None
        self.fail_next = False
        self.attempts = 0
        self.writes = 0

    def inspect(self):
        status = SaveLoadStatus.VALID if self.document else SaveLoadStatus.MISSING
        return _PortResult(status)

    def save(self, game_state):
        self.attempts += 1
        if self.fail_next:
            self.fail_next = False
            return _PortResult(SaveLoadStatus.INVALID)
        from app.persistence.save_document import build_save_document

        document = build_save_document(game_state)
        self.document = document
        self.writes += 1
        return _PortResult(SaveLoadStatus.SAVED)

    def load(self):
        if self.document is None:
            return _PortResult(SaveLoadStatus.MISSING)
        from app.persistence.save_document import reconstruct_game_state

        return _PortResult(SaveLoadStatus.LOADED, reconstruct_game_state(self.document))


def primitive(value):
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (tuple, list)):
        return [primitive(item) for item in value]
    if isinstance(value, dict):
        return {key: primitive(item) for key, item in value.items()}
    fields = getattr(value, "_field_names", None)
    if fields is not None:
        result = {name: primitive(getattr(value, name)) for name in fields}
        if hasattr(value, "action_content_id"):
            result["action_content_id"] = value.action_content_id
            result["action_name"] = value.action_name
        return result
    if hasattr(value, "outcome_type"):
        return {name: primitive(getattr(value, name)) for name in (
            "outcome_type", "amount", "target", "charge_count"
        )}
    raise TypeError("unsupported projection: " + type(value).__name__)


class NativeSession:
    def __init__(self):
        self.session = None
        self.port = MemorySavePort()
        self.rng = None

    def _attach(self, game, seed):
        self.rng = ScenarioRng(seed)

        def battle_factory(player, enemies, **kwargs):
            return Battle(player, enemies, rng=self.rng, **kwargs)

        self.session = OverworldSession(
            game, battle_factory=battle_factory, enemy_factory=create_enemy_state,
            save_port=self.port, run_event_rng=self.rng, capture_opening_results=True,
        )

    def start(self, drifter_id, seed):
        if self.session is not None:
            raise ValueError("session already open")
        self.port = MemorySavePort()
        player = PlayerState(get_drifter_spec(drifter_id).create_character())
        self._attach(GameState(player), seed)

    def view(self):
        if self.session is None:
            raise ValueError("no session")
        eligibility = get_session_battle_eligibility(self.session)
        view = self.session.current_view()
        return {
            "screen": "battle" if eligibility else view.screen.value,
            "eligibility": primitive(eligibility),
            "rng_draws": self.rng.draws,
            "save_attempts": self.port.attempts,
            "save_available": self._can_save(view),
            "route_id": getattr(view, "route_id", None),
            "route_node_id": getattr(view, "route_node_id", None),
            "settlement_pending": getattr(view, "settlement_pending", False),
        }

    @staticmethod
    def _can_save(view):
        return any(option.action.value == "save" and option.enabled
                   for option in getattr(view, "options", ()))

    def submit_intent(self, fields):
        intent = BattleIntent(**fields)
        result = submit_session_battle_intent(self.session, intent)
        return {
            "accepted": result.accepted,
            "reason": result.rejection_reason,
            "batch": primitive(result.result_batch),
        }

    def save(self):
        if self.session is None or self.session.active_battle is not None:
            raise ValueError("save requires an overworld checkpoint")
        view = self.session.current_view()
        if not self._can_save(view):
            raise ValueError("save is not available at this checkpoint")
        writes = self.port.writes
        self.session.submit(ChooseOverworldAction("save"))
        if self.port.writes == writes:
            return None
        return self.port.document

    def restore(self, document, seed):
        if self.session is not None:
            raise ValueError("session already open")
        from app.persistence.save_document import reconstruct_game_state

        game = reconstruct_game_state(document)
        self.port = MemorySavePort()
        self.port.document = document
        self._attach(game, seed)

    def close(self):
        self.session = None
        self.rng = None
        self.port = MemorySavePort()

    def execute(self, request):
        if request.get("version") != 1:
            raise ValueError("unsupported protocol version")
        op = request.get("op")
        if op == "start":
            self.start(request["drifter_id"], request["seed"])
        elif op == "restore":
            self.restore(request["document"], request["seed"])
        elif op == "close":
            self.close()
            return {"ok": True}
        elif self.session is None:
            raise ValueError("no session")
        elif op == "enter":
            self.session.enter_encounter()
        elif op == "overworld":
            self.session.submit(ChooseOverworldAction(request["action"]))
        elif op == "intent":
            result = self.submit_intent(request["intent"])
            return {"ok": True, "result": result, "view": self.view()}
        elif op == "recover":
            self.session.recover_battle_settlement()
        elif op == "inspect":
            # Synthetic diagnostic output; no client or save owns this state.
            return {"ok": True, "state": self.session.game_state.snapshot(),
                    "view": self.view()}
        elif op == "fail_next_save":
            # Fault injection is confined to the N0 diagnostic storage port.
            self.port.fail_next = True
        elif op == "save":
            document = self.save()
            return {"ok": document is not None, "document": document}
        elif op != "view":
            raise ValueError("unknown operation")
        return {"ok": True, "view": self.view()}


_host = NativeSession()
_last_id = 0
_last_request = None
_last_response = None


def dispatch(text):
    """One ordered request stream. Re-reading the last request is idempotent."""
    global _last_id, _last_request, _last_response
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
        return json.dumps({"transport_error": str(error)})
    try:
        response = _host.execute(request)
    except (KeyError, TypeError, ValueError) as error:
        response = {"ok": False, "reason": str(error)}
    encoded = json.dumps(response)
    _last_id, _last_request, _last_response = request_id, request, encoded
    return encoded
