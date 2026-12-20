# P6 R4 browser resource checkpoint

Experimental only. The production renderer and adoption thresholds are unchanged.
The prior R4 assessment remains REVISE; this checkpoint is not final qualification.
The work starts from `138d05ad171c1abeaea9c5ff27c1d555f015d07c` on
`native-experiments`, based on `native`.

## Findings

The browser control retains its original 768 MiB diagnostic limit; the candidate
remains limited to 256 MiB. The earlier diagnostic accidentally changed the
control and is not a valid matched comparison. The original control behavior is
restored. Neither limit represents measured physical GPU memory.

The isolated Goblin Lord action exposed a stale speculative sheet lease and an
overly conservative reservation that charged temporary decode space for every
resident sheet. The old accounting reported 290,716,544 bytes for the visible
set against 268,435,456 bytes. A subsequent run stalled with an unneeded
56,094,227-byte sheet still leased. The fix releases speculative leases under
pressure, charges encoded bytes from the build manifest, validates their size
on fetch, and releases the decode/fetch scratch reservation only when loading
finishes. Decoded RGBA and a separate upload allowance remain charged. A
displayed cell can be retained without pinning its whole sheet when overlapping
frames require it; its backing storage is also charged to the same budget.

The browser exposes Wasm linear memory and sampled JS heap. Blob sizes are
observed; decoded RGBA and upload/scratch costs are estimates. Browser caches,
driver allocations and GPU residency are not directly measured. Peak samples
from different categories need not be simultaneous and must not be added as a
physical memory measurement.

## Focused development checks

Use `root/tests_graphics/r4_browser_residency.mjs` with a built site and a
matching `--bundle` from `root/tools/build_presentation.py --scope approach`.
The harness verifies the evaluator bundle identity before serving the generated
asset metadata. It launches a real Pyodide session from a valid seeded save and
submits one authoritative action per encounter; it does not traverse campaigns.
The `--snapshot-check` mode compares the retained cell pixel-for-pixel and
checks restoration of the normal image layer.

From `root`, after building the Approach site and a matching bundle:

```text
node tests_graphics/r4_browser_residency.mjs <site> <output.json> --bundle=<bundle> --node=surface_goblin_lord --policy=deadline --expect-ready
node tests_graphics/r4_browser_residency.mjs <site> <output.json> --bundle=<bundle> --nodes=surface_warrior_pair,surface_shaman_pair,surface_elite_patrol --policy=deadline --expect-ready
```

Set `DD_TEST_PYTHON` to the gameplay Python executable and, if needed,
`PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` to the browser executable. The focused
Python R4 suite passed 10 tests; the scheduler/image Node suites passed 14.
The standalone frame snapshot pixel check also passed. The full-control
Warrior Pair sample completed with a 477,167,104-byte logical peak under the
historical control limit.

The focused scheduler and image tests cover shared leases, cancellation,
temporary reservations, encoded-size validation and eviction. Full campaign
screening now requires an explicit `--full-screen` opt-in; final qualification
remains deferred until a stable finalist and bounded collectors exist.

## Evidence and remaining gates

The following diagnostic files are working-state evidence, not exact-SHA
release qualification:

- [Initial browser samples](p6-r4-evidence/residency-live-before.json)
- [Lord stall before correction](p6-r4-evidence/residency-lord.json)
- [Visible-set limit after the first attempt](p6-r4-evidence/residency-lord-after.json)
- [Temporary accounting with stale lease](p6-r4-evidence/residency-lord-accounted.json)
- [Corrected Lord action](p6-r4-evidence/residency-lord-final.json)
- [Other isolated actions](p6-r4-evidence/residency-other-final.json)

The corrected Lord, Warrior Pair, Shaman Pair and Elite Patrol actions completed
without fallback. The Lord peak logical reservation was 266,602,159 bytes;
Wasm linear memory was 16,908,288 bytes. The other three peaks were
262,954,446, 266,376,448 and 265,480,681 bytes, respectively. Each case ran
once, so these results do not establish stability or pacing qualification.
No full browser campaign or native qualification was rerun. The historical
native screen is not fresh evidence for this candidate. Full integrated pacing,
endurance, Android, DualSense and calibrated video remain unqualified. No
production adoption or issue closure is implied.

The subsequent [focused residency qualification](p6-r4-focused-residency.md)
stopped on an active-playback stall in the first Lord repetition.
