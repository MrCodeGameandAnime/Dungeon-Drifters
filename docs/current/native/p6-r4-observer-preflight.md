# P6 R4 | Observer Preflight

**Disposition: REVISE.** The one authorized Goblin Lord action ran before the
mandatory strict preflight was completed. It returned exit 1: queue 0 had been
collected before the ready snapshot. No second browser action was run.

The [retained trace](p6-r4-evidence/observer-verification-trace.json.gz) records
queue 1 directly (7 visible resources, 18 entries, 477,588,569 bytes, no active
or queued work) and zero-work, zero-byte disposal records for queues 0 and 1.
Queue 0's disposal does **not** establish its ready-state ownership. No runtime
ownership failure was established; the missing observation remains a blocker.
Trace SHA-256: `90F2476215A3C007857B14EBB46E58C6EB7284B14A701B7D126B663EC1687A51`.

The test-only observer now requires both direct handles and exactly one disposal
record per expected ID. The painted evaluator projection determines visible keys
and expected lease multiplicity; the existing resource trace accounts for
legitimately retained unleased entries and frame reservations. Observer failures
and runtime invariant failures are reported separately. No scheduler or runtime
source was changed.

Offline preflight: 27 tests passed with
`node --test root/tests_graphics/r4_selection_ownership.test.mjs root/tests_graphics/r4_selection_diagnostics.test.mjs root/tests_graphics/r4_delivery.test.mjs root/tests_graphics/r3_deadline_schedule.test.mjs`.
This is not a successful live verification. First-imminent scheduling remains
provisionally accepted as described in the prior review; P3 is not started.
