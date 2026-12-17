"""Exercise large inventory or story projections using a restored N0 fixture."""

import gc


def action(host, name, screen):
    response = host.call("overworld", action=name)
    assert response["view"]["screen"] == screen, (name, response["view"])


def run(host=None):
    if host is None:
        from device_soak import LocalHost

        host = LocalHost()
        host.next_id = 2  # The device has already restored request 1.
    screen = host.call("view")["view"]["screen"]
    if screen == "hub":
        mode = "inventory"
        initial = host.call("inspect")["state"]
        items = initial["party"]["shared_items"]
        assert len(items) >= 20
    elif screen == "rest":
        mode = "story"
        initial = host.call("inspect")["state"]
        assert "m8_azh_archive_memory" not in initial["story"]["completed_events"]
    else:
        raise AssertionError("unexpected fixture screen: " + screen)

    peak = 0
    for index in range(20):
        if mode == "inventory":
            action(host, "hub_inventory", "hub_inventory")
            action(host, "back", "hub")
            action(host, "options", "options")
            host.call("fail_next_save")
            failed, _ = host.send("save")
            assert not failed["ok"] and failed["document"] is None
            document = host.call("save")["document"]
            host.call("close")
            host.call("restore", document=document, seed=193 + index)
        else:
            action(host, "open_pair_story", "story_scene")
            action(host, "cancel", "rest")
            action(host, "open_archive_memory", "story_scene")
            action(host, "cancel", "rest")
        assert host.call("inspect")["state"] == initial
        if hasattr(gc, "mem_alloc"):
            peak = max(peak, gc.mem_alloc())
        gc.collect()

    if mode == "story":
        action(host, "open_archive_memory", "story_scene")
        action(host, "story_choice_one", "story_scene")
        action(host, "back", "rest")
        completed = host.call("inspect")["state"]
        assert completed["story"]["completed_events"].count("m8_azh_archive_memory") == 1
        assert completed["story"]["knowledge_facts"]["m8_fact_ashen_regent"] == "confirmed"
        action(host, "open_archive_memory", "rest")
        assert host.call("inspect")["state"] == completed
    sample = str(peak) if hasattr(gc, "mem_alloc") else "unavailable"
    print("DD_NATIVE|EXTENDED_STRESS|PASS|%s|iterations=20|sampled_peak=%s" % (mode, sample))
