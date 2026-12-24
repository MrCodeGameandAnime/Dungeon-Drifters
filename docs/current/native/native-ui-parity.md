# Native UI parity and qualification

## Scope and baseline

The selected release configuration remains V1: embedded MicroPython, SDL3,
canonical artwork, and both presentation-proof and resource-experiment flags
off. V2 and V3 remain separate experiments. The UI work does not change
gameplay, content, saves, protected branches, or the frozen memory study.

The pre-parity reference is `6e0abac9024df89dd59475fa7eb5ddb6ceb0bec2`.
The first UI candidate was `6cb8f96c8f14be886b6751076f650340e9853b22`.
After matched screenshots exposed a legacy combat-only horizontal squeeze,
the scene anchor correction was committed as
`9e64ab9a08869919b6d53a1d6482bc2e15235b56` and its explicit `Point`
initializer fix as `f78e4ac17b0add7ea5acf44177a17aa535234151`. The current
native runtime candidate is the latter on `native-experiments`. The web
reference was built at `e6a88b150c6f8c1f3efe721455fc5a5068dfc0bc`; the web
sources did not change between that revision and the runtime candidate. The
online comparison
uses the graphical Approach, not the Classic interface. This record does not
constitute a production release or adoption of an experimental scheduler.

## Ownership and components

* [Native UI primitives](../../../root/native/presentation/native_ui.hpp)
  centralize the palette, borders, controls, and lazy artwork texture cache.
  The cache destroys textures on reset and disposal. The [text renderer](../../../root/native/presentation/text_renderer.cpp)
  owns the reusable glyph atlas.
* [Game UI](../../../root/native/presentation/game_main.cpp) owns layout,
  selection, focus, modal input, scrolling, and platform events. Its title,
  selection, scene, detail, combat, and popup renderers reuse the same controls.
  Safe-area coordinates are converted to the 1920x1080 logical canvas;
  letterboxing preserves the scene aspect ratio. Android uses landscape and
  touch scrolling; keyboard, pointer and SDL gamepad events use the same
  command dispatch. Focus and scroll are restored when dismissing dialogs.
* [Scene rendering](../../../root/native/presentation/scene_renderer.cpp) owns
  actors, animation and selection markers. The [UI asset list](../../../root/native/presentation/ui_assets.json)
  and [packager](../../../root/native/tools/package_game.py) carry canonical
  logo, portal, character and parchment artwork into the runtime package.
  Missing artwork does not replace authoritative text or commands.
* The [native client boundary](../../../root/native/presentation/game_client.cpp)
  continues to call Python for eligibility, commands, results and persistence.
  Native selection stages are presentation state, not a second combat rules
  implementation. No resource scheduler was enabled for this candidate.

## Screen and interaction matrix

Reference sources: [web styling](../../../root/web/play/woodland/woodland.css),
[scene and map](../../../root/web/play/woodland/scene.mjs), and
[battle controls](../../../root/web/play/woodland/battle.mjs). Native entries
refer to the game UI and scene renderer above. Screenshots below are genuine
captures, compressed for review, not pixel-comparison inputs. Desktop captures
are 1280x720; Android captures are scaled copies of a 2400x1080 emulator view.

| Screen | Reference behavior | Native implementation and discrepancy | Evidence / qualification |
| --- | --- | --- | --- |
| Startup and main menu | Branding and Start/Continue | Canonical logo, local profile choices, actionable menu; native has a scene-backed menu rather than the browser page layout. | [Native title](ui-parity-evidence/native-title.jpg); release title capture and title-layout smoke. Full foreground launch timing remains open. |
| Profiles and new game | Save-aware selection and confirmation | Three local slots, unreadable-profile feedback, confirmation before replacing a save. Native slots are not browser storage. | Title-layout smoke covers layout; independent interactive slot/overwrite and reload check remains open. |
| Opening and Drifter selection | Four identities, artwork and roles | Four illustrated cards over the portal, selection focus and explicit Begin Approach; native uses a confirmation action rather than immediate selection. Browser uses serif headings, native Noto Sans. The opening narrative is the authoritative first scene text, not a separate cinematic. | [Before](ui-parity-evidence/native-before-selection.jpg), [native](ui-parity-evidence/native-selection.jpg), [web](ui-parity-evidence/web-selection.jpg), [Android](ui-parity-evidence/android-selection.jpg). The Android capture is from the earlier `6cb8f96` package, not the corrected build. |
| Overworld and route navigation | Scene, right contextual information, command bar and Options | Scene-backed view, right context, bottom commands and options; authoritative destinations and availability remain supplied by Python. Native has a fixed logical canvas rather than CSS reflow. | [Native](ui-parity-evidence/native-overworld.jpg), [web](ui-parity-evidence/web-overworld.jpg), [Android](ui-parity-evidence/android-approach.jpg). Emulator touch entered the Approach. |
| Map and inspection | Parchment, visited locations, close and inspect | Parchment with authoritative visible locations and selection; native uses a larger detail overlay rather than the web side popup. | [Web](ui-parity-evidence/web-map.jpg), [Android](ui-parity-evidence/android-map.jpg). Emulator touch opened the map. Inspect and return need full foreground journey confirmation. |
| Battle and targeting | Actor scene, turn information, command then target then ability, separate Super availability | HUD, turn order, selected-target ring, staged command/target/ability rail and paging. Super follows the engine's activation-offered flag. Combat actor positions now use the same canonical anchors as the web projection; native HUD cards and rail remain an intentional layout difference. | [Native commands](ui-parity-evidence/native-battle-commands.jpg), [targets](ui-parity-evidence/native-battle-targets.jpg), [abilities](ui-parity-evidence/native-battle-moves.jpg); [web commands](ui-parity-evidence/web-battle-commands.jpg), [targets](ui-parity-evidence/web-battle-targets.jpg), [abilities](ui-parity-evidence/web-battle-moves.jpg). Focused smoke checks stages, target anchor and no dispatch. |
| Battle results and return | Ordered playback, result and continuation | Existing result playback and settlement remain authoritative; the UI retains the result until continuation and supports explicit recovery. | Branoc smoke reached the Hub after eight settlements; full foreground result/failed-save interaction remains open. |
| Character and equipment | Full information and authoritative operations | Detail overlay and selectable equipment rows; selected identity, details and restored focus/scroll are retained. | Independent source review passed the corrected selection; full packaged interactive qualification remains open. |
| Inventory and items | Full item details, eligible use, cancel | Detail overlay, selected item and recipient operations use the existing command boundary. Empty or unavailable commands do not create items. | Independent source review passed selection and focus; full packaged use/cancel/reload remains open. |
| Rest | Recovery, continuation and save in allowed states | Scene-backed Rest and existing authoritative actions; no new recovery policy. | [Native Rest](ui-parity-evidence/native-rest.jpg); journey exercised Rest and saving. |
| Options and unavailable actions | Consistent popup, dismiss to prior focus | Modal settings and unavailable feedback take input ownership, restoring focus on dismissal. | Source coverage and layout smoke; foreground input/dismissal verification remains open. |
| Save and recovery | Profile-aware save, continue and explicit recovery | Process-local profile path, existing save boundary and recovery commands; no schema change. | Smoke exercised saves; full packaged close/relaunch/Continue and injected failure recovery remain open. |
| First Hub arrival | Supported arrival artwork and actionable Hub | Existing authoritative Hub transition and scene retained. Native continues to use its existing Hub presentation. | [Native Hub](ui-parity-evidence/native-hub.jpg); Branoc journey reached Hub. |

## Packaged evidence

The 404 Windows Release command completed with provenance for build
`20261224T065506-ef38a37ac355419f906cfa8b2d2bb7e6`, built from native runtime
commit `f78e4ac17b0add7ea5acf44177a17aa535234151`. The source status recorded
untracked documentation/evidence files; tracked runtime source remained at
that commit. `DD_PRESENTATION_PROOF=OFF` and `DD_RESOURCE_EXPERIMENT=OFF`.
The executable SHA-256 is
`9d76e43b360f82888fb5e126f174e4962e41d019b0e4dce405ca724ffc64b819`.
The data package contains 568 files; `game-manifest.json` SHA-256 is
`577cb3dc1c4f5c511dd123eb890b72a2b40a8af7d70f6a34d424739851bba8b9`, and
the data-tree digest recorded by 404 is
`4fb32423f5b00a033990355030b8ee24d3c539556cd72786507ce0094618a7aa`.

The matching smoke executable passed title/selection layout, the staged
combat UI and no-dispatch check, action-list layout, and suspended playback.
It completed a deterministic Branoc journey to the Hub in 234 turns. It
uses the same native UI implementation but invokes legacy complete-intent
dispatch after its focused presentation checks; this is not a foreground,
mouse/keyboard/controller end-to-end release-client journey. The corrected
native screenshots above are captures from this smoke. A separate external
foreground observer previously could not focus the launched game and sent
no input; that attempt is not a pass.

The 404 Android command staged the same source/data candidate but exited
with Gradle 8.11.1 artifact-transform cache relocation errors. A single
retry against that unchanged staging project with one Gradle worker
completed `assembleDebug` for `arm64-v8a` and `x86_64`. The repository APK
verifier passed against the staged game data. The verified APK is
269,186,358 bytes, SHA-256
`43176327b2203892de70953a3918d3ef9edf58e5aafa15628a873fa2a5e26526`.
Its embedded game manifest matches the staged manifest above. Because the
404 orchestration had already exited on the Gradle error, it did not record
a successful Android artifact/provenance result; the direct staged retry
and verifier are recorded separately. This final APK has not been
installed on an emulator or physical device. The linked Android screenshots
are from the earlier `6cb8f96` build and do not qualify this APK.

Focused local tests, run with the bundled environment:

~~~text
.\native\out\venv\Scripts\python.exe -B -m pytest native/tests_game/test_packaged_provenance.py tests_cli404/test_android.py -q
13 passed, 5 subtests passed in 1.15s
~~~

The earlier focused CLI suite passed 63 tests and 118 subtests. Independent
source review at `e6a88b150c6f8c1f3efe721455fc5a5068dfc0bc` accepted Super
gating and inventory/equipment selection and focus. The scene-anchor
correction also passed independent source review: the supplied solo-enemy
capture and focused smoke support the `(1340, 729)` anchor and hit-test
mapping, with target selection remaining local until intent submission.
That review does not establish full-scene parity for other party sizes or
encounters. No hosted qualification is claimed for this branch.

## Performance and remaining gates

The corrected offscreen smoke at `f78e4ac17b0add7ea5acf44177a17aa535234151`
reported render p95 148.89 ms, maximum 481.56 ms, sampled heap peak
30,312,384 bytes, minimum largest-free block 1,577,024 bytes, texture peak
175,734,400 bytes, and maximum upload 153.98 ms. These are one deterministic
software-rendered diagnostic journey, not product performance or calibrated
input-to-photon measurements. They are not directly comparable to the earlier
pre-correction smoke without identical run conditions. They cannot establish
a final Windows or Android baseline; calibrated measurement remains open.

The frozen pre-UI matched Goblin Lord observations remain V1 302.1 MiB,
V2 714.0 MiB, and V3 395.3 MiB peak working set. The separate V3 retention
run and Astra's investigation remain independent. No post-UI result has
been substituted into that comparison.

Before final product-baseline acceptance, complete the foreground packaged
UI journey: profile and confirmation, map inspection, character and item
operations, options and unavailable feedback, battle results and recovery,
save/exit/relaunch/Continue, and actionable Hub arrival. Verify desktop
resize, keyboard, pointer and controller, Android touch scrolling/back,
and repeated overlay and suspend/resume resource lifetimes. Physical
Android touch, controller and lifecycle checks need device evidence.
Then measure Windows and Android separately with verified artifacts,
equivalent profiles and documented hardware, including startup, first frame,
actionable menu, interactions, transitions, stalls, working/private memory
and retention. Preserve raw observations and distinguish desktop sampling
from GPU timing. Do not declare the final baseline or seal the UI gate
until those checks pass.
