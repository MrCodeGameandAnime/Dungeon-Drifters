"""Run a real Surface encounter through the same bridge on both runtimes."""

import json

if __name__ == "__main__":
    import sys
    from pathlib import Path

    native = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(native / "python"))
    sys.path.insert(0, str(native.parent / "src"))

from dd_native_bridge import _host, dispatch


def run():
    request_id = 0

    def send(op, expected_ok=True, **fields):
        nonlocal request_id
        request_id += 1
        request = {"version": 1, "id": request_id, "op": op}
        request.update(fields)
        encoded = json.dumps(request)
        response_text = dispatch(encoded)
        response = json.loads(response_text)
        if response.get("ok") != expected_ok:
            raise AssertionError("request failed: %s" % response)
        view = response.get("view")
        checkpoint = {
            "request": request,
            "result": response.get("result"),
            "document": response.get("document"),
            "view": view,
            "state": _host.session.game_state.snapshot() if _host.session else None,
        }
        print("DD_NATIVE_TRACE|" + json.dumps(checkpoint))
        return response, encoded, response_text

    send("start", drifter_id="branoc", seed=193)
    response, _, _ = send("enter")
    first = next(offer["intent"] for offer in response["view"]["eligibility"]["offers"]
                 if offer["enabled"] and offer["intent"]["action"] == "move")
    stale = dict(first, expected_revision=first["expected_revision"] + 1)
    initial_view = response["view"]
    response, _, _ = send("intent", intent=stale)
    if response["result"]["accepted"] or response["view"] != initial_view:
        raise AssertionError("stale intent changed the battle")
    last_request = None
    last_response = None
    for _ in range(80):
        eligibility = response["view"]["eligibility"]
        if eligibility is None:
            break
        offer = next((offer for offer in eligibility["offers"]
                      if offer["enabled"]
                      and offer["intent"]["action"] == "move"
                      and ":enemy:" in (offer["intent"]["target_instance_id"] or "")), None)
        if offer is None:
            raise AssertionError("no legal enemy move")
        response, last_request, last_response = send("intent", intent=offer["intent"])
        if not response["result"]["accepted"]:
            raise AssertionError("offered intent rejected")
    else:
        raise AssertionError("encounter exceeded action limit")
    if not last_request or response["view"]["screen"] == "battle":
        raise AssertionError("encounter did not settle")
    if dispatch(last_request) != last_response:
        raise AssertionError("duplicate request changed its result")
    send("overworld", action="options")
    send("fail_next_save")
    failed, _, _ = send("save", expected_ok=False)
    if failed.get("document") is not None:
        raise AssertionError("failed save returned a document")
    saved, _, _ = send("save")
    document = saved["document"]
    state = _host.session.game_state.snapshot()
    send("close")
    send("restore", document=document, seed=193)
    if _host.session.game_state.snapshot() != state:
        raise AssertionError("restored state differs")
    response, _, _ = send("enter")
    if response["view"]["eligibility"] is None:
        raise AssertionError("restored checkpoint cannot enter the next encounter")
    print("DD_NATIVE|REFERENCE|PASS")


if __name__ == "__main__":
    run()
