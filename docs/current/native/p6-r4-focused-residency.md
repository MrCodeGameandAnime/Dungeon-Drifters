# P6 R4 focused browser residency

**Disposition: REVISE.** The first isolated Goblin Lord repetition failed the
existing active-stall threshold. The batch stopped at 1 of 12 planned actions.
No integrated qualification is recommended yet. Production defaults, `native`,
and the 256 MiB candidate limit remain unchanged; #60 and #62 remain open.

## Evidence

The runtime baseline is `b653cf2964f2801a4a498e60ab62c5ac76cc94b4`.
The [raw checkpoint](p6-r4-evidence/residency-qualification.json) records source
and proof artifact hashes, browser version, and the generated asset-map overlay
hash. The evaluator bundle matched the generated bundle before the overlay was
used. Test-only observers retain scene and queue handles for inspection and
teardown; the gameplay action was submitted once through the real Pyodide
runtime. No production runtime code changed for this checkpoint.

| Observation | Goblin Lord, repetition 1 |
|---|---:|
| Input to first pose | 191.9 ms |
| Input to last completion | 15,422.0 ms |
| Input to next ready | 15,447.2 ms |
| Maximum active resource hold | 218.0 ms |
| Observed refresh proxy | 16.7 ms |
| Two-refresh limit | 33.4 ms |
| Peak logical reservation | 266,602,159 bytes (254.25 MiB) |
| Headroom at peak | 1,833,297 bytes (1.75 MiB) |
| Ready logical reservation | 238,963,188 bytes (227.89 MiB) |

Nine of ten active resource holds exceeded the limit. There was no fallback,
and the action was accepted once. The trace reported four completed playback
dispatches and no dropped events. The hold is the time the visible-resource
readiness wait remained blocked; this sample does not establish which asset or
stage caused it. Latencies are software timestamps, not physical display times.

## Resource lifetime

At ready, the live queue had no active or queued work, no stale non-visible
priority-zero or multiply held leases, and its charged bytes equaled ready
resident bytes. Four ready entries were unpinned. Both observed queues had zero
bytes and entries after disposal. The standalone retained-frame comparison was
pixel-exact and restored the image layer. No live frame snapshot was observed
in this action.

The small peak headroom is not proof of an unavoidable visible set. The trace
does not record the per-resource peak breakdown or the byte size of the four
unpinned entries. Determine whether the high-water mark is visible demand,
temporary decode/fetch reservations or reclaimable cache before proposing a
change. A focused next check should capture the missing keys and load phases at
the hold, without changing the scheduler or increasing the budget.

Wasm linear memory was 16.13 MiB. Peak sampled CDP JavaScript heap used was
18.02 MiB; observed blob peak was 20.24 MiB and decoded RGBA estimate was
111.66 MiB. These peaks are not necessarily simultaneous. Logical accounting,
heap, blob and decoded estimates are distinct; browser process memory and
physical GPU residency were not measured.

## Reproduction and limits

From `root`, with the same built Approach site and matching generated bundle:

```text
node tests_graphics/r4_browser_residency.mjs <site> <output.json> --bundle=<bundle> --qualify
```

Set `DD_TEST_PYTHON` and, when required,
`PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH`. The collector plans three independent
repetitions of each of the four encounters, saves after each action, and stops
on the first failure. It did not run Warrior Pair, Shaman Pair, Elite Patrol or
the remaining Lord repetitions. Repeatability, progressive retention and
matched-control performance remain unqualified. No native, full-campaign,
endurance or physical-device runs were performed.
