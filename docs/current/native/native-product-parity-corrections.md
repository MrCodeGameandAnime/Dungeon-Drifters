# Native Product Parity: Corrective Evidence

The authored presentation remains the product candidate; the historical proof and resource experiments remain separate. This record supplements `native-product-parity.md` without replacing historical evidence.

## Findings

| Finding | Disposition and evidence |
| --- | --- |
| F1 | The opt-in `404 build windows android --authored` operation stages the Approach bundle and matching data, selects authored presentation with the proof and resource experiment off, and records artifact/configuration hashes. Build wrappers validate data before compilation; native startup rejects incompatible product data. Historical builds remain opt-in and unchanged by default. |
| F2 | Native staging uses Node 24 for formation extraction, including the legacy staging path. The shared prerequisite manifest checks the supported major version for the relevant native operations. Missing and mismatched Node cases are tested. See `native-product-build.md`. |
| F3 | `root/native/presentation/authored_clock.hpp` retains the existing boundary/rebase behavior. The authored-clock check uses the canonical Crestgrave Reaping bundle and checks cue order under normal and stalled clocks. A 3,000 ms authored sequence took 3,008 ms on the simulated 16 ms frame grid; a 750 ms isolated stall produced 3,758 ms, and repeated 120 ms stalls produced 4,208 ms. These are simulated elapsed times, not foreground rendering benchmarks. The paired boundary-query CPU measurements were sub-microsecond to low-microsecond on average on this host; individual maxima are not a latency guarantee. |
| F4 | `native-ui-ownership.md` describes generic drawing, focus, input, resource and product-screen responsibilities. The SDL smoke exercises keyboard, controller, wheel and modal focus paths as well as the generic focus helpers. |
| F5 | Windows packaged foreground interaction and representative moving sequences were verified as described below. The isolated API 35 emulator accepted the APK and emitted the authored marker, but System UI ANR dialogs prevented reliable Android interaction qualification. Physical Android remains open. |
| F6 | `native-product-build.md` records isolated and intended production Android identities, signing/version rules and save migration limits. No production signing credentials were created or changed. A fresh install with the isolated ID is not an upgrade test. |
| F7 | Existing authored bundle and batch/draw failure reporting are preserved. A direct Windows startup with historical data returned exit 1 and `DD_NATIVE\|PRESENTATION\|FAILED\|incompatible product data`. No fallback or command replay was used. |

## Build and qualification

The runtime and build reference is `327e8ca1bd1d816e993287366d9bd52e32354f6d` on `native-experiments`. [Hosted Tests 51706840344](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/51706840344) passed Tests, Graphics, Profile Service (PostgreSQL), Resource Pipeline and Resource Pipeline (Native). The later observer-only correction does not change the runtime or artifact contents.

- `404 setup windows android` and `404 doctor windows android`: PASS, including Node 24.18.0. Native data staging passed.
- `404 build windows --authored` and `404 build android --authored`: PASS. Both selected authored presentation with the resource experiment off and matching data. The Android output is a debug APK, not a production-signed release.
- Windows executable SHA-256: `bb7f0893c4f3b0bcca64c19ef379304849e83d5cdbdf3c37840e64ae26ac621e`.
- Windows package SHA-256: `3b42e01d7192ef58295b784e1e5e48a46a42a9050229134c5036aa06d4bece2c`.
- Shared game manifest SHA-256: `c85cd8ae86b23d3552bbfc46d2b76a47277419b8d0e277ad8acd1ec6040911a0`; staged data identity: `241fa98a2c592fe58293d793baf6a0af54245b6b47168102227d96992f6cc774`.
- Android APK SHA-256: `f39ac3fb1d84627a7940cd8eb44eb74571f3ccc6c64c1f64f6a61f2ee944d845`. Application ID: `org.dungeondrifters.nativegame.authored`; version code 1, version name `1.0-native-dev`. Debug signer SHA-256: `677a7021008c4abd529660c91ff89b07ea484b2e5d9105754204e90202bd499f`.
- From `root`, `python -m unittest discover -s tests_cli404 -q`: 72 passed; `python -m unittest discover -s native/tests_game -p test_packaged_provenance.py -q`: 4 passed. The packaged runtime negative test passed five subcases for missing, mismatched or corrupted product data.
- The earlier SDL smoke covered a Branoc Approach journey to the Hub, including UI and authored playback checks. Software rendering is not a physical display measurement.
- `python -m unittest discover -s native/tests_game -p test_packaged_observer.py -q`: 13 passed after correcting authored navigation, cursor settling and the hover baseline. The observer positions the cursor before capturing the baseline and timestamps actual input after positioning. A capture with a changed screen alone is not proof of the named move; recorded frames were inspected.

## Foreground evidence

The verified Windows package reported `DD_NATIVE|PRESENTATION|authored|resource=off` and `DD_NATIVE|AUTHORED_BATCH|woodland-road|battle-1:result:1` or `DD_NATIVE|AUTHORED_BATCH|lord-battlefield|battle-1:result:1`. Isolated profiles were used. Interactive checks covered selection, overworld, map/inspection, Character/Items, options, target/ability selection and return to input. A Rest fixture was saved, closed and restored in the earlier staged-data check; this was not a full foreground campaign.

The unmodified 640x360 visible-desktop samples in [the evidence directory](product-parity-corrective-evidence/) show [approach](product-parity-corrective-evidence/melee-approach.png), [strike](product-parity-corrective-evidence/melee-strike.png), [retreat](product-parity-corrective-evidence/melee-retreat.png), [boss spell before](product-parity-corrective-evidence/boss-spell-before.png), [Mournglass Bloom result](product-parity-corrective-evidence/boss-mournglass-named.png), [projectile at launch](product-parity-corrective-evidence/projectile-flight-start.png), [projectile in flight](product-parity-corrective-evidence/projectile-flight-later.png) and [Gloamweight's layered result](product-parity-corrective-evidence/boss-gloamweight-layer.png). Capture is external and sampled; it does not measure GPU presentation timestamps. The local raw reports are `root/native/out/np-windows-baseline-327e8ca/report.json` (SHA-256 `ee6538f4847264109fec6c6f91742c31fc5520411b6a9952783967c43fee0d3d`) and `root/native/out/np-mournglass-verified-327e8ca/report.json` (SHA-256 `03165ea9391f67590afd74cd8d07c7192e68838593a8651d7f592e9b92b1d749`). The named result frame SHA-256 is `5033bddd8410d508ec94d55d1036cc051ca0ac6945d013ff41aeadf386648e1e`.

Generate the named scenario with `python root/native/tests_game/packaged_scenarios.py --encounter goblin-lord --variant authored --move mournglass-bloom --output <new-directory>`. The other verified named moves are `gloamweight-sepulcher` and `mournpoint-verdict`. The shared authoritative fixture builder selects the corresponding Drifter. The scenarios were run through `packaged_observer.py` against the verified package and their result text was inspected. The independent corrective review confirmed the observer changes and named layered result.

The catalog-wide controlled hit/miss and terminal-transition evidence remains in `native-product-parity.md`. A separate foreground miss and terminal transition were not directly captured in this pass; they remain open for complete F5 foreground coverage.

The API 35 read-only AVD accepted a fresh install and the game emitted the authored runtime marker. A title screen was visible behind system dialogs, but repeated System UI ANR dialogs prevented a reliable interaction run. This is emulator-only evidence, not physical-device, upgrade or save-migration qualification. No production signing credentials were used or changed.

## NP7 and remaining qualification

NP7 remains partial. On an Intel i7-6600U / Intel HD 520 Windows host, one focused external foreground sample of the packaged melee journey recorded 4,235 ms to the first nonblank frame, a 330.4 MiB peak process working set and 319.8 MiB peak sampled private memory. After five seconds idle, working/private memory was 252.9/244.6 MiB. The earlier observer reported a 462 ms visual threshold crossing, but its baseline preceded cursor positioning, so that value is not a valid action latency. Movement was visible by the 1,696 ms sample. The authored Crestgrave duration is 3,000 ms, distinct from the simulated clock results above.

These figures are single-run diagnostics, not a complete baseline or acceptance threshold. Time to actionable menu, exact return-to-input latency, renderer frame intervals and separate resource residency were not independently instrumented. The emulator is not representative Android performance hardware. Complete the applicable packaged/device qualification before final NP7. Historical V1/V2/V3 measurements and the separate retention run remain in `native-product-parity.md`; they are not equivalent product baselines.

Physical Android qualification, production signing and upgrade preservation remain open. No production distribution or protected branch changes are authorized by this record.
