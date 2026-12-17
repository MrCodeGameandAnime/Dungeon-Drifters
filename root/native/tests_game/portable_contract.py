"""Runs inside the embedded interpreter against a disposable profile path."""

from dd_native_game import GameHost, project
from app.game.battle_session_operations import get_session_battle_eligibility
from app.persistence.save_port_contract import SaveLoadStatus
from app.persistence.envelope import build_profile_envelope, parse_profile_envelope, serialize_profile_envelope
from app.persistence.save_document import build_save_document
from hashlib import sha256


def request(host, op, **fields):
    fields["version"] = 1
    fields["op"] = op
    return host.execute(fields)


def main():
    assert sha256(b"abc").hexdigest() == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    host = GameHost()
    for drifter in request(host, "view")["roster"]:
        request(host, "start", drifter_id=drifter["id"])
        combat = request(host, "enter")["combat"]
        assert combat["offers"]
        assert combat == project(get_session_battle_eligibility(host.session))
        offer = next(item for item in combat["offers"] if item["enabled"])
        command = dict(offer["intent"])
        command["kind"] = "battle_intent"
        result = request(host, "command", command=command)
        assert result["accepted"]
        request(host, "close")

    request(host, "start", drifter_id="branoc")
    envelope = build_profile_envelope(build_save_document(host.session.game_state))
    assert parse_profile_envelope(serialize_profile_envelope(envelope)) == envelope
    for action in ("options", "save"):
        request(host, "command", command={"kind": "overworld_action", "action": action})
    inspected = host.port.inspect()
    assert inspected.status is SaveLoadStatus.VALID, str(inspected.status)
    coordinator = host.port._coordinator()
    first = coordinator._store.load(coordinator.profile_id).envelope
    assert host.port.save(host.session.game_state).status is SaveLoadStatus.SAVED
    second = coordinator._store.load(coordinator.profile_id).envelope
    assert first.profile_id == second.profile_id and second.local_sequence == first.local_sequence + 1
    assert first.client_save_id != second.client_save_id
    request(host, "close")
    request(host, "continue")
    assert host.session.game_state is not None
    assert request(host, "view")["view"]["lead_drifter_id"] == "branoc"


main()
