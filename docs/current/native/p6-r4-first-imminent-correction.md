# P6 R4 | First-Imminent Scheduling Correction

## Disposition

**REVISE: targeted behavior demonstrated; one live ownership observation remains
unqualified.** The corrected selector requested Branoc Hit 746.3 ms before its
deadline, versus 30.7 ms in the preceding diagnostic. Its 28.9 ms setup hold
disappeared in the single corrected action. No production scheduling failure
was demonstrated. The post-action ready-state observer failed on a test-only
`WeakRef` call; the trace-based reconstruction and disposal results below are
supporting evidence, not a substitute for a direct ready-state observation.
No repeat action was run. Preliminary release feasibility and production
adoption are not claimed.

Baseline: `e05f09535de3013b225b093399411c071504ccac` on
`native-experiments`. [Previous checkpoint](p6-r4-bounded-selection-batch-validation.md)
is the historical comparison. P1 accounting and P4 retention/eviction are
unchanged; P3 runtime preparation remains deferred. `native`, production
defaults and issues #60/#62 are untouched.

## Change

The [selector](../../../root/web/play/woodland/presentation_delivery.mjs) now
consumes the exception only at the over-soft-gate preview boundary:

```diff
-    if (firstImminent) {imminentSeen=true;if (invocation) firstKey=n.key;}
     if (policy!=="full" && bytes+n.bytes>softLimit) {
       if (!firstImminent) {
         if (invocation) record(n,before,near,false,true,"soft-skip");
         continue;
       }
+      imminentSeen=true;
+      if (invocation) firstKey=n.key;
       const room=queue.preparationRoom([...selected,n]);
@@
-      record(n,before,near,firstImminent,false,"normal");
+      record(n,before,near,false,false,"normal");
```

Normal candidates do not consume it. Passing and failing previews both consume
it until the next invocation. Visible selection, ordering, the strict absolute
soft gate, hard-room checks, priorities, queue ownership and disposal remain
unchanged. No additional preview can occur in an invocation. The only other
runtime-file edits are diagnostic marker metadata in the same selector.

## Evidence

| Artifact | SHA-256 |
|---|---|
| [Corrected raw trace](p6-r4-evidence/first-imminent-corrected-trace.json.gz) | `1bd7a0e45815de1417045b28f62a99d4ce0f55ea17f106037b967a1d14da39d3` |
| [43 frozen snapshots](p6-r4-evidence/first-imminent-frozen-snapshots.json) | `cfd38759fc4d2966f4baae8849c8c40ef8d8f9eff1e678f2ca7bf419101a817e` |
| [Runtime comparison](p6-r4-evidence/first-imminent-runtime-analysis.json) | `c4eac793745915c157b47a0e73e94ea95ac1b86ee4e33b1b1f10ea385b6f32cd` |
| [Ownership reconstruction](p6-r4-evidence/first-imminent-ownership-reconstruction.json) | `65f6696869c77d3ce33af0feb4c4eebb74efd9f6ff302dc3493f8216720738a9` |

The raw trace records source and proof hashes. The runtime source hashes match
the checkpoint. The tested browser harness had `ref()` instead of
`ref.deref()` in its post-action observer. That one test-only line was corrected
after the run and covered by two offline mock tests. The comparison script
verifies the exact tested harness hash by reversing only that line; the corrected
observer has **not** been revalidated in a browser. No runtime selector change
was made after the action.

The proof's `present.wasm` SHA-256 is
`badbf7ccffadb71a3d9a956b06a4474260ba2fea951d3265be97e9160f913925`;
the encoded overlay SHA-256 is
`2c5d48aa21c21e3a7c899a3effe36c204833ae0f59424f07efd7ce49419d2ded`.
The trace and comparison contain the remaining source/proof hashes.

## Focused and offline checks

The [selector tests](../../../root/tests_graphics/r4_selection_diagnostics.test.mjs)
cover normal and multiple normal candidates, successful and failed attempts,
competing deadlines, visible resources, reset, non-deadline policy and diagnostic
equivalence. The historical selector remains a distinct reference; the intended
behavior change is asserted explicitly. The delivery test's formerly normal
first candidate now permits the later exception. Queue cancellation, admission
and ownership tests remain in the focused suite. The
[observer tests](../../../root/tests_graphics/r4_selection_ownership.test.mjs)
exercise the corrected test-only WeakRef reader and its error path without a
browser.

**24/24 focused tests passed.** The initial focused run identified the obsolete
delivery expectation; it was updated to the authorized contract. No broad
qualification ran.

The [offline replay](../../../root/tests_graphics/r4_first_imminent_counterfactual.mjs)
uses the corrected selector and the queue's actual hard-room calculation on
each historical snapshot. Branoc Hit received and passed the exception in
43/43 cases. No prior selection was displaced and no unexpected differences were
found. Each invocation made one preview. Projected post-reclaim charge was
208,158,144 bytes, leaving 328,712,768 bytes against the hard budget; without
reclaim, charged plus additional was 442,586,133 bytes. These are independent
frozen snapshots, not a simulation of evolving live leases or eviction.

## Single browser action

Goblin Lord, seed 431, 1280 x 720, deadline policy, 750 ms lookahead, canonical
assets, 512 MiB hard budget, exact 193,273,528.32-byte soft gate and 33.4 ms hold
threshold. Browser 153.0.8010.12, proof and overlay match the preceding diagnostic.
The test-only weak-handle disposal observer adds instrumentation not present in
the preceding run. Timing is therefore not an uninstrumented or repeated trial.

| Branoc Hit, Plan 4 | Previous | Corrected |
|---|---:|---:|
| First observed eligible invocation | 27 | 27 |
| First selected invocation | 70 | 27 |
| Request lead to deadline | 30.7 ms | 746.3 ms |
| Ready lead to deadline | -32.4 ms | 691.0 ms |
| Active resource hold | 28.9 ms | 0 ms |
| Preview required bytes | 208,158,144 | 208,158,144 |

The corrected hit was selected by the first eligible invocation and passed the
hard-room preview. Request, admission and readiness occurred at -6,639.9,
-6,639.8 and -6,584.6 ms relative to target input; deadline was -5,893.6 ms.
Previous request/admission/readiness were -6,307.0, -6,306.9 and -6,243.9 ms,
with deadline -6,276.3 ms. Absolute origins differ, so leads are the comparison.
The historical 47.9 ms failure did not reproduce in either diagnostic; it cannot
be claimed fixed by this single action.

The corrected trace had 78 selector invocations, 51 exception attempts, no
normal-gate consumption, no rejected previews and at most one attempt per
invocation. The previous trace had 79 invocations, 9 attempts and 63 normal
consumptions. More previews across invocations are expected from removing the
premature marker; this is not an extra attempt within an invocation. Both hit
selection snapshots had 14 ready entries and 420,633,880 charged bytes.

### Resources and presentation

| Full target scene | Previous | Corrected |
|---|---:|---:|
| Queue requests / image preparations | 37 / 36 | 37 / 36 |
| Repeated requests / completed reloads | 11 / 10 | 11 / 10 |
| Evictions | 18 | 18 |
| Memory / worker / behind-head waits | 0 / 11 / 12 | 0 / 9 / 7 |
| Peak logical bytes | 534,048,661 | 534,048,661 |
| Minimum hard headroom | 2,822,251 bytes | 2,822,251 bytes |
| First-use misses | 1 | 0 |

Peak was 509.31 MiB: 498,996,079 resident and 35,052,582 temporary bytes,
with zero retained-frame or unmapped bytes at that snapshot. No over-budget
reservation, invalid eviction, cancelled active work, load failure, fallback or
trace omission was observed. Each trace cancelled one queued request before
admission. Logical charges are not physical GPU, process, JS or
Wasm memory. Counts cover the full target scene; the trace also records the
post-input subset. Eviction validity is reconstructed from ordered lease events.

| Opening hold | Previous | Corrected | Difference |
|---|---:|---:|---:|
| Branoc approach | 92.6 ms | 92.3 ms | -0.3 ms |
| Goblin Lord approach | 226.3 ms | 258.9 ms | +32.6 ms |
| Goblin approach | 91.7 ms | 104.8 ms | +13.1 ms |
| Goblin Warrior approach | 113.1 ms | 131.9 ms | +18.8 ms |

Other target-scene startup/Plan 3/Plan 4/Plan 5 opening holds were 452.5/192.0/
113.5/131.5 ms previously and 403.4/159.2/95.2/107.7 ms corrected. These
single-action differences are not causal evidence of the scheduling change.
First-pose latency was 124.4 versus 122.1 ms; last completion was 14,275.6
versus 14,342.1 ms after target input. Frame gap p50/p95/max was
16.7/16.7/16.8 versus 16.7/16.8/66.6 ms. The isolated 66.6 ms frame gap was not
an active resource hold; its cause is not established. No long task was
recorded after target input. No physical memory experiments were performed.

### Ownership and limitation

Both observed queues were closed with zero active work, bytes and entries after
test-owned disposal. The live ready-state observer failed before recording its
snapshot due to the `WeakRef` error described above. The
[offline reconstruction](../../../root/tests_graphics/r4_first_imminent_ownership.mjs)
replays the ordered lease events and compares them with the shipped Wasm idle
plan under the inferred unchanged roster of this nonlethal, damage-only batch.
It found seven expected keys, each with two ready priority-zero leases, no
unmatched releases or unexpected keys. Reconstructed final resident charge was
477,588,569 bytes, temporary/frame bytes and active/queued work zero; it matches
the last reported total. This is strong evidence for the fixed-roster case, but
not a direct observation of the visible DOM or the failed live snapshot.

The smallest next step is an independently authorized focused verification of
the fixed observer, not a new scheduler or retention policy. Until then keep
R4 at REVISE. Do not begin P3 runtime preparation or Phase B automatically.

## Reproduction

From the repository root, with the matching generated proof and overlay:

```powershell
node --test root/tests_graphics/r4_selection_diagnostics.test.mjs root/tests_graphics/r4_delivery.test.mjs root/tests_graphics/r3_deadline_schedule.test.mjs root/tests_graphics/r4_selection_ownership.test.mjs
$proof = 'root/native/out/r4-dev/.pytest-tmp-r4-site-v7/presentation-proof'
$assets = 'root/native/out/r4-dev/r4-encoded-bundle/assets.browser.json'
$old = 'docs/current/native/p6-r4-evidence/selection-diagnostic-trace.json.gz'
$new = 'docs/current/native/p6-r4-evidence/first-imminent-corrected-trace.json.gz'
node root/tests_graphics/r4_first_imminent_counterfactual.mjs $old $proof $assets
node root/tests_graphics/r4_first_imminent_runtime.mjs $old $new
node root/tests_graphics/r4_first_imminent_ownership.mjs $new $proof $assets
```

The offline commands emit JSON to stdout, or accept a final output path. The
following command documents the **one already executed** action, not permission
to repeat it:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = 'C:\Users\User\AppData\Local\Packages\OpenAI.Codex_2p2nqsd0c76g0\LocalCache\Local\ms-playwright'
$env:DD_TEST_PYTHON = 'C:\Users\User\AppData\Local\Python\bin\python.exe'
node root/tests_graphics/r4_browser_residency.mjs root/native/out/r4-dev/.pytest-tmp-r4-site-v7 docs/current/native/p6-r4-evidence/first-imminent-corrected-trace.json.gz --bundle=root/native/out/r4-dev/r4-encoded-bundle --selection-correction
```
