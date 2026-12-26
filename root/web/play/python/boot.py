"""Pyodide entry points for the playable browser shell."""

import json

import dd_bridge


def _json(value):
    return json.dumps(value, separators=(",", ":"))


def start_game_json(drifter_id="branoc"):
    return _json(dd_bridge.start_game(drifter_id))


def current_view_json():
    return _json(dd_bridge.current_view())


def combat_eligibility_json():
    return _json(dd_bridge.combat_eligibility())


def combat_result_batch_json():
    return _json(dd_bridge.combat_result_batch())


def current_expedition_clock_text_json():
    return _json(dd_bridge.current_expedition_clock_text())


def submit_json(command_json):
    return _json(dd_bridge.submit(json.loads(command_json)))


def submit_acknowledged_json(command_json):
    request = json.loads(command_json)
    return _json(dd_bridge.submit_acknowledged(request["command"], request["expected_state"]))


def submit_battle_intent_json(command_json):
    return _json(dd_bridge.submit_battle_intent(json.loads(command_json)))


def recover_battle_settlement_json():
    return _json(dd_bridge.recover_battle_settlement())


def restart_game_json():
    return _json(dd_bridge.restart_game())


def startup_status_json():
    return _json(dd_bridge.startup_status())


def request_new_game_json():
    return _json(dd_bridge.request_new_game())


def confirm_new_game_json(confirmed_json):
    return _json(dd_bridge.confirm_new_game(json.loads(confirmed_json)))


def continue_game_json():
    return _json(dd_bridge.continue_game())


def load_scenario_json(code):
    return _json(dd_bridge.load_scenario(code))


def drifter_roster_json():
    return _json(dd_bridge.drifter_roster())


def boot():
    return drifter_roster_json()
