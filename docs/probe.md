# MicroPython Probe Notes

**Status:** supplemental run log. The Hub-only, Floor One, signature-weapon, M3, M4A baseline, and M5 records below remain historical checkpoints. The 2026-11-09 M4 temporary-helper/Hub-recruitment revision passed pinned MicroPython v1.29.0 locally: 1152K stable 3/3 and the expected 1024K memory-limit classification 3/3. Its exact-SHA hosted workflow also passed on `0aa4ecd5c15013af9c1456db8a53ada50e58357b` ([run 42704099577](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/42704099577)). These values qualify this Windows probe contract only; they are not a hardware-wide MicroPython compatibility or product memory-budget claim.

The historical evidence cited below is stored in `docs/old/7.1.26-10.30.26.zip`. Extract the archive into `docs/old/` to make the referenced `docs/old/mpy/` and `docs/old/save/` paths available.

## Earlier Sealed Baseline

There is already substantial historical probe evidence; this Hub run does not erase it:

- `docs/old/mpy/portability/micropython-closure.md` records the MPY20 closure dated 2026-09-18. Its pinned MicroPython v1.29.0 source was `0fd6c573ea815774668bbb16b8e197c8822368b2` on `win32`. That probe covered the twelve-node surface route through Goblin Lord defeat and Dungeon Entrance, not the later Hub tutorial/extraction loop.
- `docs/old/save/save-r1-plan.md` records a fresh run after the late SAVE-ARCH-R1 fixes on exact commit `3a127f7303fdddf5b8d218524e67dae548b2e0f8`. It identifies the pinned executable as 488,960 bytes with SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`; 448K passed 3/3 and 416K reached the expected `MemoryError` 3/3.

Those are valid qualifications for their recorded source trees and probe contract. They are not evidence that the later Hub-enabled game tree or the extended Hub probe passes the same heap points. The 448K value is a qualification boundary for that harness, not a product memory ceiling or a PS5 requirement.

## First Hub-Tree 448K Failure

The Gate 6 record in `docs/current/hub/hub-implementation.md` describes the first relevant qualification on the exact reviewed Hub tree, dated 2026-10-16:

- CPython, forced-overlay, and default-runtime probes passed.
- The pinned MicroPython 1.29.0 Windows qualification reached `surface_goblin_lord` and failed while building its `BattleView`.
- MicroPython raised `MemoryError` while allocating 136 bytes, despite reporting 13,840 bytes free.
- The Goblin Lord stage did not pass; this was a failure constructing the view, not evidence that the Goblin Lord battle completed.
- The 416K lower-pressure frontier was not run. Gate 6 remained open.

The free-heap figure is not proof that a contiguous 136-byte allocation should have succeeded. Fragmentation is one possible explanation, but this run alone does not establish the cause.

## Probe Findings

While investigating the memory pressure, the route battle factory was found to retain every completed `Battle` object in a list. That kept full battle graphs alive across the route. The probe was changed to retain lightweight battle-composition summaries and a completion count instead. This reduces avoidable probe retention; it does not by itself prove that retained battles were the sole cause of the original Goblin Lord failure.

Keep these observations separate because they came from different probe revisions or runtime artifacts:

| Run | Runtime / probe | Result |
|---|---|---|
| Hub-tree Gate 6 qualification, 448K | Pinned MicroPython 1.29.0 Windows build; exact reviewed Hub tree | Failed constructing `surface_goblin_lord` BattleView; 136-byte allocation failed with 13,840 bytes reported free. |
| Local 448K control before the Hub probe extension | Locally available stock MicroPython 1.29.0 Windows build | Reached `surface_elite_patrol`, then failed allocating 136 bytes. This was a diagnostic reproduction, not the pinned Gate 6 run. |
| Extended probe, 448K | Same locally available stock build; lazy-loaded Hub probe | Failed during `SESSION_IMPORT` on a 2,344-byte allocation, with 61,824 bytes reported free. It did not reach the route. The added probe footprint may contribute; that has not been isolated as the cause. |
| Extended probe, 512K | Same locally available stock build | Passed the complete surface route and Hub tutorial/extraction loop. |

The locally available executable was:

`C:\Users\User\Documents\Dev\Python\micropython\enum_980\root\build\stock\ports\windows\build-standard\micropython.exe`

It reported MicroPython 1.29.0 on `win32`. Its identity was not verified as the exact pinned executable used by the Gate 6 run, so its results must not be substituted for pinned qualification evidence.

## Full Loop Reached at 512K

The extended raw probe passed 27 semantic stages and all 12 surface-route nodes (8 encounters and 3 rests), then exercised:

1. Recruit Azhvielle for the fixed 65-gold cost, leaving 10 of the route's 75 gold.
2. Ready the two-Drifter party.
3. Enter the tutorial battle against exactly three Goblins and complete it through the existing battle logic.
4. Reach Extraction with 120 EXP and 9 gold pending, and verify those rewards are not banked before choosing to return.
5. Return explicitly to the Hub; verify the tutorial rewards are secured, 60 EXP is awarded to each Drifter, shared gold is 19, pending rewards are cleared, and both Drifters have full HP and Mana.

The lowest reported free heap during this 512K run was about 80,096 bytes. The CPython native and forced-overlay raw probes also completed the route and Hub loop. These are exploratory results from the current probe work, not three-run MicroPython stability qualification.

After moving route-evidence release before the Hub probe, the local stock executable was rerun on 2026-10-17 at 512K. It completed the full route and Hub loop with `ROUTE_FINAL_STATE` → `ROUTE_EVIDENCE_RELEASE` → `HUB_RECRUITMENT`, and reported a lowest free heap of 87,168 bytes. This diagnostic used the 486,912-byte local binary with SHA-256 `E90AFC976ED7CB2EE530BE7F5D8C769C1F3B562DF4DDB04A6C589177ED912EFE`, not the pinned executable; it does not close Gate 6.

## Interim Test Evidence and Limits

The following records intermediate runs before the pinned Gate 6 rerun below; their open-gate status is superseded by the final qualification section.

- Focused probe-contract, runtime-matrix, and Hub-extraction tests: 24 passed in the prior run.
- A full root test run reported 1,618 passed and 5 failures in nested content-tooling cases. Those failures came from running with a repository-local pytest temporary directory, which caused nested pytest processes to discover the repository `pytest.ini` and import the repository `app` package instead of each generated project's package. Treat that run as an environment/configuration issue to rerun cleanly, not as a clean full-suite result.
- The final spot rerun in the current shell could not start because the available Python runtime did not have pytest installed.
- `git diff --check` passed after the probe edits.
- At this interim point, the Hub-extended tree's 448K stability and 416K frontier were unqualified. The earlier R1 results remain historical evidence for the R1 tree, not this new game loop. The 2026-10-17 follow-up below supersedes this interim status.

## Final Gate 6 Verification (2026-10-17)

The executable at `%LOCALAPPDATA%\DungeonDrifters\micropython\v1.29.0\source\ports\windows\build-standard\micropython.exe` matched the recorded pinned artifact exactly: 488,960 bytes, SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`; it reported MicroPython v1.29.0 on `win32`.

The first instrumented 448K retry failed during `SESSION_IMPORT`, requesting a 660-byte allocation. Before error formatting or collection, `micropython.mem_info(1)` showed 9,264 free GC bytes and a maximum free run of 11 blocks (176 bytes). This established fragmentation at that failure point, rather than relying on the later post-collection free count. The completed standalone Battle, view, enemy list, and game were probe-only state no longer needed after their assertions. Releasing those references before session import and constructing the session's independent game at `SESSION_CONSTRUCTION` allowed the same marker sequence and full scenario to run at 448K.

The formal `runtime_qualification_matrix.py` run on the resulting tree reported:

- CPython native, CPython forced overlay, and pinned MicroPython default: `PASS`.
- Pinned MicroPython 448K and semantic parity: `PASS`.
- 448K repeated stability: `STABLE_PASS`, 3/3.
- 416K lower frontier: `MEMORY_LIMIT_CONFIRMED`, 3/3.
- Final marker: `MYP20|RESULT|CLOSURE_COMPLETE`.

A raw final-tree 448K run completed all 12 route nodes, Goblin Lord, Hub recruitment, the three-Goblin tutorial battle, extraction, and teardown. Its lowest reported free heap was 24,480 bytes. The 448K and 416K values qualify this Windows probe contract only; they are not gameplay-device limits.

Final local checks on this working tree: 1,648 Python tests passed; 47 web tests passed; content validation passed (5 enemies, 4 weapons, 4 Drifters, 9 encounters, 1 route); compileall passed for the 285 accessible Python files outside generated pytest-cache fixtures; the 134-runtime-file browser build and full Playwright Hub outing/defeat-reselect route passed; and `git diff --check` passed. The profile-service suite, clean migration, and Alembic drift checks remain as previously recorded in the 2026-10-16 qualification; a local repeat was unavailable because the Docker engine pipe was not reachable in this shell.

No Gate 6 MicroPython qualification step remained for the Hub-only probe represented by this section. The later Floor One extension has its own qualification record below. Future changes to shared gameplay/runtime behavior or the probe contract should rerun the pinned matrix and record a new observation rather than treating the measured heap as a product budget.

The Hub stages are in `root/tools/micropython_hub_probe.py`; the route harness and lazy Hub-probe loader are in `root/tools/micropython_probe.py`; the stage contract is in `root/tools/runtime_qualification_matrix.py`.

## Floor One Extension Qualification (2026-10-22)

This qualification covers the Floor One dangerous run added after the Hub-only Gate 6 result. It was run on branch `hub`, with the working tree based on `25a2936dbe0ea22b6b82570283dd32b74773e77a`; the implementation was not committed during qualification.

The exact pinned executable was re-identified before the run:

- MicroPython v1.29.0, `win32`
- Size: 488,960 bytes
- SHA-256: `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`

The completed `runtime_qualification_matrix.py` run reported:

- CPython native, CPython forced overlay, and pinned MicroPython default: `PASS`.
- Pinned MicroPython at 512K: `PASS`; semantic parity: `PASS`.
- 512K repeated full-loop stability: `STABLE_PASS`, 3/3.
- 480K lower pressure point: `MEMORY_LIMIT_CONFIRMED`, 3/3.
- Final marker: `MYP20|RESULT|CLOSURE_COMPLETE`.

The probe completed the existing Surface route and safe Hub tutorial/extraction, then verified the Floor One warning, all ten battles, both Rest transitions, Goblin Lord clear, secured rewards, equal XP award, full HP/Mana restoration, and run save replacement. It also started a post-clear replay at the 50% XP rate, exercised the midway Rest, and extracted there. Assertions include 670 XP per Drifter for the first clear, 115 shared gold after it, 140 EXP and 21 gold for the partial replay extraction, and 136 shared gold afterward. These are current authored placeholder encounter rewards, not a balance target.

The earlier 448K target did not survive the expanded probe: the pinned executable failed before completing the route at that heap. It was not relabeled as a pass. Three independent full-loop runs at 512K passed, and three at 480K reached the expected `MemoryError` classification. This is a harness pressure boundary only; it does not set a memory limit for web, PC, mobile, PS5, or future hardware, and does not justify changing gameplay architecture to chase 448K.

Final cumulative checks on this working tree:

- Root Python suite: 1,689 passed.
- Web test suite: 48 passed.
- Profile service against isolated PostgreSQL 17: 29 passed.
- Migration database upgraded from zero; `alembic check`: no new upgrade operations.
- Content validation: 5 enemies, 4 weapons, 4 Drifters, 10 encounters, 2 routes.
- Static browser build: 138 runtime files; built-site Playwright smoke passed through the Floor One clear, replay extraction, and existing selection/defeat flows.
- Python compilation and `git diff --check`: passed (generated pytest cache fixtures excluded from compilation).

The temporary PostgreSQL qualification container and its databases were stopped and removed after the run. No production service, existing container, or migration was changed.

## Rest-Exit Durability and Map Correction (2026-10-23)

This corrective qualification is based on branch `hub` at commit `7c6449ec61cd20c08a262edf5bcbe979c2ad8ee7`, plus the uncommitted review corrections described here. It does not replace the earlier Floor One implementation record or claim a new commit SHA.

The review findings are addressed as follows:

- Before Recover or Continue leaves a Floor One Rest, an independent Hub fallback is saved with the run forfeited. Before Extract leaves a Rest, an independent Hub fallback is saved with the adjusted partial payout banked. A failed fallback write leaves the live session at the same Rest without changing its state.
- The regression test saves at a dangerous Rest, continues, then injects failure into the final defeat save. Reload still returns to the already committed safe Hub fallback rather than restoring the Rest checkpoint.
- The Map now projects the active route. During Floor One, route nodes before the cursor are complete, the cursor node is current, and following nodes remain; Surface encounter history no longer drives Floor One progress.
- The save-document module description now identifies Schema 10, and the implementation checklist records the already completed location projection.

Qualification on the corrected working tree:

- Root Python suite: 1,696 passed.
- Web suite: 48 passed.
- Content validation: passed (5 enemies, 4 weapons, 4 Drifters, 10 encounters, 2 routes).
- Python compilation and `git diff --check`: passed.
- Static browser build: 138 runtime files. The full Playwright browser smoke passed against the built site in system Chrome, including Floor One boss clear, replay extraction, and defeat/reselect flows. The bundled Playwright Chromium executable was unavailable in this environment, so the installed Chrome executable was used.
- Exact pinned MicroPython v1.29.0 Windows artifact: 488,960 bytes; SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`. CPython native, CPython forced overlay, and MicroPython default passed; pinned MicroPython 512K and semantic parity passed; 512K repeated stability passed 3/3; 480K reached the expected memory-limit classification 3/3; final marker was `MYP20|RESULT|CLOSURE_COMPLETE`.

The profile-service/PostgreSQL suite was not rerun for this correction: no profile-service, API, database, or migration code changed. Its previously recorded 29-test result remains evidence for its recorded tree, not a new result on this working tree. These checks were run before committing; the correction remains uncommitted and unpushed.

## Signature Weapon Progression Qualification (2026-10-29)

This qualification covers the Hub signature-weapon progression extension on
branch `hub`, based at `888f1228f1f2d29ceea1a3183fd9b81e466c2916`, with the
working changes uncommitted and unpushed. Runtime schema 11 and disk schema 12
persist per-Drifter Tier V success. The save envelope remains v1, the profile
API remains `/v1`, and PostgreSQL schema/migrations are unchanged.

The actual pinned executable was re-identified for this run:

- MicroPython v1.29.0, `win32`
- Size: 488,960 bytes
- SHA-256: `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`

The final `runtime_qualification_matrix.py` markers reported:

- CPython native, CPython forced overlay, pinned MicroPython default, and pinned MicroPython 608K: `PASS`.
- Semantic parity: `PASS`.
- 608K repeated stability: `STABLE_PASS`, 3/3.
- 576K lower pressure point: `MEMORY_LIMIT_CONFIRMED`, 3/3.
- Final marker: `MYP20|RESULT|CLOSURE_COMPLETE`.

The probe traversed the existing surface and Floor One Hub flow, then exercised
the reusable weapon-progression path: dismantle Floor One loot, craft a Branoc
component, improve its slot, install the component, snapshot/clone round-trip,
and verify the Tier V flag, installed component, slot progress, Crafting state,
shared materials, and recruited companion remain consistent. The snapshot/clone
stage is an in-memory runtime-state round-trip; disk save/load is separately
covered by the browser flow and CPython persistence tests.

Heap observations from the pinned run:

- At 608K, the post-correction run passed with 52,416 bytes as the lowest observed free heap; the final and teardown readings were 81,360 and 53,312 bytes.
- At 576K, the expected memory-limit classification occurred; the lowest free-heap reading before failure was 77,216 bytes.

The 608K pass and 576K failure bracket this exact Windows probe configuration.
They are not device memory limits or a reason to constrain the web, PC, mobile,
or future console builds.

After this matrix run, a focused Tier V atomicity regression exposed and fixed
the ordering of the random roll and material spend: an RNG failure now leaves
the attempt materials untouched, while either actual outcome still consumes
them. The combined Python/web suite, browser smoke, and pinned matrix were
rerun after this game-only correction. Profile-service, API, and database code
were unchanged; the PostgreSQL/migration qualification below was completed
immediately before this correction rather than rerun afterward.

Final cumulative verification:

- Combined root Python and web pytest suites after the Tier V correction: 1,866 passed.
- Profile service against disposable PostgreSQL 17: 31 passed before the game-only Tier V correction. Migration from zero succeeded and `alembic check` reported no schema drift; no profile-service, API, or database files changed afterward.
- Content validation passed: 5 enemies, 4 weapons, 4 Drifters, 10 encounters, and 2 routes. Generated content catalog and 116-entry dataclass manifest checks passed.
- Python compilation and `git diff --check` passed.
- Static browser build produced 142 files. Full Playwright smoke passed, including the real Hub merchant progression flow and browser save/reload comparison of Branoc's installed component, slot progress, Crafting XP, and shared materials; browser smoke was rerun after the Tier V correction.

The temporary PostgreSQL container was stopped after qualification. No production
database or existing container was changed. At this checkpoint the working tree
was uncommitted and unpushed; the later hosted qualification is recorded below.

## Component Craft-and-Install Correction (2026-10-29)

This follow-up changes component crafting from a shared-inventory item followed
by a separate install action into one atomic craft-and-install action. The
merchant requires an explicit Drifter target, validates the authored component
and slot, rejects an already-installed recipe, consumes its material, installs
the component directly, and awards its authored Crafting XP once. Crafting does
not change slot improvement progress and does not create a component stack.
The installed recipe is omitted for that Drifter; another Drifter's offer is
independent. Weapon inspection remains read-only. Owned alternate components
are deferred. This correction adds no persistence or service/API schema change.

Verification on the corrected, uncommitted `hub` working tree:

- Combined root Python and web suites: 1,869 passed.
- Static browser build: 142 runtime files. Full Playwright smoke passed,
  including `PYD7|BROWSER|WEAPON_SAVE_RELOAD|PASS`: craft-and-install, separate
  improvement, save, reload, and exact comparison of installed part, slot
  progress, Crafting XP, and shared materials.
- Content validation passed (5 enemies, 4 weapons, 4 Drifters, 10 encounters,
  and 2 routes); generated content catalog and 114-entry dataclass manifest
  checks passed; Python compilation and `git diff --check` passed.
- The actual pinned MicroPython v1.29.0 Windows executable matched the recorded
  488,960-byte SHA-256 artifact. Native/overlay CPython, default MicroPython,
  608K MicroPython, and semantic parity passed. The 608K pressure confirmation
  was stable 3/3; 576K produced the expected memory-limit classification 3/3;
  final marker: `MYP20|RESULT|CLOSURE_COMPLETE`.
- The 31-test PostgreSQL service suite and migration checks were not rerun for
  this correction; no service, API, or database code was changed by it. Those
  results remain the preceding qualification evidence, not a new run here.

At this correction checkpoint the working tree was uncommitted and unpushed. The
later hosted qualification is recorded below.

## Final Hosted Qualification (2026-10-29)

GitHub Actions run [40914215425](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/40914215425)
completed successfully for the pushed `hub` SHA
`8099b895f0d6f2e7d0415909d3d98e83216a2f0f`.

- Root Python suite: 1,809 passed; web pytest suite: 60 passed.
- Authored-content validation passed (5 enemies, 4 weapons, 4 Drifters,
  10 encounters, 2 routes); Python compilation passed.
- Browser build produced 142 files. Full Playwright smoke passed, including
  `PYD7|BROWSER|WEAPON_SAVE_RELOAD|PASS`, Hub merchant progression, Floor One
  clear/replay extraction, and the full route.
- Profile service against PostgreSQL: 31 passed. Migration from zero succeeded
  and `alembic check` reported no new upgrade operations.
- The pinned MicroPython result remains the 2026-10-29 qualification above:
  608K passed with stable 3/3 runs and semantic parity; 576K reached the
  expected memory-limit classification 3/3. The final pushed follow-up changed
  browser-smoke synchronization and documentation only; game/runtime sources
  were unchanged from that pinned run.

This is the cumulative closure evidence for the Hub signature-weapon scope.
Future-floor content, balance tuning, and other explicitly deferred systems
remain outside this qualification.

## M1 Permanent Roster Probe (2026-10-30)

The M1 roster probe and shared runtime matrix were run against the uncommitted
working tree based on `4f857b6dce4c91b6ba09e93a5654cd32ead0dbcb` on `dungeon`.
This is working-tree evidence, not a post-change commit SHA.

The exact pinned Windows MicroPython v1.29.0 executable was used: 488,960 bytes,
SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.
The matrix reported native and forced-overlay CPython PASS, default MicroPython
PASS, 624K MicroPython PASS, and semantic parity PASS. The 624K heap run was
stable 3/3; 608K was classified as the expected memory limit 3/3. Final marker:
`MYP20|RESULT|CLOSURE_COMPLETE`.

The route probe now covers M1 initial roster, active-pair selection,
snapshot/clone round-trip, teardown, and no premature recruitment. The
consolidated Python suite passed 1,856 tests; web contracts passed 62; profile
service passed 33 against disposable PostgreSQL 17. Migration-from-zero and
`alembic check` passed. The real-browser pair-order save/reload check is recorded
as pending in the M1 implementation plan because its latest smoke attempts
timed out before app startup while downloading Pyodide assets from jsDelivr.
The preceding full browser smoke passed before that additional assertion was
added.

## M2 Preparation, Trading, And Escape Probe (2026-10-31)

The M2 runtime matrix ran on the uncommitted `dungeon` working tree based on
`4324b35ae21233ddc03901e5376aebd0dc32d831`. The exact pinned Windows
MicroPython v1.29.0 executable was used: 488,960 bytes, SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.

Native and forced-overlay CPython, default MicroPython, the 688K MicroPython
run, and semantic parity passed. The 688K heap point passed 3/3; 672K produced
the expected memory-limit classification 3/3. Final marker:
`MYP20|RESULT|CLOSURE_COMPLETE`.

The route probe now includes M2 preparation/Alchemy, Healing Potion use, Smoke
Bomb exit and same-node retry, Return Talisman XP-only return, and teardown.
Full local verification also passed: root pytest **1,895**, web pytest **63**,
content validation, compileall, a **149-file static browser build**, and the complete
Playwright smoke. The browser smoke emitted the M2 preparation/save-reload,
smoke-escape/retry, and talisman XP-only pass markers.

This is working-tree evidence, not commit- or hosted-run evidence. PostgreSQL
service tests, migration-from-zero, and Alembic check were not rerun because the
Docker engine pipe was inaccessible. No profile-service/API/database
implementation files changed in M2; these checks remain required for final
hosted qualification on the exact committed SHA.

## M3 Gate 5 Advancement Probe (2026-11-05)

The Gate 5 extension is committed on `dungeon` as
`703502a5aeff74ea83f8cde091629368da18826d` (`m5 gate 5`), based on the Gate 4
commit `410ed240f284d79ab37daf7211f9b0d60e409d45`. It extends the existing
probe through authored advancement purchase, loadout, combat effect, and state
round-trip without changing discovery placement or M4/M8 probability ownership.

The pinned Windows MicroPython v1.29.0 executable was re-identified:

- Size: 488,960 bytes
- SHA-256: `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`

The full runtime matrix reported native/forced-overlay CPython PASS, default
MicroPython PASS, semantic parity PASS, and `MYP20|RESULT|CLOSURE_COMPLETE`.
The expanded Hub/Floor One/M3 probe passed at 816K in 3/3 runs. At 784K it
reached the expected memory-limit classification in 3/3 runs. An 800K result
was transitional and is not used as either frontier evidence or a product
memory limit. These heap values qualify this pinned Windows probe only.

The M3 probe adds these assertions after the existing M2 route:

1. Navigate through Hub > Character > Skills and select Azhvielle explicitly.
2. Purchase one passive and one active advancement, then equip the active move
   in a normal-move slot.
3. Clone the game and verify the snapshot, purchased IDs, and equipped move
   survive the round trip.
4. Use the purchased Witchlight Bolt in a controlled battle against three
   Goblins and verify enemy HP decreases.
5. Confirm the combat proof does not mutate the campaign snapshot and the
   probe can return to the Hub state.

The terminal integration pass also exposed a missing terminal key mapping for
the existing Hub `Start Floor 1` and warning-screen `Set Out` actions. The
session state machine already supported both actions; the terminal now maps
them to `F` and `Y`, respectively, with a regression test covering display and
input translation. A terminal-driven session test now exercises exact-target
skill purchase/equip, save/load, and confirmed respec while checking loadout,
Growth Point, and signature-weapon preservation.

Local cumulative verification passed: **1,983 root tests**,
**65 web tests**, authored-content validation (5 enemies, 4 weapons, 4
Drifters, 10 encounters, 2 routes, 1 recruitment event), Python compileall, a
**156-file browser build**, and the full Playwright browser smoke. The smoke
passed the advancement purchase/equip/save/reload journey, actual advancement
move use, respec persistence, existing weapon save/reload, Floor One clear and
replay/extraction, and the full route.

The exact-commit hosted qualification passed on `703502a5aeff74ea83f8cde091629368da18826d`
([Actions run 42083678861](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/42083678861)). The `Tests` job passed 1,983 root tests and 65 web tests, content validation, compileall, a 156-file browser build, and the complete Chromium smoke. The smoke included advancement purchase/equip/save/reload, actual advancement-move use, respec save/reload, Floor One, weapon persistence, and full-route markers. The `Profile Service (PostgreSQL)` job passed all 37 service tests, migrations from zero, and Alembic model parity (`No new upgrade operations detected`).

The local Docker engine was inaccessible, so PostgreSQL/migration evidence is hosted rather than local. The pinned MicroPython matrix was run locally against the Gate 5 implementation: 816K stable pass 3/3 and 784K expected memory limit 3/3. The hosted workflow does not run the pinned MicroPython binary; keep that distinction explicit. Gate 5 cumulative qualification is complete, and M3 is sealed on `dungeon`.

## M4 Floor II Pinned Runtime Qualification (2026-11-06)

This qualification extends the M3 Gate 5 probe through the Floor II loop on
`dungeon`. The implementation is committed as
`f2f378563d96bf94e9dd37b57e9238665f32e2b1` (`M4A-6: qualify Floor II on
pinned MicroPython`). It includes a pinned-runtime compatibility fix for
permanent-discovery route-node lookup through the read-only catalog mapping.

The exact pinned Windows MicroPython v1.29.0 executable was re-identified:

- Size: 488,960 bytes
- SHA-256: `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`
- Runtime: MicroPython v1.29.0, `win32`

The extended route probe traverses Floor II battles, D3 recruitment, discovery
search/claim and save round-trip, Grade-II material checks, boss settlement,
and teardown. The runtime matrix passed native CPython, forced-overlay CPython,
default MicroPython, and semantic parity. Heap confirmation reported:

- 1024K: stable full-probe pass, 3/3.
- 944K: expected memory-limit classification, 3/3.

Intermediate heap points were variable and are not represented as a stable
frontier. These values qualify this exact pinned Windows probe, not a product
memory ceiling or a claim about other platforms. A diagnostic heap map at 816K
showed only 496 bytes free and a largest free block of 8 blocks when a 136-byte
allocation was requested; this is diagnostic evidence, not a formal matrix
point.

Local cumulative verification passed: **2,102 root tests**, **66 web tests**,
content validation, compileall, the **161-file browser build**, and the full
Playwright smoke including `M4_BROWSER|FLOOR_TWO_BOSS_CLEAR|PASS`. The local
browser smoke used the installed Chrome executable. The hosted exact-SHA
qualification passed in [Actions run 42305392988](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/42305392988):
2,102 root tests, 66 web tests, 39 PostgreSQL tests, content validation,
compile, browser build/smoke, migration-from-zero, and Alembic parity all
passed. The hosted browser build also contained 161 files.

The preceding recovery corrections, including rejection of Return Talisman
while a committed boss victory awaits settlement, were independently hosted
green on exact SHA `a48903f2456adff075a00453fb43c79449a5e0c3` in
[Actions run 42296351933](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/42296351933).
M4A is qualified and closed; M5 is next, while M4B remains sequenced after M5.

## M4A Post-Review Correction (2026-11-06)

The exact pinned MicroPython v1.29.0 executable was rerun after bounding
Floor II event history and updating the D3 catch-up rule. The artifact matched
the recorded 488,960-byte SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.

The revised Floor II probe passed native CPython, forced-overlay CPython,
default MicroPython, and semantic parity. Heap confirmation reported 1024K
stable pass 3/3 and the expected 944K memory-limit classification 3/3. The
probe also verified that pending boss reward/drop evidence exists before
settlement and that completed Floor II state has no retained per-run event
history.

Correction commit `a0aaa53d0a31d6d09c95bade188a5e76a3b822ba` passed the exact-SHA
hosted workflow in [Actions run 42320829998](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/42320829998):
2,106 root tests, 66 web tests, the 161-file browser build and full Floor II
smoke, 39 PostgreSQL tests, migration-from-zero, and Alembic parity. The
pinned MicroPython matrix was run locally; it is not part of hosted CI.

## M5 Post-Review Correction (2026-11-07)

Correction SHA `9c7ca7a0a729a317bd802f0f471c4248d82691b6` fixes generated armor
reward evidence after safe Rest changes the owned instance from unsecured to
secured. The persisted generation event remains immutable and records its
original unsecured state; save validation and event replay compare all
generation fields while allowing the live security state to advance. A real
Floor II session regression covers generation, five victories, Rest recovery,
save/reload, replay without RNG use, continuing to another encounter, and
persisting its victory.

The exact-SHA hosted workflow passed in
[Actions run 42410870669](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/42410870669):
2,226 root tests, 70 web tests, content validation, compile, the 170-file
browser build and full smoke, 45 PostgreSQL tests, migration-from-zero, and
Alembic model parity. The local root and web suites, content validation,
compile, and browser build also passed. Local Playwright could not launch
because the bundled Chromium was absent and system Edge could not start under
the sandbox.

At the time this correction was recorded, the documented executable lookup
resolved through a sandbox-specific `%LOCALAPPDATA%` path, so the pinned matrix
was not rerun or substituted. The qualification was later completed on the
review-fix code SHA, as recorded below.

Scope clarification: `RunEventService.resolve_armor_reward` is exercised by
service tests and a controlled browser save fixture, but ordinary Floor II
battle victories do not call it and no live route armor source is authored.
The existing armor generation, ownership, and persistence systems therefore
do not imply that the player currently receives procedural armor from normal
Floor II encounters. Live source placement is deferred.

## M5 Review-Fix Qualification (2026-11-08)

Code SHA `f9bf1ae1af34d0d0402553db60d1391c62f8a826` contains the M5 review
fixes for safe-Rest benched-Drifter equipment access, Floor I saveable-Rest
equipment boundaries, Floor II map progress, and additive display of repeated
equipment bonuses. The exact pinned MicroPython executable was found at
`C:\Users\User\AppData\Local\DungeonDrifters\micropython\v1.29.0\source\ports\windows\build-standard\micropython.exe`;
it is 488,960 bytes with SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA` and
reports MicroPython v1.29.0 on `win32`.

The cumulative matrix used CPython 3.12.14 for the native and forced-overlay
legs and the exact pinned executable for the MicroPython leg. All three
completed the M1-M5 probe, semantic parity passed, 1152K was stable 3/3, and
1024K produced the expected memory-limit classification 3/3. Final marker:
`MYP20|RESULT|CLOSURE_COMPLETE`.

The exact-SHA hosted workflow passed in
[Actions run 42453945121](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/42453945121):
2,233 root tests, 71 web tests, 45 PostgreSQL service tests, content
validation, compile, the 170-file browser build and full M1-M5 browser smoke,
migration-from-zero, and Alembic parity. M5 is sealed on this code SHA. Live
Floor II armor-drop placement remains deferred as specified in the M5 plan.

## M4 Floor II/III Party Revision (2026-11-09)

The approved revision adds a scripted D3/D4 helper choice at the Floor II
pre-boss Rest, uses the selected temporary helper only in the three-member
Floor II boss, awards Floor II secured XP only to the regular active pair, and
offers independent Level 1 Hub recruitment for D3/D4 at 65 gold each. The
runtime/disk schema is 21/22. The helper choice, boss composition, recruitment,
and pair-only XP are exercised by the extended route probe.

The pinned MicroPython v1.29.0 Windows executable was re-identified at
488,960 bytes with SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.
Native and forced-overlay CPython, default MicroPython, and semantic parity
passed. Heap qualification reported 1152K stable pass 3/3 and the expected
1024K memory-limit classification 3/3. Final marker:
`MYP20|RESULT|CLOSURE_COMPLETE`.

This was local MicroPython evidence from the worktree committed as
`0aa4ecd5c15013af9c1456db8a53ada50e58357b`; the exact-SHA hosted workflow
passed in [Actions run 42704099577](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/42704099577).
Hosted CI does not execute the pinned MicroPython binary.

## M4A Recruitment And Helper Review Closure (2026-11-09)

The follow-up review corrections gate permanent D3/D4 Hub recruitment until
Floor II is cleared, require the temporary helper choice at the pre-boss Rest,
and block a Floor II replay at the Hub when both D3 and D4 are already the
active pair. The replay restriction does not affect D3+D4 pair selection for
other content. Implementation is in
`10363110a8bf226a88dc871c70880f94f7727c19`; commit
`14286ecf63c8d7f4662271f7e0bc20e1399c1afc` updates the browser smoke to assert
no recruitment after early extraction and independent D3/D4 recruitment after
the Floor II boss clear.

The exact corrected SHA passed hosted qualification in
[Actions run 42721683794](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/42721683794):
2,244 root tests, 72 web tests, and 47 PostgreSQL tests passed. Authored-content
validation, compile, the 172-file browser build, the full browser smoke,
migration-from-zero, and Alembic parity passed. The smoke confirmed the helper
save/reload path, early-extraction recruitment gate, Floor II boss clear, and
both post-clear Hub recruitment choices.

The pinned MicroPython v1.29.0 executable was rerun against this corrected
source tree. The 488,960-byte executable matched SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`. Native
and forced-overlay CPython (3.14.6), default MicroPython, and semantic parity
passed. Heap qualification reported 1152K stable pass 3/3 and the expected
1024K memory-limit classification 3/3. Final marker:
`MYP20|RESULT|CLOSURE_COMPLETE`.

## M4B Floor III Local Qualification (2026-11-10)

The current M4B worktree implements the bounded Floor III route, authored Tier 2
enemy and Grade III material content, the four-permanent-Drifter boss, pair-only
pre-boss reward attribution, four-way boss XP followed by individual Intuition
bonuses, and once-only clear settlement. The ordinary encounters remain
two-member battles. Terminal and browser journeys cover the route, Rest
save/reload, full-party boss, clear settlement, and Hub save/reload.

Local verification on Python 3.14.6:

```text
Root pytest                 2,277 passed
Web pytest                     72 passed
PostgreSQL service tests       49 passed
Authored content validation   PASS
Python compileall             PASS
Browser build                 174 files
Migrations from zero           PASS
Alembic model parity           PASS
```

The M1-M5 and Floor III built-browser smoke passed in the earlier local
worktree run. A fresh retry during this verification could not launch because
the configured Playwright Chromium executable is absent; it stopped before
browser assertions. Hosted browser qualification is therefore still required
on the accepted M4B commit.

The exact pinned MicroPython v1.29.0 Windows executable was used for the
extended Floor III route probe and cumulative runtime matrix. Native CPython,
forced-overlay CPython, pinned MicroPython, and semantic parity passed;
1152K was stable 3/3 and 1024K produced the expected memory-limit result 3/3.
Final marker: `MYP20|RESULT|CLOSURE_COMPLETE`.

This evidence was collected from the local worktree before the M4B commit;
the exact-SHA hosted result is recorded in the following section.

## M4B Exact-SHA Hosted Qualification (2026-11-10)

M4B implementation commit `470fd2fe7c62bdfa3ea0560dfacae699eff857d3`
passed the exact-SHA hosted workflow in
[Actions run 42765161916](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/42765161916).
Both hosted jobs passed:

```text
Root pytest                 2,277 passed
Web pytest                     72 passed
PostgreSQL service tests       49 passed
Authored content validation   PASS
Compile                        PASS
Browser build                 174 files
Full browser smoke            PASS
Migration from zero           PASS
Alembic model parity          PASS
```

The browser smoke completed the Floor III ordinary-pair journey, Rest
save/reload, four-permanent-Drifter boss, clear settlement, and Hub
save/reload. Combined with the local pinned MicroPython matrix recorded above,
M4B Gate 5 is complete and M4 is closed. Hosted CI does not execute the pinned
MicroPython binary.

## M6 Expeditions Local Qualification (2026-11-10)

The M6 worktree extends the cumulative runtime probe through energy regeneration,
assignment launch and timer resolution, expedition settlement and claim, save
reconstruction, and ordinary dungeon play without energy. The exact pinned
Windows MicroPython v1.29.0 executable was used: 488,960 bytes, SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.

```text
CPython 3.14.6 native              PASS
CPython 3.14.6 forced overlay      PASS
MicroPython v1.29.0 default        PASS
MicroPython semantic parity        PASS
1152K heap stability               PASS, 3/3
1024K expected memory limit        PASS, 3/3
Final marker                       MYP20|RESULT|CLOSURE_COMPLETE
```

The first full-matrix invocation classified 1152K stability as 2/3. Three
immediate detailed 1152K runs and the subsequent complete matrix passed 3/3
at both heap boundaries. The anomaly did not reproduce; its cause is unknown.

The full local M6 checks also passed: 2,319 root tests, 74 web tests,
authored-content validation, compileall, a 176-file browser build, and the full
browser smoke. The browser smoke included the cumulative M1-M6 journeys. These
results were collected locally before push and are separate from the exact-SHA
hosted evidence recorded below.

The local Docker engine was unreachable during this run, so PostgreSQL profile
service tests, migration-from-zero, and Alembic parity were qualified by the
hosted exact-SHA workflow instead. Implementation SHA
`89f012b7adf3fa48616c5e5aacd8d9052cd57001` passed both jobs in
[Actions run 42939284112](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/42939284112):
2,319 root tests, 74 web tests, 49 PostgreSQL tests, authored-content
validation, compile, the 176-file browser build, full browser smoke, migration
from zero, and Alembic model parity (`No new upgrade operations detected`).
The smoke passed both M6 markers for once-only report claim and passive
assignment launch/reload/status. Hosted CI does not execute the pinned
MicroPython binary. Keep the local runtime and hosted service evidence distinct;
together they complete M6 qualification.

## M6.5 Runtime Qualification (2026-11-15)

The cumulative M6.5 profession probe exercises Alchemy craft/save
reconstruction plus Enchanter discovery, application, and persistence. The
exact pinned Windows executable was found in the Codex package cache:

`C:\Users\User\AppData\Local\Packages\OpenAI.Codex_2p2nqsd0c76g0\LocalCache\Local\DungeonDrifters\micropython\v1.29.0\source\ports\windows\build-standard\micropython.exe`

It is MicroPython v1.29.0 for win32, 488,960 bytes, SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`. The
current runtime qualification matrix passed with CPython native and forced
overlay, then the exact pinned executable at 1280K (stable pass 3/3). At 1152K
the full cumulative probe consistently reaches the expected memory-limit
classification (3/3). An exploratory sweep reported 1224K as passing, but a
subsequent full-matrix confirmation classified all three 1224K attempts as
memory limits; that point is treated as transitional and is not claimed stable.
The active qualification profile remains the conservative 1280K stable / 1152K
memory-limit pair. Earlier 1152K-stable M4/M5 results remain historical evidence
for those earlier trees. These heap values qualify this Windows probe contract,
not a hardware-wide MicroPython compatibility or product memory-budget claim.

The earlier alternate-build diagnostic (486,912 bytes, SHA-256
`E90AFC976ED7CB2EE530BE7F5D8C769C1F3B562DF4DDB04A6C589177ED912EFE`) is
superseded and is not counted as pinned evidence. The updated runtime tooling
was hosted-qualified on exact implementation SHA
`92b2968e2acf2ba6d4f188ccd2c362fff33059ce` in [Actions run
43737762509](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/43737762509).
Both hosted jobs passed, including the cumulative Tests job and the PostgreSQL,
migration-from-zero, and Alembic parity job.

## M8.1 Region Progression Qualification (2026-11-23)

The M8.1 implementation is committed on `dungeon` as
`9ef0e6fd05da8a57602372d8b431c1a27b3bb36a`. The pinned matrix was rerun at
that committed source tree with the recorded MicroPython v1.29.0 Windows
executable: 488,960 bytes, SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.

```text
CPython 3.14.6 native              PASS
CPython 3.14.6 forced overlay      PASS
MicroPython 1.29.0 default         PASS
MicroPython semantic parity        PASS
1280K heap stability               PASS, 3/3
1152K expected memory limit        PASS, 3/3
Final marker                       MYP20|RESULT|CLOSURE_COMPLETE
```

The exact-SHA hosted workflow passed both jobs in [Actions run
45195824408](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/45195824408):
the complete Tests job and Profile Service (PostgreSQL), including authored
content validation, root/web tests, compile, browser build and Chromium smoke,
PostgreSQL integration, migration-from-zero, and Alembic model parity. Local
verification also passed 2,521 root tests, 93 web tests, 35 service tests
(16 database-only tests skipped because the local Docker engine was
unavailable), content validation, compileall, dataclass-manifest check, browser
build, full browser smoke, and the pinned matrix above. The browser smoke
includes `M8.1_BROWSER|REGION_PORTAL_FLOOR_I_RETURN_AND_BACKWARD_ACCESS|PASS`.
This records implementation and qualification evidence; independent review
remains pending before formal M8.1 package closure.

## M8.2 Gate B Pinned Probe Profile Calibration (2026-11-23)

The M8.2 Grade-II-IV catalog adds 48 authored component variants. On the
existing Windows MicroPython v1.29.0 executable (488,960 bytes; SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`), the
M8.1 profile's 1280K point was not stable on the M8.2 worktree: 2/3 full probe
runs passed and 1/3 reached `MemoryError` during the Floor III probe. The
recalibrated 1408K point passed 3/3; 1216K produced the expected memory-limit
classification 3/3. The M8.2 active probe profile at closure was 1408K stable /
1216K expected memory limit. CPython 3.14.6 native and forced-overlay modes, pinned
MicroPython v1.29.0, semantic parity, and both heap confirmations passed the
complete local matrix on this worktree. This profile qualifies this exact
Windows probe only; it is not a hardware-wide MicroPython compatibility claim
or a product memory budget. Exact-SHA hosted qualification remains pending.

## M8.8 Pinned Runtime Profile Recalibration (2026-11-26)

The M8.8 candidate was tested with the same pinned MicroPython v1.29.0
Windows executable recorded above (488,960 bytes; SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`). Native
CPython, forced-overlay CPython, default MicroPython, and semantic parity
passed. The prior 1408K stable point passed only 2/3 repeated runs; the third
run raised `MemoryError` while allocating 584 bytes during
`M4_FLOOR_THREE_PROBE`. At 1472K, all three runs passed. Their lowest-free /
peak-allocated byte pairs were `273264 / 1199504`, `273488 / 1199280`, and
`273520 / 1199248`. At 1216K, all three runs produced the expected
`MemoryError` while allocating 136 bytes during `SESSION_CONSTRUCTION`; the
lowest-free / peak-allocated pairs were `155232 / 1061408`, `155296 / 1061344`,
and `155296 / 1061344`.

The proposed M8.8 profile is therefore **1472K stable / 1216K expected memory
limit**. This is an explicit 64K stable-point increase for the M8.8 worktree;
the previously qualified M8.2/M8.7 1408K / 1216K results above remain
historical evidence and are not rewritten. These measurements qualify only
this exact Windows probe, not hardware-wide MicroPython compatibility or a
product memory budget.

### M8.8 Final-SHA Qualification (2026-11-27)

The owner approved the 1472K stable / 1216K expected-memory-limit profile.
The complete runtime matrix was rerun against implementation SHA
`742a47c9f748b6ee5fec468827f892d09cf7f1dc` using the exact pinned Windows
MicroPython v1.29.0 executable: 488,960 bytes, SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.
CPython 3.14.6 native, forced-overlay CPython, default MicroPython, and
semantic parity passed. The 1472K stable confirmation passed 3/3; 1216K
produced the expected memory-limit classification 3/3. Final marker:
`MYP20|RESULT|CLOSURE_COMPLETE`.

This is fresh qualification for the stated implementation SHA and probe
contract. It does not replace or rewrite the earlier M8.2/M8.7 profile
evidence, and it is not a hardware-wide compatibility claim or product memory
budget.

## R9-R12 Architectural Refinement Runtime Qualification (2026-11-29)

The R9-R12 implementation candidate is `95da00467c7d3b9bdb951b1959cc394841a1a660`.
The exact pinned Windows executable was reverified before this run:
MicroPython v1.29.0, 488,960 bytes, SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.

```text
CPython 3.12.14 native              PASS
CPython 3.12.14 forced overlay      PASS
MicroPython 1.29.0 default          PASS
MicroPython semantic parity         PASS
1472 KiB stable profile             PASS, 3/3
1216 KiB expected memory limit      PASS, 3/3
Final marker                       MYP20|RESULT|CLOSURE_COMPLETE
```

The exact heap configurations preserve the owner-approved M8.8 profile.
The 1472 KiB result is the stable point; 1216 KiB is expected to classify as
the memory limit. This qualification applies to the exact pinned executable
and probe contract only. It does not replace or rewrite the historical M8.2,
M8.7, or M8.8 evidence, establish a hardware-wide runtime ceiling, or define a
product memory budget. Hosted exact-SHA qualification is tracked separately.

## B1 Pinned Runtime Memory Investigation (2026-11-30)

The bounded B1 memory correction is commit
`259f100f151bca1dd3c9f68875f6147e64b0bbaa`, based on the qualified R0-R12
tree `0ca551a281d4a7a0f5d58908ffeb80227be9f3ad`. The exact pinned Windows
MicroPython v1.29.0 executable was independently verified before qualification:
488,960 bytes, SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.

Comparable stage snapshots show the memory cost of the expanded B1 catalog
and runtime state. Values are free heap / allocated bytes:

| Probe stage | R0-R12 baseline | B1 candidate | Difference in allocated bytes |
|---|---:|---:|---:|
| Catalog initialized | 1,087,664 / 385,104 | 985,264 / 487,504 | +102,400 |
| Session constructed | 330,112 / 1,142,656 | 195,696 / 1,277,072 | +134,416 |
| Floor II launch, before route action | 256,256 / 1,216,512 | 153,264 / 1,319,504 | +102,992 |
| Floor II launch, after route action | 251,568 / 1,221,200 | 148,176 / 1,324,592 | +103,392 |

The baseline used source files from exact commit `0ca551a`; it retains the
same earlier M8.8 profile. The table is a comparative diagnostic, not a claim
that B1 content was removed or that the current catalog can fit the baseline's
heap footprint. It shows the larger catalog's retained cost separately from
temporary validation churn.

Run-event validation was traced on the B1 candidate with temporary diagnostic
instrumentation, removed before commit. Historical encounter checks no longer
materialize temporary tuples, sets, or generator-derived copies. The
append-only path validates a new event without re-normalizing existing private
history. In a trace near 33 recorded events, post-collection free heap was
approximately 104,016 bytes (1,384,752 allocated); measured validator net
allocation after collection was approximately 64-160 bytes per call. These
are diagnostic values, not a separate official probe stage, and no matched
historical per-call baseline trace was retained.

The candidate's complete runtime matrix passed native CPython,
forced-overlay CPython, default MicroPython, and semantic parity. At the
unchanged 1472 KiB stable point, repeated pinned runs were intermittent: 2/3
passed and one failed from allocation pressure. Therefore the approved 1472
KiB stable gate is **not passed**. At 1488 KiB, the complete raw MicroPython
probe passed 3/3; at 1216 KiB, the expected `MemoryError` classification
passed 3/3. At the time of this initial investigation, 1488 KiB was only a
measured candidate and awaited owner approval. The owner subsequently approved
1488/1216 KiB; its final exact-SHA qualification is recorded below. The
intermittent 1472 KiB result remains historical and is not represented as a
pass.

Exact-SHA hosted CI for `259f100f151bca1dd3c9f68875f6147e64b0bbaa` passed in
[Actions run 46511640593](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46511640593):
2,869 root tests, 99 web tests, 57 profile-service tests, content validation,
compile, browser build, full cumulative browser smoke, PostgreSQL integration,
migration-from-zero, and Alembic parity. Hosted CI does not execute the pinned
MicroPython binary. This remains separate from the local memory qualification
above. The historical B0 reference and all earlier timestamped probe results
remain unchanged.

### Owner-Approved B1 Profile Qualification (2026-11-30)

The owner approved the measured 1488 KiB stable point while retaining the
1216 KiB expected memory-limit point. The profile and qualification-matrix
update is commit `0ec9ac9dd971a8c8d9905073c544ecb7cdfb5ebf`. Before running the
matrix, the exact pinned executable was reverified as MicroPython v1.29.0 on
Windows, 488,960 bytes, SHA-256
`6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.

```text
CPython 3.12.14 native              PASS
CPython 3.12.14 forced overlay      PASS
MicroPython v1.29.0 at 1488K        PASS
MicroPython semantic parity         PASS
1488 KiB stable profile             PASS, 3/3
1216 KiB expected memory limit      PASS, 3/3
Final marker                       MYP20|RESULT|CLOSURE_COMPLETE
```

Exact-SHA hosted CI for `0ec9ac9dd971a8c8d9905073c544ecb7cdfb5ebf` passed in
[Actions run 46560722663](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46560722663):
2,870 root tests, 99 web tests, 57 profile-service tests, content validation,
compile, browser build, full cumulative browser smoke, PostgreSQL integration,
migration-from-zero, and Alembic parity. Hosted CI does not execute the pinned
MicroPython binary; the matrix above was run locally against the same exact
implementation SHA.

The 1472 KiB 2/3 result remains historical evidence and is not presented as a
pass. The owner-approved active profile is now 1488 KiB stable / 1216 KiB
expected memory limit. B1's implementation and qualification are complete;
independent review and formal sealing remain pending. The historical B0
reference and all earlier timestamped probe records remain unchanged.

## B2.3G Localized Combat Configuration Runtime Qualification (2026-12-04)

The B2.3G candidate was qualified with the exact pinned Windows executable at:

`C:\Users\User\AppData\Local\Packages\OpenAI.Codex_2p2nqsd0c76g0\LocalCache\Local\DungeonDrifters\micropython\v1.29.0\source\ports\windows\build-standard\micropython.exe`

Identity was verified before the run: MicroPython v1.29.0, 488,960 bytes,
SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.
The different `enum_980` build was not substituted. This probe exercises the
new battle-local damage configuration, disabled Momentum behavior, direct and
status damage resolution, and an unconfigured subsequent canonical Battle.

```text
CPython 3.14.6 native              PASS
CPython 3.14.6 forced overlay      PASS
MicroPython 1.29.0                 PASS
Semantic parity                    PASS
1488 KiB stable profile            PASS, 3/3
1216 KiB expected memory limit     PASS, 3/3
Final marker                       MYP20|RESULT|CLOSURE_COMPLETE
```

The approved heap profiles were unchanged. Qualification applies to this exact
executable and probe contract; it does not replace prior M8/B1 history or make
a hardware-wide memory claim. The B2.3G implementation SHA
`0508a2edf886be96f3714a4cb8a30e16837914a5` passed exact-SHA hosted
qualification in [Actions run 47349839713](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47349839713).
The separate [rolling export run 47349839714](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47349839714)
also passed.

## O6 Portable Runtime Stabilization and O7 Qualification (2026-12-09)

O6 was compared with the qualified O5 implementation `8df56acde0e62bd04b139dbe102332dccea23ab2` using the same pinned MicroPython v1.29.0 executable, probe, 1488/1216 KiB profiles and local runtime environment. The executable was verified as 488,960 bytes with SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.

O5 passed the 1488 KiB profile 3/3, with recorded lowest-free-heap observations ranging from 96,848 to 98,224 bytes. The initial O6 implementation candidate `f305d09` failed 2/3 at the 1488 KiB profile. Its first failure was `MemoryError` at `M4B_PRE_BOSS_REST` while allocating 584 bytes; available free heap was approximately 127,200 bytes and allocated heap was 1,361,568 bytes. Supplemental probing also identified pressure during `M6_PASSIVE_TRAINING_LIFECYCLE`. These were runtime memory-pressure failures, not a host environment or executable mismatch.

O6 added eager Hub/workflow and vendor/progression imports to session and presenter paths used by route-only journeys. It also instantiated equipment workflow state when merely selecting the party target. Commit `d99af761a949aa640835e5f814102c78bf95dbdc` moved those workflow/service imports and instances behind their relevant operations and deferred Hub view construction until Hub screens require it. The change retained the same service validation and transaction ownership. An intermediate diagnostic after primary import deferrals but before the final helper-import deferrals recorded lowest-free-heap observations of 101,904, 103,632 and 103,248 bytes. These intermediate values are not final-candidate measurements.

The formal O6 matrix on `d99af761a949aa640835e5f814102c78bf95dbdc` passed native and forced-overlay CPython, pinned MicroPython, semantic parity, 1488 KiB stable 3/3 and 1216 KiB expected memory limit 3/3. The formal matrix did not capture per-run free-heap measurements. Hosted Tests/Profile Service qualification passed in [run 48429854293](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48429854293); rolling export passed in [run 48429854303](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48429854303).

The O7 runtime tree was then qualified with the same pinned executable and profile. Exact executable identity was rechecked before the matrix; the alternate `enum_980` binary (486,912 bytes, SHA-256 `E90AFC976ED7CB2EE530BE7F5D8C769C1F3B562DF4DDB04A6C589177ED912EFE`) was not used.

```text
CPython 3.14.6 native              PASS
CPython 3.14.6 forced overlay      PASS
MicroPython v1.29.0 at 1488K       PASS
MicroPython semantic parity        PASS
1488 KiB stable profile            PASS, 3/3
1216 KiB expected memory limit     PASS, 3/3
Final marker                       MYP20|RESULT|CLOSURE_COMPLETE
```

This O7 run did not collect per-run free-heap telemetry. It qualifies the tested runtime tree and unchanged profile, not an unmeasured heap delta or hardware-wide memory claim. Exact-SHA hosted qualification remains associated with the pushed O7 candidate.

## O8 Portable Runtime Qualification (2026-12-09)

The O8 runtime changes were qualified with the pinned Windows MicroPython v1.29.0 executable. Before running the matrix, the executable was verified at 488,960 bytes with SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.

```text
CPython 3.14.6 native              PASS
CPython 3.14.6 forced overlay      PASS
MicroPython v1.29.0 at 1488K       PASS
MicroPython semantic parity        PASS
1488 KiB stable profile            PASS, 3/3
1216 KiB expected memory limit     PASS, 3/3
Final marker                       MYP20|RESULT|CLOSURE_COMPLETE
```

The O8 matrix did not capture per-run heap telemetry. These results qualify the tested O8 runtime tree against the existing profile; they do not claim a measured heap delta or hardware-wide memory behavior. The thresholds and qualification contract were unchanged.

## O9 Integrated Qualification (2026-12-09)

The O9 qualification record changes documentation only; its runtime source is unchanged from O8 implementation `dcc58a489a2b5daebf8b529ab26883ed71f2eb8c`. Before qualification, the pinned executable was independently verified at the required path with the expected version, byte size and digest:

```text
Path: C:\Users\User\AppData\Local\Packages\OpenAI.Codex_2p2nqsd0c76g0\LocalCache\Local\DungeonDrifters\micropython\v1.29.0\source\ports\windows\build-standard\micropython.exe
MicroPython: v1.29.0
Size: 488,960 bytes
SHA-256: 6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA
```

Two complete qualification-matrix runs were launched by the repository virtual environment's CPython 3.14.6 against the exact pinned executable. Both runs passed:

```text
CPython 3.14.6 native              PASS
CPython 3.14.6 forced overlay      PASS
MicroPython v1.29.0 at 1488K       PASS
MicroPython semantic parity        PASS
1488 KiB stable profile            PASS, 3/3
1216 KiB expected memory limit     PASS, 3/3
Final marker                       MYP20|RESULT|CLOSURE_COMPLETE
```

One preliminary matrix invocation launched with the bundled workspace Python, rather than the repository virtual environment, reported a `MemoryError` in the M6 passive-training snapshot path while converting Hub economy state: allocation request 472 bytes, reported free heap 130,576 bytes and allocated heap 1,358,192 bytes. This invocation is preserved as a diagnostic and is not counted as a pass. No runtime code or heap threshold was changed. The two complete virtual-environment matrix runs above are the recorded O9 qualification; full per-run heap telemetry was not collected.

The O9 candidate `6d78dbc4eb60f9f3af6bf6977eca7ffed170f294` passed exact-SHA hosted qualification: Tests/Profile Service [48470621123](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48470621123) passed 3,198 root tests, 102 web tests, cumulative browser smoke and 57 profile-service tests, including PostgreSQL integration, migration-from-zero and Alembic parity. Rolling engine export [48470621335](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48470621335) passed.
