# Native Product Parity: Corrective Evidence

The authored presentation remains the product candidate; the historical proof and resource experiments remain separate. This record supplements `native-product-parity.md` without replacing historical evidence.

## Findings

| Finding | Disposition and evidence |
| --- | --- |
| F1 | The opt-in `404 build windows android --authored` operation stages the Approach bundle and matching data, selects authored presentation with the proof and resource experiment off, and records artifact/configuration hashes. Build wrappers validate data before compilation; native startup rejects incompatible product data. Historical builds remain opt-in and unchanged by default. |
| F2 | Native staging uses Node 24 for formation extraction, including the legacy staging path. The shared prerequisite manifest checks the supported major version for the relevant native operations. Missing and mismatched Node cases are tested. See `native-product-build.md`. |
| F3 | `root/native/presentation/authored_clock.hpp` retains the existing boundary/rebase behavior. The authored-clock check uses the canonical Crestgrave Reaping bundle and checks cue order under normal and stalled clocks. A 3,000 ms authored sequence took 3,008 ms on the simulated 16 ms frame grid; a 750 ms isolated stall produced 3,758 ms, and repeated 120 ms stalls produced 4,208 ms. These are simulated elapsed times, not foreground rendering benchmarks. The paired boundary-query CPU measurements were sub-microsecond to low-microsecond on average on this host; individual maxima are not a latency guarantee. |
| F4 | `native-ui-ownership.md` describes generic drawing, focus, input, resource and product-screen responsibilities. The SDL smoke exercises keyboard, controller, wheel and modal focus paths as well as the generic focus helpers. |
| F5 | A foreground Windows authored client was interacted with using an isolated profile: title, Drifter selection, navigation, map/inspection, character/items, options, targeting, ability selection, Crestgrave playback and return to input. A saved Rest state was closed, relaunched and restored through Continue. The actual process emitted `DD_NATIVE\|PRESENTATION\|authored\|resource=off` and `DD_NATIVE\|AUTHORED_BATCH\|woodland-road\|battle-1:result:1`. These checks used staged data; additional packaged and device evidence is recorded below. |
| F6 | `native-product-build.md` records isolated and intended production Android identities, signing/version rules and save migration limits. No production signing credentials were created or changed. A fresh install with the isolated ID is not an upgrade test. |
| F7 | Existing authored bundle and batch/draw failure reporting are preserved. A direct Windows startup with historical data returned exit 1 and `DD_NATIVE\|PRESENTATION\|FAILED\|incompatible product data`. No fallback or command replay was used. |

## Local checks

- `python -m unittest discover -s tests_cli404 -q` from `root`: 70 passed.
- `python -m unittest discover -s native/tests_game -p test_packaged_provenance.py -q` from `root`: 4 passed.
- Windows authored Release and SDL smoke targets compiled after the startup guard. The earlier SDL smoke covered a Branoc Approach journey to the Hub, including UI and authored playback checks; software rendering is not a physical display measurement.
- The foreground Windows save check used an isolated authoritative Rest fixture, not a claimed full foreground campaign. Android physical installation, signed upgrade and save migration require separate evidence.

## NP7 and remaining qualification

NP7 is not a production release seal. Foreground timing, resource retention and process memory must be reported for each verified packaged artifact, with hardware and measurement method identified. Authored duration is distinct from evaluator, rendering and resource preparation overhead. Historical V1/V2/V3 measurements and the separate retention run remain in `native-product-parity.md`; they are not equivalent product baselines.

Physical Android qualification, production signing and upgrade preservation remain open. No production distribution or protected branch changes are authorized by this record.
