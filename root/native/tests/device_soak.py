"""Run the N0 workload inside one VM on the Android diagnostic host."""

import gc
import json
import time

from dd_native_bridge import dispatch
from n0_scenario import cycle


class LocalHost:
    def __init__(self):
        self.next_id = 1

    def send(self, op, **fields):
        request = {"version": 1, "id": self.next_id, "op": op}
        self.next_id += 1
        request.update(fields)
        encoded = json.dumps(request)
        return json.loads(dispatch(encoded)), encoded

    def call(self, op, **fields):
        response, _ = self.send(op, **fields)
        if not response.get("ok"):
            raise AssertionError("%s failed: %s" % (op, response))
        return response


def run(sessions=100, seconds=1800):
    if sessions < 1 or seconds < 0:
        raise ValueError("invalid soak duration")
    host = LocalHost()
    started = previous = time.time()
    count = peak = retained_max = 0
    warm = None
    while count < sessions or time.time() - started < seconds:
        cycle(host, count)
        count += 1
        peak = max(peak, gc.mem_alloc())
        gc.collect()
        retained = gc.mem_alloc()
        retained_max = max(retained_max, retained)
        if warm is None:
            warm = retained
        now = time.time()
        if now < previous:
            raise AssertionError("device clock moved backwards during soak")
        previous = now
        if count % 100 == 0:
            print("DD_NATIVE|DEVICE_SOAK_PROGRESS|%d" % count)
    report = {"sessions": count, "elapsed_seconds": previous - started,
              "sampled_peak_bytes": peak, "warm_retained_bytes": warm,
              "max_retained_bytes": retained_max, "final_retained_bytes": retained}
    print("DD_NATIVE|DEVICE_SOAK|PASS|" + json.dumps(report))
