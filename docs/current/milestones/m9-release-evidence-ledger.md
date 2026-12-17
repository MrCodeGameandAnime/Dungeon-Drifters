# M9 V1.0 Release Evidence Ledger

**Scope:** V1.0 release reconciliation and qualification. The owner-approved release boundary is recorded in [M9](m9-release-qualification.md).

**Status:** Gate 5 complete; M9 CLOSED AND SEALED for the V1.0 source release.
The `v1.0` tag identifies the sealed `dungeon` commit, not the head of
`master`. The release is published only when the GitHub release exists.

**Qualified implementation:** `dedfc1f7cc54130fbb77ca8d8819eb9c77fc4bb6` passed
[hosted Tests, Graphics and Profile Service](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49886209666)
and [rolling export](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49886209320).
The release documentation and showcase at `c7b7b46c9e41828065bdccdb00c55464bff1eb59`
do not change the runtime. The seal adds this record, public version labels
and the qualification-service registry correction below. The tagged SHA's
hosted run is recorded in the release notes.

The original integrated candidate `a71ca717d015c4d174dacf265592a3cdcb54c53c`,
baseline `4ac3337d487c2c23240f6a659fe54eb432928af1`, graphical source
`ccda6562f387fe4f04378486877c4ad8c9055487`, Issue #38 correction
`152f2719581ef9020e087c3e9e32a53e9ec0a97f` and hosted results on
`75e9e3fca56cad148b8ed03729e043ae61421226` remain historical evidence for
their respective revisions.

### Gate 5 disposition

- Exact implementation qualification: 3,226 root, 114 web and 57 service tests;
  content validation, compilation, browser build, cumulative Playwright,
  Graphics, PostgreSQL, migration from zero, Alembic parity and export passed.
- The pinned local matrix passed native and forced-overlay CPython, semantic
  parity, 1488 KiB stable 3/3 and 1216 KiB expected limit 3/3, with fixed
  additional 6/6 batches. The probe-only correction preserves production
  persistence and heap thresholds. Earlier failures and maps are retained below.
- Review found no additional production behavior change in the release
  documentation or version labels. `git diff --check`, generated content
  catalog and dataclass manifest checks passed. A local browser build produced
  192 files, 261.77 MiB uncompressed; the builder packages referenced assets,
  not the development test tree.
- The initial [documentation-only run](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49901026306)
  passed Tests and Graphics but failed before service tests when the runner
  could not pull PostgreSQL. The sealed commit requires its own green run.
- The first seal attempt `886aac9167009dc2b57bafdb19a21ab9168f22c2`
  passed Tests and Graphics, but [run 49904865195](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49904865195)
  and two service retries failed at Docker Hub authentication before any
  PostgreSQL tests ran. The service now uses the public mirror of the same
  official `postgres:17-alpine` image, pinned to OCI index digest
  `sha256:af0fdbc877fc571fd90e131fc083cd84b6ab35e2123a34192592c016cffb8428`.
  Both registries returned this digest. Test and migration commands are unchanged.
- The owner requested a tag on `dungeon` only. No merge to `master` or new
  Pages deployment is part of this seal. The last verified deployed revision
  remains `9b81eb50170195542836c43dcf9f27ed84ba1480`; its rollback reference
  is preserved. Do not treat it as deployment of the tagged source.

### Integrated Candidate Evidence — 2026-12-16

- [Tests, Graphics and Profile Service](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49839111149) passed on `a71ca717d015c4d174dacf265592a3cdcb54c53c`: 3,226 root, 114 web and 57 profile-service tests; content validation, compilation, browser build, cumulative Playwright smoke, PostgreSQL integration, migration from zero and Alembic parity. [Rolling export](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49839111357) passed on the same SHA.
- The accepted [G4 report](../../old/graphics/g4-approach-qualification.md) supplies four staged authentic journeys plus one uninterrupted Branoc journey, 40 battles, three Rest locations, save/continue and first Hub arrival. These are historical campaign proofs, not five newly run campaigns. The integrated Graphics job additionally passed the production entry, Classic, standalone Rest/Continue, fallback, viewport and touch checks.
- [Environmental consolidation](../../old/graphics/m9-environment-consolidation.md) retained 22 definitions and 10 shared animation sheets; active files fell from 120 to 71, saving 54.54 MiB (39.9%). The integrated builder resolves the manifest and packages the referenced Surface assets. Responsive source `6b9a57aba94a038f9ddde22d4d127b8206cec6ea` passed [CI 49818536294](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49818536294); the integrated candidate also passed the viewport matrix and fullscreen checks.
- #38 and #47 are closed. [#49](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/49) was closed after `M9|ISSUE49|VISIBLE_AND_TOUCH_ACTIVATABLE|PASS`: a controlled full-Super Python fixture verified complete visible bounds, hit testing and touch activation at 844x390, 667x375 and 960x432 without page scrolling. #35 is nonblocking; #36, #39 and #40 remain deferred or nonblocking.
- **Gate 4 blocked:** the pinned runtime matrix passed native CPython 3.14.6, forced-overlay CPython, MicroPython 1.29.0 and semantic parity, then returned `MYP20|HEAP|1488K|PRESSURE_REGRESSION|2/3` (exit 1). The matrix stopped before 1216 KiB. A separate fixed diagnostic batch produced 1488 KiB: MemoryError, MemoryError, PASS (1/3), and 1216 KiB: expected MemoryError 3/3. No failed run is counted as a pass.
- The pinned executable is 488,960 bytes, SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`. The two diagnostic 1488 KiB failures last reported `M65_PROFESSION_PROBE` and `M4B_FLOOR_THREE_PROBE`, both allocating 584 bytes; lowest sampled free values were 98,160 and 97,984 bytes. The successful run sampled 97,296 bytes free at its lowest. All 1216 KiB runs stopped at `BATTLE_CONSTRUCTION` allocating 3,112 bytes. These are sampled values, not a heap map at failure.
- The matrix command was `python -u tools/runtime_qualification_matrix.py --python <CPython> --micropython <pinned-executable>` from `root/`; the diagnostic used `micropython_heap_sweep.run_probe` three times at each unchanged heap. Native/overlay/MicroPython and `MYP20|SEMANTIC_PARITY|PASS` preceded the stable-gate failure.
- At the historical base stage, no Python gameplay or probe changes were made for this qualification. The 1488 KiB instability was also observed at `6b6d9a8` (2/3 and a separate 1/3 diagnostic batch). The cause was not yet established at that point; the later probe investigation resolved it.
- Historical #38 qualification at `152f2719581ef9020e087c3e9e32a53e9ec0a97f` passed 1488 KiB 3/3 and 1216 KiB 3/3 after earlier failed attempts, including a 584-byte M6.5 allocation failure and a failed default probe at `4ac3337`. Successful spot runs measured peak allocation of 1,414,000 bytes on that baseline and 1,390,576 bytes on the correction. These are not fresh measurements of the integrated candidate.

Two further fixed raw-output diagnostic batches were taken to retain the probe's pre-log heap maps. The isolated temporary batch recorded 1488 KiB 0/3 and 1216 KiB expected-limit 3/3; its temporary files were not accessible in subsequent sessions. The retained local batch recorded 1488 KiB 1/3 and 1216 KiB expected-limit 3/3. Neither batch replaces the failed prescribed matrix. Raw files are local, ignored test artifacts under `root/tests_graphics/artifacts/m9-runtime-a71ca717-20261216-124641/`:

| File | SHA-256 |
| --- | --- |
| `heap-1488-1.log` | `D340E66C5D6584D30F1DEAB756BB9B207607CC11853CC8FFBA1F8B3A48FB420D` |
| `heap-1488-2.log` | `40D409D69E5DA03DBD711F24F9A88048B019C13E309D91713826C26AA67DF327` |
| `heap-1488-3.log` | `0A0A84814A6646BE81C52C442A15EE3796AE32F7339AC82FB47BCE93C12790` |
| `heap-1216-1.log` | `E39ABFF2BBDC52CC74D7897492E5E3FAE7B3CD4410D9D78AADAE1247649CBA08` |
| `heap-1216-2.log` | `ED8091F65A26DA2DBF10966F97278CA434A16C1D62730067BB04B49552F113B3` |
| `heap-1216-3.log` | `B657C2B36E712F0CCB710A4E42467F73E1820AC7DE239AF0BA57B1A3CDB7DCB4` |

The retained 1488 KiB failures last reported `M65_PROFESSION_PROBE` and `M4_FLOOR_THREE_PROBE`, each requesting 584 bytes. The third run completed. All retained 1216 KiB runs failed as expected at `BATTLE_CONSTRUCTION` requesting 3,112 bytes. The probe calls `micropython.mem_info(1)` before formatting a MemoryError; the raw files include those maps.

### Pinned Runtime Allocation Investigation - 2026-12-16

- The O9 reference `2b0e7d4ae1030ad02db3fd904afd1cd1bc21f2e0` previously qualified at 1488 KiB 3/3 and 1216 KiB expected limit 3/3. The M9 base `a71ca717d015c4d174dacf265592a3cdcb54c53c` added presentation identities and optional opening-result capture; no save or damage rules changed. At matched short archive paths, both versions passed 1/3 at 1488 KiB and produced the expected limit 3/3 at 1216 KiB. These diagnostic paths differ from the canonical checkout, so their rates are not replacements for the accepted O9 result.
- At the matched paths, sampled free heap after catalog import was 988,432 bytes for O9 and 988,400 for M9; after session construction it was 213,440 to 213,856 versus 212,928. These are observations, not isolated attribution of every byte to the presentation changes.
- The original M9 failures were in `GameState.snapshot()` through `HubEconomyState.snapshot()` and `snapshot._to_plain_value()` at `value.copy()`, requesting 584 bytes. The first retained GC maps showed 93,568 and 96,336 total free bytes, but largest free runs of 36 and 30 GC blocks. The pinned 32-bit build uses 16-byte blocks, so these runs were 576 and 480 bytes; the 584-byte request needs 592 aligned bytes. Later outer-handler maps were captured after unwinding and are not the failure frontier.
- An isolated diagnostic copy identified the copied dictionary as `party.hub_economy['vendor_stock']['merchant']` with 63 entries. The instrumentation was removed. The failing allocation is a 73-slot, 584-byte dictionary table, not a request for all of the free heap. The probe also retained an unrelated completed session, a saved fallback object and, during Floor III Rest comparison, an original snapshot alongside a cloned game and a second snapshot. These are probe-only references; production snapshot and save code remain unchanged.
- The correction releases the completed smoke session, captures saved fallback objects only around the operations whose results are asserted, releases the finished route session after Floor III, and compares the Floor III clone snapshot after releasing the clone. The same full snapshot equality check and saved-fallback assertions remain. No gameplay, persistence, schema or heap threshold changed. Production saves can still require large contiguous allocations; the probe results do not prove that fragmentation cannot occur in a long-running production session.
- Intermediate attempts were not stable: the prescribed 1488 KiB results included 3/3 with 5/6 extra, 0/3 with 3/6 extra, and 2/3. The scalar-copy and ordering changes to production code were discarded. Earlier failures and diagnostic output are retained in the local ignored `root/tests_graphics/artifacts/m9-comparison-20261216.zip` and `m9-intermediate-20261216.zip`, verified by entry hash; neither archive is a published qualification artifact.

### Corrected Probe Qualification - 2026-12-16

The probe correction, subsequently committed at dedfc1f7cc54130fbb77ca8d8819eb9c77fc4bb6, on base `a71ca717d015c4d174dacf265592a3cdcb54c53c` passed the prescribed pinned matrix: native and forced-overlay CPython 3.14.6, MicroPython 1.29.0, semantic parity, 1488 KiB stable 3/3, and 1216 KiB expected limit 3/3. A separately predeclared six-run batch passed 1488 KiB 6/6 and returned the expected `BATTLE_CONSTRUCTION` 3,112-byte MemoryError at 1216 KiB 6/6. This is repeatability evidence, not a guarantee against fragmentation.

The pinned executable is 488,960 bytes, SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`. Root 3,226 and web 114 tests, content validation and compilation passed on the corrected working tree. The raw matrix, batch logs and test logs are retained locally in ignored `root/tests_graphics/artifacts/m9-roundtrip-20261216.zip`, SHA-256 `4EAE12FCFBD04E10197E7E2411B4E0FF25C96E9433CBF1B66BF040565731B0B9`; each archived entry was checked against its original hash. The correction was hosted-qualified at dedfc1f7cc54130fbb77ca8d8819eb9c77fc4bb6; earlier results remain associated with the base SHA.

### Production Entry Correction

The integrated `6b6d9a8479fea9ebf74717664dcbd5cc3aa6f04e` build still required `?graphics=approach`. The browser entry now defaults to the graphical Approach; `?graphics=classic` selects Classic, and the existing `approach`, `woodland` and `overworld=classic` selectors remain compatible. The title-screen link makes the alternative presentation discoverable. No Python runtime or save data changes are involved.

The targeted built-site check `root/tests_graphics/production_entry_smoke.mjs` passed locally in Chromium: desktop new game/combat/save/continue, Classic continuation, landscape touch/fullscreen, selector compatibility and unsupported-route Classic fallback. The cumulative Classic smoke explicitly selects Classic. This is historical entry-correction evidence, separate from the accepted G4 campaign evidence. This was an intermediate step before Gate 5.

The implementation at `401b6e600dcd0c8b571416831b922dc34f73be68` passed exact-SHA [Tests, Graphics and Profile Service](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49710371015), including cumulative browser smoke, PostgreSQL integration, migration-from-zero and Alembic parity. The [rolling export](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49710370974) also passed. [PR #52](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/pull/52#issuecomment-7758570286) merged at `9b81eb50170195542836c43dcf9f27ed84ba1480`; Pages deployment and live `/play/` verification passed on that revision. The documentation-only follow-up did not change the qualified browser or Python runtime.

The preceding local pinned-runtime matrix at integrated `6b6d9a8` passed native and forced-overlay CPython and semantic parity, but the 1488 KiB stable profile passed only 2/3. A separate diagnostic batch passed 1/3 at 1488 KiB and 3/3 at the 1216 KiB expected limit. The stable profile is therefore not qualified on that tree. This browser-only correction does not change the Python runtime; the later probe correction and final qualification are recorded above. Thresholds were unchanged.

## Disposition Key

- **Satisfied by accepted evidence:** The named revision proves the stated contract; re-use it unless the relevant implementation changes.
- **Final-candidate check:** The implementation exists, but the release candidate must repeat or extend proof at its exact revision.
- **Nonblocking known limitation:** Tracked and disclosed; it does not expand the approved release scope.
- **Deferred / out of scope:** Explicitly not a V1.0 requirement and not a release blocker.
- **Potential blocker:** A required release behavior still lacks evidence or has an open defect; resolve or obtain an explicit scope disposition before sealing.

## Requirement Ledger

| Requirement and acceptance criteria | Current implementation / owner | Existing qualification evidence and revision | Remaining gap and release disposition |
| --- | --- | --- | --- |
| **M9-01 V1.0 delivery path:** Ship the existing Pyodide browser distribution; do not introduce a native package. | Existing Pyodide browser distribution under `root/web/`; Python gameplay remains authoritative. | Integrated [CI 49839111149](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49839111149) passed built-site default and Classic launch checks. [PR #52](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/pull/52) verified the earlier deployed entry at `9b81eb5`. | **Candidate verified.** The source tag does not alter the earlier deployment. Native Android, desktop and console packages are deferred. |
| **M9-02 Graphical release slice:** A player can complete the graphical Dungeon Approach and arrive at the Hub; Hub graphics, Hub service screens and later graphical campaign coverage are excluded. Do not remove Hub gameplay, Classic, or the finite campaign. | Integrated graphical Approach on `a71ca717d015c4d174dacf265592a3cdcb54c53c`; Classic and Hub gameplay remain available. | [G4 qualification](../../old/graphics/g4-approach-qualification.md) records four staged authentic campaigns and one uninterrupted Branoc campaign. [Integrated CI](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49839111149) passed the graphical suite, including responsive and Rest checks. #47 and #49 are closed. | **Candidate verified.** Graphical Hub and later campaign presentation remain out of scope; M9 is sealed for the source release. |
| **M9-03 Finite campaign and existing functionality:** Preserve all accepted floors, routes, bosses, region progression, rewards, discoveries, story, expeditions and legal party choices. The release boundary limits graphical coverage, not engine or Classic campaign functionality. | Sealed M1-M8 campaign and content; Classic and Python-authoritative game operations. | [M8 closure](../../old/milestones/m8-region-content-loop.md) at `745ea4fd91f1affeb5ee2d7c6b11afc1ebfca747` and its [CI](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46138482393) retain the integrated campaign proof. [Candidate CI](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49839111149) passed cumulative regression and browser smoke. | **Satisfied by accepted campaign evidence and candidate regression.** No feature removal or campaign expansion. |
| **M9-04 Engine operations and combat contracts:** Preserve authoritative eligibility, stable battle/combatant identities, intent validation, ordered results, initiative and route-specific settlement/persistence. | O0-O9 operations architecture; shared Python engine. | [Operations Architecture Roadmap](../operations-architecture-roadmap.md) at `2b0e7d4ae1030ad02db3fd904afd1cd1bc21f2e0`; [candidate CI](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49839111149) passed root, web and browser regression. | **Candidate regression verified.** Issues #30, #33 and #34 remain in the baseline. No architecture changes are authorized absent a demonstrated blocker. |
| **M9-05 Party, roster and progression:** Retain all four Drifters, legal pairs, recruitment, advancement, rewards and full-party reunion behavior. | M1-M8 party/progression services and authored content. | M8.10 and [B2](../../old/milestones/b2-integrated-campaign-balance.md) preserve full-party and all-starter evidence, with accepted sampling limitations. [G4](../../old/graphics/g4-approach-qualification.md) proves all four starters reach the first Hub. [Candidate CI](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49839111149) passed. | **Satisfied by accepted evidence and candidate regression.** Universal success for every build or party is not required. |
| **M9-06 Save, reload, continuation and profile service:** Preserve local saves, historical migrations, remote profile validation, immutable history and atomic recovery. Prove a full reload/new runtime, not only a view refresh. | Existing save document, persistence coordinator, profile service and Pyodide storage boundary. | M8.10/O9 and G4 preserve migration and fresh-context continuation evidence. [Candidate CI](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49839111149) passed save/reload browser smoke, 57 service tests, PostgreSQL integration, migration from zero and Alembic parity. | **Candidate verified.** Recheck deployment continuation after an authorized production merge. |
| **M9-07 Classic and browser semantic parity:** Preserve the Classic interface and ensure graphical actions consume the same authoritative operations and outcomes. | Terminal, Classic browser and graphical adapters over the Python engine. | O0-O9 closure plus [candidate CI](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49839111149) passed cumulative browser and graphical suites, including Classic selection and fallback. | **Candidate verified.** Graphical Hub support is not implied. |
| **M9-08 Accepted balance and non-Crafting economy:** Preserve the B2-approved values. M9 may verify integrated non-Crafting economy behavior; only a demonstrated release defect blocks. No gameplay-value changes through qualification alone. | B2-accepted production configuration; no M9 tuning authorization. | Owner acceptance and closure in [B2 record](../../old/milestones/b2-integrated-campaign-balance.md); exact-SHA B2.4A hosted CI [47405657632](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47405657632). | Existing limitations on sampled strategies, party compositions and long-term economy are accepted. **Nonblocking absent a demonstrated defect.** Any correction requires separate approval. |
| **M9-09 Crafting functionality versus Crafting balance:** Keep the released crafting systems; do not alter Crafting XP, thresholds, roll bands or dismantling benefits under M9. | M6.5 and M8.2 crafting/equipment systems. | M6.5/M8.2 sealed records and current root/browser qualification. The [Crafting Progression Balance Review](../../future/crafting-progression-balance.md) preserves the measurement question. | Balance investigation is explicitly deferred as a separate initiative. **Deferred / out of scope**, not a V1.0 blocker. |
| **M9-10 Graphical environment and input:** Qualify desktop Chromium, landscape mobile-browser emulation, windowed/fullscreen, applicable keyboard/mouse/touch, and save/reload/continuation. State browser version and viewport; distinguish emulation from physical-device evidence. | Browser graphical Approach and existing browser shell. | [Candidate Graphics job](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49839111149) used Chrome for Testing 153.0.8010.12 (Playwright Chromium v1243). Responsive checks covered 1440x900, 1920x1080, 2560x1440, 3440x1440 and touch emulation at 844x390, 667x375 and 960x432. Fullscreen, keyboard, mouse and touch paths passed. | **Candidate verified.** G4 save/continue and candidate smoke cover reload. Emulation is not physical-device certification. |
| **M9-11 Approach presentation completeness and recovery:** Canonical scene/location identity must support normal transitions and standalone Rest/load states; required assets must render with an understandable fallback. | The browser uses authoritative route/node identity; the environment manifest supplies the integrated scene layers and Classic fallback remains available. | [Candidate CI](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49839111149) recorded `M9|ISSUE38|STANDALONE_RESTS_CONTINUE_RELOAD_AND_HUB|PASS` and `M9|ISSUE49|VISIBLE_AND_TOUCH_ACTIVATABLE|PASS`. All three Rest locations and first Hub arrival passed. | **Candidate verified.** #38, #47 and #49 are closed. #49 used a controlled full-Super fixture with touch hit testing; no gameplay or save schema changes were needed. |
| **M9-12 Static asset and missing-asset behavior:** Preserve approved M8 static visuals, accessibility descriptions, responsive behavior and fallbacks; do not introduce a new combat renderer or animation scope. | M8.9 static presentation metadata plus the authoritative environmental manifest and browser builder. | [Candidate CI](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49839111149) passed manifest/build contract tests and Graphics scene/fallback checks. [Consolidation](../../old/graphics/m9-environment-consolidation.md) records the asset reduction and retained layers. | **Candidate verified.** Later campaign graphical coverage remains out of scope. |
| **M9-13 Known browser startup and performance limits:** Do not claim robustness/performance beyond tested conditions; report known failures and timings accurately. | Existing browser shell, renderer loader and Approach scene loader. | G4 tracks [issue #39](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/39) (required renderer download failure leaves startup loading) and [issue #40](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/40) (cold Goblin Lord transfer/host allocation measurement). | The candidate's healthy-connection startup passed. **Nonblocking known limitations**; no new performance budget or physical-device requirement is authorized. |
| **M9-14 Optional gameplay/live-service extensions:** Do not add paid offers, daily rewards, cosmetics systems, seasonal/challenge modes, durability, injuries, or other unapproved extensions. | No V1.0 implementation is authorized. | Owner-approved M9 scope in [M9](m9-release-qualification.md). | **Deferred / out of scope.** No payment provider, paid entitlement, native distribution, or optional progression dependency. |
| **M9-15 Website/W1:** Preserve the existing route into the Pyodide game. W1 remains independent except for a specific release-access defect. | Existing site and Pyodide play route. | [Candidate CI](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49839111149) passed browser build and entry smoke. The [PR #52 deployment check](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/pull/52#issuecomment-7758570286) verified the public Play link at the earlier production revision. Historical website timings are not current evidence. | W1 remains **independent / nonblocking**. No new production deployment is claimed for the source tag. |
| **M9-16 Pinned runtime and platform qualification:** Preserve supported Python behavior and accepted MicroPython limits. | Shared Python runtime and docs/probe.md qualification contract. | The corrected probe at dedfc1f7cc54130fbb77ca8d8819eb9c77fc4bb6 passed native and forced-overlay CPython, pinned MicroPython and semantic parity; 1488 KiB stable 3/3 and 1216 KiB expected limit 3/3, plus fixed 6/6 batches. Earlier failures remain recorded above. | **Qualified.** Thresholds unchanged; no production save or gameplay changes in the correction. |
| **M9-17 Exact-SHA hosted qualification:** Root/web/content/compile/build/Playwright, Graphics, PostgreSQL, migrations and rolling export. | Qualified implementation dedfc1f7cc54130fbb77ca8d8819eb9c77fc4bb6; subsequent release changes are documentation, showcase images, website version labels and the qualification-service registry pin. | [CI 49886209666](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49886209666) and [export 49886209320](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49886209320) passed on the implementation. The v1.0 release notes identify the tagged commit's own hosted runs. | **Gate 5:** publish only after the tagged SHA's required jobs pass. |
| **M9-18 Release publication:** Version labels, player documentation, license, package contents, clean build and rollback reference. | Release documentation, browser builder and GitHub release. | README, changelog and public version labels reconciled. Local browser build passed (192 files, 261.77 MiB uncompressed); the builder packages referenced assets. [License](../../../LICENSE.md) retained. The previous deployment 9b81eb50170195542836c43dcf9f27ed84ba1480 remains the rollback reference. | **Source release authorized on dungeon.** The GitHub tag/release identifies the sealed source. No master merge or new Pages deployment is authorized by this release action. |

## Gate 5 Closure Summary

1. The accepted implementation passed the exact-SHA hosted and pinned-runtime
   checks recorded above. G4 and B2 proofs remain historical evidence for
   their named revisions.
2. The cumulative review found no additional release-blocking behavior changes.
   The final source tag is gated on its own green hosted jobs and export.
3. The owner approved sealing and tagging the dungeon source. Production
   deployment remains separate; master was not changed.

## Technical Review Disposition

Gates 0-5 are complete for the approved V1.0 source scope. M9 is CLOSED AND
SEALED. Failed diagnostic runs and the runner initialization failure above
remain part of the evidence; neither is counted as a pass.

The open automatic-opening result (#35), CI consolidation (#36), browser startup-recovery (#39) and cold-load measurement (#40) issues remain nonblocking or deferred under their existing dispositions. Physical-device qualification, Hub graphics, later graphical campaign coverage, Crafting balance, W1 improvements, native packaging and optional commercial/gameplay systems are not V1.0 requirements.
