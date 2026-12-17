"""Measure one embedded VM over repeated real sessions and save/reload cycles."""

import argparse
import ctypes
import json
import statistics
import tempfile
import time
from pathlib import Path

from qualify_bridge import Host
from n0_scenario import cycle


class MemoryHost(Host):
    def __init__(self, command, cwd):
        super().__init__(command, cwd)
        self.samples = 0
        self.max_pending_used = 0
        self.max_retained = 0
        self.min_largest_free = None
        self.max_stack = 0
        self.max_gc_us = 0
        self.gc_count = 0
        self.last_retained = None
        self.latencies = []

    def raw(self, text):
        start = time.perf_counter_ns()
        response = super().raw(text)
        line = self.process.stdout.readline().strip().split("|")
        if len(line) != 8 or line[0] != "DD_NATIVE_MEMORY":
            raise AssertionError("missing memory sample: %s" % line)
        before, retained, _, largest, stack, count, pause = map(int, line[1:])
        self.samples += 1
        self.max_pending_used = max(self.max_pending_used, before)
        self.max_retained = max(self.max_retained, retained)
        self.min_largest_free = largest if self.min_largest_free is None else min(self.min_largest_free, largest)
        self.max_stack = max(self.max_stack, stack)
        self.max_gc_us = max(self.max_gc_us, pause)
        self.gc_count = count
        self.last_retained = retained
        self.latencies.append((time.perf_counter_ns() - start) / 1_000_000)
        return response


def process_memory(process):
    if not hasattr(ctypes, "WinDLL"):
        return None
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in (
                "peak_working_set", "working_set", "quota_peak_paged", "quota_paged",
                "quota_peak_nonpaged", "quota_nonpaged", "pagefile", "peak_pagefile", "private_usage")]

    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    api = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
    api.argtypes = (wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD)
    api.restype = wintypes.BOOL
    if not api(wintypes.HANDLE(int(process._handle)), ctypes.byref(counters), counters.cb):
        return None
    return {"peak_working_set_bytes": counters.peak_working_set,
            "private_bytes": counters.private_usage}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", required=True, type=Path)
    parser.add_argument("--package", required=True, type=Path)
    parser.add_argument("--sessions", type=int, default=100)
    parser.add_argument("--seconds", type=int, default=0)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.sessions < 1 or args.seconds < 0:
        parser.error("invalid duration or session count")
    with tempfile.TemporaryDirectory() as cwd:
        host = MemoryHost([str(args.host.resolve()), str(args.package.resolve()), "--pipe-stats"], cwd)
        started = time.monotonic()
        count = 0
        warm = None
        try:
            while count < args.sessions or time.monotonic() - started < args.seconds:
                cycle(host, count)
                count += 1
                if count == 1:
                    warm = host.last_retained
                if count % 100 == 0:
                    print("DD_NATIVE|SOAK|%s|seconds=%.1f" % (count, time.monotonic() - started), flush=True)
            memory = process_memory(host.process)
        finally:
            host.close()
        times = sorted(host.latencies)
        report = {"sessions": count, "elapsed_seconds": time.monotonic() - started,
                  "requests": host.samples, "warm_retained_bytes": warm,
                  "final_retained_bytes": host.last_retained,
                  "max_retained_bytes": host.max_retained,
                  "sampled_pending_result_max_used_bytes": host.max_pending_used,
                  "min_post_gc_largest_free_bytes": host.min_largest_free,
                  "sampled_stack_max_bytes": host.max_stack, "gc_count": host.gc_count,
                  "max_gc_us": host.max_gc_us, "process": memory,
                  "latency_ms_median": statistics.median(times),
                  "latency_ms_p95": times[int((len(times) - 1) * .95)], "latency_ms_max": times[-1]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("DD_NATIVE|SOAK|PASS|" + json.dumps(report))


if __name__ == "__main__":
    main()
