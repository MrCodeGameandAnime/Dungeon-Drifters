# B1 Enemy Roster and Encounters

**Status:** Approved; implementation and qualification in progress
**Baseline:** `0ca551a281d4a7a0f5d58908ffeb80227be9f3ad`
**Authority:** Owner-supplied `DD-B1-Enemy-Roster-and-Encounter-Specification.md`

## Purpose

B1 delivers the finite enemy roster and authored encounter packages in the
approved specification. Its authored values are implementation inputs, not a
campaign balance verdict. M9 integrated balance tuning remains deferred until
B1 is implemented and qualified.

The R0-R12 architectural refinement is closed and accepted at the baseline
above, with exact-SHA hosted qualification in [Actions run
46296216765](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46296216765).
This B1 package does not reopen architectural refinement.

## Approved Content Boundary

- Preserve the 11 existing enemy identities and add the 19 approved identities.
- Author all 30 enemies at tiers 0-3, for 120 authored tier profiles.
- Add exactly 50 approved moves, preserving existing move identities and
  mechanics.
- Add 47 encounter packages: ten each for Floors I-IV, six for the Floor V
  approach, and one for the Floor V reunion. Keep the eight Surface packages
  unchanged.
- Preserve route node IDs, rest placement, route progression, boss deployment,
  M8 source IDs, and existing reward ownership.
- Keep the save schema unchanged. Current route nodes may associate a
  non-serialized legacy encounter ID so historical event evidence remains
  valid without altering the newly authored compositions.

## Exclusions

B1 does not authorize new combat mechanics, lore, art, route nodes, progression
gates, save schemas, or M9 balance tuning. Do not change the historical B0
preliminary balance reference or existing timestamped probe outputs. Record
new runtime qualification separately in `docs/probe.md`.

## Qualification Record

The local candidate checks on 2026-11-30 passed 2,861 root tests and 99 web
tests, authored-content validation (30 enemies, 75 encounters, 7 routes),
Python compilation, the 385-file browser build, and the complete Playwright
smoke journey.

The exact pinned executable was verified at
`C:\Users\User\AppData\Local\Packages\OpenAI.Codex_2p2nqsd0c76g0\LocalCache\Local\DungeonDrifters\micropython\v1.29.0\source\ports\windows\build-standard\micropython.exe`:
MicroPython v1.29.0, 488,960 bytes, SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`. The
regular `%LOCALAPPDATA%` path was absent. The `enum_980` executable is a
different 486,912-byte build and was not used.

Native and forced-overlay CPython passed the runtime matrix. The pinned
MicroPython run at the approved 1472 KiB profile failed at
`M4_FLOOR_TWO_PROBE` with a `MemoryError` while validating run-event history.
The matrix stopped there; it did not run the 1472 KiB repeatability check or
the 1216 KiB expected-limit check. Pinned qualification is therefore
**incomplete and not passed**. Preserve the approved 1472/1216 KiB profile;
do not raise either threshold without owner approval. Exact-SHA hosted
qualification is pending after this candidate is pushed.

Do not seal B1 until both exact-SHA hosted qualification and the pinned
MicroPython requirements are resolved. Preserve the historical B0 reference
and timestamped probe outputs unchanged.
