"""Exercise a real failed battle settlement and explicit recovery on N0 hosts."""

import json

from dd_native_bridge import _host, dispatch


def run():
    # The host has restored a valid synthetic Hub save as request 1.
    request_id = 1

    def call(op, **fields):
        nonlocal request_id
        request_id += 1
        request = {"version": 1, "id": request_id, "op": op}
        request.update(fields)
        response = json.loads(dispatch(json.dumps(request)))
        if not response.get("ok"):
            raise AssertionError("%s failed: %s" % (op, response))
        return response

    call("overworld", action="start_floor_one")
    call("overworld", action="set_out")
    response = call("enter")
    attempts, writes, document = _host.port.attempts, _host.port.writes, _host.port.document
    call("fail_next_save")
    for _ in range(80):
        if response["view"]["settlement_pending"]:
            break
        eligibility = response["view"]["eligibility"]
        if eligibility is None:
            break
        offer = next(o for o in eligibility["offers"] if o["enabled"]
                     and o["intent"]["action"] == "defend")
        response = call("intent", intent=offer["intent"])
        assert response["result"]["accepted"]
    else:
        raise AssertionError("defensive battle did not finish")

    view = response["view"]
    assert view["settlement_pending"] and view["save_attempts"] == attempts + 1, view
    pending = call("inspect")["state"]
    draws = view["rng_draws"]
    assert _host.port.writes == writes and _host.port.document is document
    for _ in range(2):
        assert call("view")["view"]["save_attempts"] == _host.port.attempts
        assert call("inspect")["state"] == pending
    call("fail_next_save")
    failed = call("recover")["view"]
    assert failed["settlement_pending"] and failed["save_attempts"] == attempts + 2
    assert failed["rng_draws"] == draws and call("inspect")["state"] == pending
    recovered = call("recover")["view"]
    assert not recovered["settlement_pending"] and recovered["save_attempts"] == attempts + 3
    assert recovered["rng_draws"] == draws and _host.port.writes == writes + 1
    assert _host.port.document is not None
    call("close")
    print("DD_NATIVE|SETTLEMENT_RECOVERY|PASS")
