"""Portable N0 session workload, shared by host and device diagnostics."""


def cycle(host, index):
    drifter = ("branoc", "azhvielle", "joruun", "zhaivra")[index % 4]
    host.call("start", drifter_id=drifter, seed=193 + index)
    response = host.call("enter")
    for _ in range(80):
        eligibility = response["view"]["eligibility"]
        if eligibility is None:
            break
        offer = next((o for o in eligibility["offers"] if o["enabled"]
                      and o["intent"]["action"] == "move"
                      and ":enemy:" in (o["intent"]["target_instance_id"] or "")), None)
        if offer is None:
            raise AssertionError("no legal attack")
        response = host.call("intent", intent=offer["intent"])
        assert response["result"]["accepted"]
    else:
        raise AssertionError("battle exceeded action limit")
    host.call("overworld", action="options")
    host.call("fail_next_save")
    failed, _ = host.send("save")
    assert not failed["ok"]
    document = host.call("save")["document"]
    state = host.call("inspect")["state"]
    host.call("close")
    host.call("restore", document=document, seed=193 + index)
    equal_state(state, host.call("inspect")["state"])
    host.call("close")


def equal_state(left, right):
    # The save codec must preserve identities, not just normalized projections.
    if left != right:
        raise AssertionError("restored state differs")
