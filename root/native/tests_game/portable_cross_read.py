"""Read a CPython-generated test profile in the embedded runtime and save it."""

from dd_native_game import GameHost
from app.persistence.save_port_contract import SaveLoadStatus

host = GameHost()
port = host.port
assert port.inspect().status is SaveLoadStatus.VALID
coordinator = port._coordinator()
before = coordinator._store.load(coordinator.profile_id).envelope
host.execute({"version": 1, "op": "continue"})
assert port.save(host.session.game_state).status is SaveLoadStatus.SAVED
after = coordinator._store.load(coordinator.profile_id).envelope
assert after.profile_id == before.profile_id
assert after.local_sequence == before.local_sequence + 1
assert after.payload == before.payload
