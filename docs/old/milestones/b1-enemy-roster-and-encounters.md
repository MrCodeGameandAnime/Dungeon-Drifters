# B1 Enemy Roster and Encounters

**Status:** CLOSED AND SEALED
**Qualified implementation:** `0ec9ac9dd971a8c8d9905073c544ecb7cdfb5ebf`
**Pre-B1 architecture baseline:** `0ca551a281d4a7a0f5d58908ffeb80227be9f3ad`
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

The original B1 content implementation, `1510bff36fd9544a90d8d92461bb9cef8eec05d6`,
passed exact-SHA hosted CI in [Actions run
46481588518](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46481588518).
The bounded memory correction is `259f100f151bca1dd3c9f68875f6147e64b0bbaa`.
Its exact-SHA hosted CI passed in [Actions run
46511640593](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46511640593):
2,869 root tests, 99 web tests, 57 profile-service tests, authored-content
validation, compilation, browser build and the cumulative Playwright smoke
passed. PostgreSQL integration, migration-from-zero and Alembic parity also
passed. The smoke ended with `PYD7|PASS` and included the cumulative campaign
journeys.

Local checks on the correction candidate passed 186 focused tests, 99 web
tests, authored-content validation (30 enemies, 75 encounters, 7 routes),
compilation, the 385-file browser build and full Playwright smoke. The local
Python 3.12 root run reported 2,857 passed and 12 failures in forced-overlay
compatibility tests because this interpreter lacks `annotationlib`; the
hosted Python 3.14 root suite passed all 2,869 tests.

The exact pinned executable was verified at
`C:\Users\User\AppData\Local\Packages\OpenAI.Codex_2p2nqsd0c76g0\LocalCache\Local\DungeonDrifters\micropython\v1.29.0\source\ports\windows\build-standard\micropython.exe`:
MicroPython v1.29.0, 488,960 bytes, SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`. The
regular `%LOCALAPPDATA%` path was absent. The `enum_980` executable is a
different 486,912-byte build and was not used.

The correction removed avoidable temporary containers from content and
historical event validation, avoided re-normalizing trusted private event
history during append-only operations, and reduced redundant snapshot and
candidate-state allocations. Public validation remains strict; content,
authored encounter/reward data, historical compatibility, schemas and heap
thresholds are unchanged.

The 1472 KiB stable point was intermittent (2/3) and is retained as historical
evidence. The owner approved 1488 KiB stable / 1216 KiB expected memory limit.
The profile update is commit
`0ec9ac9dd971a8c8d9905073c544ecb7cdfb5ebf`; its exact pinned matrix passed
CPython native, forced-overlay CPython, MicroPython v1.29.0, semantic parity,
1488 KiB stable 3/3, and 1216 KiB expected limit 3/3, ending with
`MYP20|RESULT|CLOSURE_COMPLETE`.

Exact-SHA hosted CI for the profile update passed in [Actions run
46560722663](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46560722663):
2,870 root tests, 99 web tests, 57 profile-service tests, authored-content
validation, compilation, browser build, cumulative Playwright smoke, PostgreSQL
integration, migration-from-zero and Alembic parity. The pinned runtime matrix
was executed locally against the exact same implementation SHA because hosted
CI does not run the pinned Windows executable.

B1 was independently reviewed and formally accepted. The owner closed and
sealed the milestone against implementation
`0ec9ac9dd971a8c8d9905073c544ecb7cdfb5ebf`. Exact-SHA hosted CI passed in
[Actions run 46560722663](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46560722663),
and the owner independently verified the following documentation-head CI was
green. Preserve the recorded runtime qualification profile: 1488 KiB stable
3/3, 1216 KiB expected memory limit 3/3, and semantic parity PASS. Historical
1472 KiB and earlier B0, architecture, and runtime evidence remain unchanged.

B2.1 measurement and B2.2 findings/proposals are authorized against this
qualified baseline only. Gameplay, authored content, progression, rewards,
and economy changes remain unauthorized until explicit owner approval at the
B2.2 gate. M9 remains separate and has not started.

See the B1 comparison and pinned-runtime measurements in `docs/probe.md`.
Preserve the historical B0 reference and all earlier timestamped probe
outputs unchanged.
