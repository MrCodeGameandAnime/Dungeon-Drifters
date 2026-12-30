# Unified portable UI

## Scope and authority

U0 and U1 establish a shared overworld UI proof on `native-experiments` from
`ee2d14171117c38add1139fecd6e45ce31d74e36`. This is not a migration of the
remaining screens or a release qualification. The accepted native checkpoint,
its artifacts, and production defaults remain unchanged.

Python owns gameplay eligibility, commands, effects and persistence. The scene
evaluator continues to own world and actor composition and choreography. The
portable UI owns the rail, context, geometry, interaction, focus and command
binding. Painters execute ordered primitives and normalize physical input; they
do not decide the product layout. Legacy destinations remain in their existing
clients. Classic is not replaced.

## Reference

The approved graphical reference is the deployed
[Play interface](https://mrcodegameandanime.github.io/Dungeon-Drifters/play/?graphics=approach),
Pages source `805fbc7dc910a38330e40c08347d1bf7258c529a`. The deployed overworld
renderer and Woodland stylesheet are unchanged between that source and the
accepted native baseline. The reference is a new Branoc campaign at the first
Dungeon Approach overworld stop. The Map offer must be enabled; the Map action
opens the real Python-backed parchment view and closing it returns to the rail.

The [reference captures](portable-ui-reference/) and `reference.json` record
1280 x 720 and 800 x 450 at scale 1, en-US and reduced motion. The capture
script is `root/tests_graphics/portable_ui_reference.mjs`. It records computed
styles, measured boxes, focus and the Map round trip from the deployed page.
Chromium 153.0.8010.12 on Windows resolved the control and disclosure text to
Georgia Bold and the contextual copy to Segoe UI. The system fonts are not
redistributed. Shared font assets and any metric differences are
identified separately in the implementation evidence.

The portable proof uses OFL-licensed Gelasio Bold for control text and Noto
Sans for copy, with matching generated metrics and glyph atlases on both
targets. Shared copy uses a 0.945 optical size factor to match the reference
system-ui line widths; line height and button typography remain unchanged.
The reference sentence's wrap is checked at both viewport sizes. The fonts
are not pixel-identical to the Windows reference faces. Font
sources, licenses, coverage and generated file hashes are recorded under
`root/presentation/ui/fonts/`; unrepresented glyphs are counted in the frame
instead of being silently treated as a visual match.

To reproduce the reference capture with the graphics test dependencies and
Playwright Chromium installed, run from `root/tests_graphics`:

```text
node portable_ui_reference.mjs <output-directory> 805fbc7dc910a38330e40c08347d1bf7258c529a
```

Source definitions are `root/web/play/woodland/woodland.css` (command panel and
context rules), `root/web/play/js/pyd4_overworld_renderer.js` (context reset and
command composition) and `root/web/play/js/pyd4.js` (Map submission and return).
The capture is not a claim that the current deployment will remain at that SHA.

## Contracts

The UI input contains the existing Python view plus the host viewport, scale
and safe insets. The shared evaluator projects the ordered offers into command
IDs, labels, availability and semantic payloads. It also supplies the local
Options binding when appropriate. Hosts translate emitted payloads to their
existing Python or settings operations; they do not classify screen actions
or infer availability from labels. Presentation-local state holds disclosure
and focus.
The UI receives normalized pointer, direction, focus, activation and back
events. A command is emitted once per activation; the host submits the original
payload and refreshes the authoritative view. UI reads do not dispatch commands.

The frame contains ordered drawing primitives, semantic interaction nodes and
the corresponding bindings.
Both painters consume the same logical geometry, colors, text baselines and
node identities. The browser mirrors the nodes into accessible controls over
the transparent Canvas; SDL maps normalized input and executes the same drawing
commands. Host capabilities and physical scaling are inputs, not separate screen
definitions. Only the shared UI implementation defines composition and focus
order. Artifact and ABI identities are checked before the opt-in path is used.

## Qualification boundary

The proof requires real Map dispatch and return, matched browser/SDL states,
five independent shared-source changes with unchanged painters, and explicit
WASM execution rather than silent fallback. Record exact build identities,
source diffs, interaction traces, visual evidence and bounded sanity checks.
U2 through U6, final NP7, production default changes and engine extraction remain
outside this proof.

## Ownership and execution

`root/presentation/ui/dd_ui.cpp` is the single overworld screen definition.
It projects the Python view, evaluates layout and visibility, produces ordered
draws and semantic nodes, and owns focus, hit testing and disclosure state.
The public C ABI is in `root/presentation/ui/dd_ui.h`; the reusable layout and
text primitives are in `root/presentation/ui/core.hpp` and `font_layout.hpp`.
The scene evaluator is separate. `root/web/play/woodland/portable_ui.mjs` and
`root/native/presentation/portable_ui_sdl.cpp` execute the shared output;
the browser surface mirrors its nodes to accessible controls. Platform hosts
normalize input and dispatch the resulting payload, not labels. The Map and
return operations use the existing Python-backed clients.

The opt-in browser proof is `?portable_ui=1` on a built site. The native
proof uses `DD_PORTABLE_UI=ON`; Android can opt in with the `ddPortableUi`
Gradle property. Ordinary builds retain their existing defaults. The artifact
contract rejects mismatched source, ABI, font and binary identities rather than
silently treating an independent screen as the shared proof.

## Reproducible witnesses

The [shared-source patches](portable-ui-mutations/) each change only the shared
definition. `root/tests_graphics/run_portable_ui_witnesses.ps1` applies one
patch at a time, rebuilds both hosts, runs their actual input paths and restores
the baseline in a `finally` block. It requires a configured native Release
build, the pinned Emscripten SDK, a staged native data directory and an opt-in
built browser site. The guarded mutation script rejects an unknown source
identity; do not run it in a worktree with other edits to the shared definition.

`root/tests_graphics/portable_ui_compare.mjs` compares the evaluated drawing
primitives and semantic geometry, focus order, dispatch and return for each
witness. The [witness evidence](portable-ui-proof/) includes source and build
identities, compact interaction traces, drawing output, timing summaries and
paired captures. Captures for changes are cropped to the affected UI; the
baseline captures include the scene. Timing is a bounded 64-sample host sanity
check, not release performance qualification or a cross-platform benchmark.

At 125% Windows scaling the 800 x 450 capture has a 450.4 logical-pixel
height after physical-pixel rounding. The live browser is also tested at
800 x 450; a separate WASM evaluation uses the exact SDL logical viewport for
the strict drawing and node comparison. This avoids masking geometry errors
with a broad tolerance.

## U1 qualification record

The restored shared UI identity is
`2fc1783bdae87f9bed0691f8f24ba0dd0de3c7b005a4e7fafb8609f01ad60ef7`.
The verified WASM SHA-256 is
`c0a2f8faa39637ce25b36ddd8ddc9fee2c27adfd95fc260c36912ce93baac9b1`;
the Windows Release executable SHA-256 is
`17868f67e1e3ef799cafda80eb0516afb2ebe65c56f2e65820858f6c431bc09e`.
The implementation revision is the Git commit containing this record.
The [witness summary](portable-ui-proof/witness-summary.json) records the
per-variant identities, drawing and interaction traces, and artifact hashes.
The [image hashes](portable-ui-proof/image-hashes.json) cover the paired captures.

- All six baseline/variant cross-host comparisons passed. The five patches
  modify only `dd_ui.cpp`; the guarded runner checks the painter and host hashes
  before every apply and restore. Each variant rebuilt both real hosts.
- Baseline browser and SDL used the same ordered primitives and semantic nodes
  at 1280 x 720. The 800 x 450 live views had matching semantics; exact logical
  viewport replay through WASM matched the SDL drawing output. The actual
  800px captures also share the same focused Options control. Maximum control
  geometry difference from the reference was 0 and 0.015625 logical pixels,
  respectively. The inset witness moved controls by 11.984375 pixels after
  1/64-pixel layout quantization.
- Both hosts opened and returned from the real Map, retained focus, dispatched
  Options once, and exercised disclosure. The visibility witness also used an
  isolated notice-only view. The browser checked pointer cancellation and
  keyboard order, and verified the loaded WASM bytes and shared identity.
- A Canvas pixel check sampled 510 pixels across adjacent translucent bands:
  alpha remained 220 throughout at fractional scale. The painter snaps only
  square fill edges to physical pixels to prevent seams; hit geometry remains
  in shared logical coordinates.
- `dd-ui-check` passed its CTest contract; the browser bridge/painter suite
  passed 10 tests, including rejection of a changed WASM artifact and cleanup
  of late-decoded atlases after a failed load. The hosted
  `Portable UI Contracts` job runs these focused
  checks, while the five interactive witnesses remain an explicit proof run.
- Focused existing browser/CLI/native packaging regressions passed 30 tests;
  the two environment-gated native runtime tests also passed with the proof
  executable supplied. They were skipped in the first run, not counted twice.
- The bounded 64-sample Windows sanity run measured update median/p95 of
  2.49/3.41 ms and SDL paint submission of 0.21/0.48 ms. Chromium measured
  4.00/6.80 ms and 0.60/1.40 ms respectively. These are host-specific UI
  submission measurements, not GPU, startup, endurance or final NP7 results.
- The opt-in Android debug APK built for arm64-v8a and x86_64. Gradle verified
  its packaged font hashes and native UI identities against the same shared
  identity. APK SHA-256:
  `e71a8627843d0f8dd8cc65a8e5a4460d3f552a163c708858ecbd8d863635dced`.
  No physical-device or Android interaction qualification is claimed.

## Independent review

The final U1 review passed. The review verified single-source composition,
layout, bindings and interaction, actual WASM execution, unchanged painters
across the five mutations, and Python gameplay authority. It identified and
verified corrections for late atlas cleanup and mismatched 800px capture
focus. No blocking findings remain. The review did not constitute director
acceptance or authorize U2.

## Running the proof

Build the WASM UI with `root/tools/build_presentation_wasm.py --ui-only` and
the pinned Emscripten SDK, then build the site with
`root/tools/build_browser_site.py --portable-ui <wasm-package>`. Open the site
with `?portable_ui=1`; without it the existing presentation remains the
default. The native proof requires `DD_BUILD_GAME=ON`,
`DD_AUTHORED_PRESENTATION=ON`, and `DD_PORTABLE_UI=ON` with the existing native
dependencies and separately staged game data. The Android opt-in additionally
requires `ddPortableUi=true`, `ddAuthoredPresentation=true`, `ddGameData`,
`ddPortableUiBuildRoot` and `ddPortableUiPython` Gradle properties. Its debug
application ID is isolated from the ordinary game.

`root/tests_graphics/package_portable_ui_proof.ps1` packages the verified
Windows executable and browser site into a new directory. The Windows launcher
uses a profile inside that directory. The browser launcher serves the site on
`127.0.0.1:18765` with a local pinned Pyodide runtime; Node.js is required.
The browser uses that localhost origin's storage. Do not use the proof package
as a production release.

U1 covers the Surface overworld rail and context, including Rest. Other screens
retain their existing implementations and supported fallback paths. Full
campaign UI migration, mobile interaction qualification, final performance
qualification and engine extraction remain outside this gate. The licensed
fonts approximate the approved system faces; rasterization is not pixel-identical
to the online reference. U2 requires director acceptance of the independent
U1 review.

## U1 focused review corrections

The subsequent source review accepted the architectural proof with corrective
actions. This follow-up addresses F1, F2, F4 and F7 without changing the
presentation defaults or starting U2.

- F1/F2: a shared command carries a per-surface token and validity flag.
  Snapshot updates do not acknowledge it. The evaluator compares the offered
  ID, payload, kind and enabled state against the captured command context;
  an observed invalidation remains invalid until acknowledged. Overworld
  context includes the screen, route, node, lead Drifter, Hub transaction
  sequence and a transient session generation and state revision. Viewport
  changes and equivalent view replacements do not invalidate it. Session
  generations are not recycled; submission, state publication and direct
  lifecycle transitions advance the revision. This includes legacy encounter
  entry, settlement and recovery, Rest and extraction. Both hosts pass the
  captured token to Python, which rejects stale
  or unoffered actions using the existing availability authority. Browser
  overlays use the latest returned token and refresh on rejection. The SDL
  adapter refreshes its projection after rejection. A
  matching accepted, rejected or cancelled acknowledgment releases the token.
  A stale or malformed acknowledgment does nothing. Acknowledgment describes
  command admission, not the success of a later save or transaction.
  Navigation normalization is followed by a second token check. Native
  rejection refresh is limited to acknowledged overworld commands; legacy
  battle-intent rejections retain the displayed state.
- F4: physical pointer release and independent semantic activation are distinct
  inputs. The browser filters pointer-generated clicks at the DOM boundary;
  the evaluator no longer suppresses a later semantic activation by ID.
  Pending command tokens still prevent duplicate command emission.
- F7: the cross-host witness hashes every ordered text run's atlas and each
  glyph's source and destination rectangles as binary64 coordinates. Counts
  and the digest are compared; the full glyph arrays are not retained in the
  compact witness. The encoding has focused negative tests.
- F3 and F6 remain scoped to the supporting-interface migration: shared
  disabled-control explanations and meaningful SDL paint failure propagation
  are not yet implemented. F5 is an intentional accessibility exception:
  browser Tab may leave the surface at its boundary; native navigation wraps.
  Do not force a browser focus trap for parity.

Focused verification passed 129 Python session and bridge tests (4 subtests),
13 Node interaction and glyph tests, and the shared C++ CTest. A real SDL proof
and WASM/Chromium proof passed at 1280 x 720 and 800 x 450, including a stale
Map rejection and successful retry. The baseline-only cross-host comparison
passed. The native smoke witness also checked legacy and acknowledged rejection
behavior. Native Release and smoke targets were rebuilt successfully.
The five historical source-mutation witnesses remain historical evidence;
they were not rerun for this interaction correction. No physical Android
interaction or final NP7 qualification is claimed.

The corrected shared UI identity is
`37155b8d03af713e4cd81102c24e7965e9dd09cd72d0e218a81a888cd96623e7`.
The WASM SHA-256 is
`82ae20f4fe0e65566a4d8c6222a90d29786b5c3baa9abef9a7027bb8935a3603`;
the Windows Release executable SHA-256 is
`920cb0fd3c7cb7c209ee09af82dce8f0e0279390f365cefcde4c6f83b2d94e45`.
The native trace, browser trace and comparison summary SHA-256 values are
`1084cbfcf49fe6e3f70ad8a8ba7d262ebd450d244ef506a0c17e71905abcc63d`,
`6421c7a1faed2ee11fcef2e567781289da5726dfde351a62c93759de171bbc1f` and
`dddbb23cc4f181ec1f34f15a2adc53fc6b9a994fae7a34540a3fa3078a2cd3f0`,
respectively.
The matching glyph digests were:

| Logical viewport | Runs | Glyphs | SHA-256 |
|---|---:|---:|---|
| 1280 x 720 | 5 | 80 | `880678191953754d2a2673833bf8e93e841c34066f33434747987015397b2965` |
| 800 x 450 matched | 5 | 80 | `b469e7fca79c1670f6bd2688951959f6635f604d5c87c02301ea33a1578ebcf6` |

The focused comparison can be repeated with
`portable_ui_compare.mjs <witness-dir> <summary.json> <native-exe> --baseline-only`
after capturing the native and browser baseline using the existing proof
scripts. The full comparison remains available without the flag.

## U2 startup and selection

The opt-in startup surface extends the same evaluator rather than introducing
separate browser and native screen definitions. The shared snapshot accepts
`screen: "startup"` with viewport geometry and a `startup` object containing
save inspection status, error text, the ordered Drifter roster, available
profile slots, the selected profile and explicit profile/options capabilities.
The frame supplies the backdrop choice, image IDs, positioned drawing commands,
semantic controls and command bindings. Hosts resolve artwork IDs and execute
requests; they do not compose the title or selection screens. Image primitives
fit their intrinsic aspect ratio centered within the supplied rectangle.

Startup requests carry the existing command token and a `kind: "startup"`
payload. A matching acknowledgment may include a `result` with status and
error. The evaluator owns title, selection, replacement confirmation and
unavailable-save navigation. Save inspection, replacement authorization,
loading and new-session creation remain host calls to the existing authoritative
save/runtime interfaces. Profile controls are present only when supported.
Cancelling selection or confirmation rechecks the save state rather than
creating a session. Snapshot changes invalidate pending requests as in U1.

The browser exposes its single local profile; the native host exposes its
three existing profile slots. Options opens the existing host settings surface
without offering game actions before a session exists. The normal presentation
remains the default; the portable UI is still opt-in.

### U2 focused qualification

The U2 candidate was checked on Windows with the SDL Release and smoke targets,
the pinned WASM build and Chromium/Pyodide. Cancelling a confirmed browser
replacement revokes both startup and write authorization. The shared evaluator
returns to selection when a save disappears and to recovery when it becomes
invalid. Isolated native and browser proofs exercise changes between inspection
and activation, including Continue and replacement confirmation. The browser
also verifies cancellation after confirmation and Classic fallback.

Focused results: 90 Python tests and 4 subtests, 17 Node tests, and 4 CTests
passed. The SDL startup proof, Chromium startup proof and browser overworld
proof at 1280 x 720 and 800 x 450 passed. The overworld baseline cross-host
comparison passed; it does not replace the historical mutation witnesses or
constitute a new full product qualification.

The shared UI identity is
`3b7658b209def2d690876756a4c82c8514457ffa4d98f55e98f4bfbf630a0dbd`.
The WASM SHA-256 is
`11136f5a843fb058dd91d389ab2855744db2c953807d89503ce511f9cb06a948`;
the Windows Release executable SHA-256 is
`df6506caa4b6c17f74351b4ec8a9acbf97add792103da8a13001d0aca3b5d500`.
The local baseline comparison summary SHA-256 is
`93779a476efb701d7907cbaab86ebf5e3d52382d733d21c879eb43724279bec5`.
The native binary and packaged data passed their identity checks.

Hosted U2 qualification and physical Android interaction have not been run.
The deferred F3/F6 work and later screen migrations remain outside U2.

## U3 overworld and supporting interfaces

The opt-in portable UI now owns composition and interaction for the overworld,
Hub and Rest rails and the supporting inventory, character, skills, equipment,
vendor, crafting, discovery, expedition, region, map and confirmation screens.
The shared projection in `root/presentation/ui/dd_overworld.hpp` consumes the
existing Python view and emits semantic command payloads. The evaluator owns
layout, paging, slot and quantity selection, focus, disabled explanations and
navigation presentation. These local selections do not change game state.

The Python session remains authoritative for eligibility, transactions,
effects, save and recovery. Revision-bound submissions use the existing domain
handlers; a command acknowledgment means admission, not transaction success.
The browser and SDL hosts translate input and execute the same drawing output.
They retain platform-specific settings and input services. Authored story
scenes and combat retain their existing presentation at U3. Combat migration
is addressed by the U4 candidate below; Classic and the ordinary production
defaults remain available.

Disabled reasons are now visible in the shared supporting interface as well as
available to browser accessibility. The SDL painter propagates primitive and
font rendering failures with diagnostics. Browser Tab may leave the surface
at its boundary; native focus traversal wraps, as documented for U1.

U4 combat migration, U5 retirement of superseded implementations and U6 final
product qualification remain separate. Physical Android interaction and final
NP7 qualification are not established by the focused desktop/browser checks.

### Focused U3 evidence

- Shared C++ contract check: includes paging, slot and quantity selection,
  inventory and equipment selection indicators, settings return, and command
  acknowledgment.
- Python host and browser bridge checks: 78 passed, 4 subtests passed. Four
  opt-in SDL checks were run separately with a built native host.
- Browser host tests: 18 passed. Chromium/Pyodide proofs passed for startup
  and U3 map, inspection, character, inventory, options, confirmation,
  settings, Rest, and focus.
- Native smoke: 4 passed, including the Branoc Hub and Rest journey.
- Shared WASM SHA-256:
  `5e890e866de9bcab99716bc0e5e63427c91f9af881dbbb076cf85822a6f8cff9`.
  Shared source identity:
  `dbb8ef8219ce595696cb69fa9d9279d54ca8eec3519730e7a9a41f2031f84bdf`.
- Windows executable SHA-256:
  `e1bb75fe9c73b563c56ade292438cc0fd16b62f6b7bafa925d41b39f0f63926a`.
- `git diff --check`: passed. These are focused local checks, not final
  cross-platform or physical-device qualification.

### U3 corrective qualification

The shared merchant rows now retain authoritative unit price, stock,
description and inventory quantities; the same details are exposed through
accessible controls. Equipment Back emits the same cancellation as Cancel.
Expedition screens show energy and assignment details, and the outing view
shows the live assignment clock. Both hosts obtain the clock from the
read-only session query. A clock-only redraw does not cancel a held control.

- The portable UI CI contract runs native C++ checks against Python-generated
  merchant, equipment confirmation and expedition views.
- Focused Chromium/Pyodide checks passed for the rebuilt WASM, including a
  live clock refresh without a gameplay submission.
- Native Python host: 16 passed. SDL smoke: 3 passed; the full journey was
  deliberately not repeated for this correction. The portable UI CTest passed.
- Final local WASM SHA-256:
  `1a3a851b842ca680a9aa099d47a586202614a256aeb589a322c5a48b93f98998`.
  Shared UI identity:
  `5e80d0f24d788ecaf4d34e821a351d77eef51bcfff1bdc7ca7751ad59522c89f`.
- Windows Release executable SHA-256:
  `405b1b7499e7a60305cd602fffa0f831ba515cf762684dae06b0a796edf89d0d`.

## U4 combat candidate

The opt-in shared evaluator now projects combat commands, target selection,
ability and item offers, the independent Super gate, initiative, actor
resources and effects, playback feedback, and settlement recovery. It
submits the complete Python-provided intent rather than resolving combat
locally. Selection and paging are presentation state only.

The browser and SDL hosts retain their existing scene animation and ordered
result playback. The browser can return to Classic without changing the
session. Failed shared presentation falls back to the existing client.
Playback can be skipped without resubmitting the action; the next opportunity
is taken from the authoritative result. Native and browser controls use the
same shared target and offer projection.

U4 is a candidate for review, not an acceptance or release declaration.
Production defaults, gameplay, balance, save schemas and transaction policies
remain unchanged. Physical Android interaction and final integrated product
qualification remain separate.

### Focused U4 qualification

- Shared C++ contract checks passed against Python-generated projections for
  all four starting Drifters. They cover target and ability selection,
  independent Super gating, item navigation, wrapped HUD status text, stale
  acknowledgment, playback skip and settlement recovery. The four presentation
  CTests passed.
- The focused Python battle/host/bridge regression run passed 132 tests and
  4 subtests. The glyph and viewport Node checks passed 4 tests.
- Chromium/Pyodide passed the opt-in combat journey: select a scene target,
  return with Escape, choose an ability at a smaller viewport, skip playback,
  and switch to Classic. The Windows Release SDL smoke passed target selection,
  intent submission and playback.
- Shared UI identity:
  `3aca74d03a8de7e38fd57be733c7074d140025c7ba9f21972b5205791c7da40a`.
- WASM SHA-256:
  `b80f71248e46cdc6ad6177c1604817bd8513ab3f0e7b6f6d6326486b5cde92c2`.
- Windows Release executable SHA-256:
  `1a775d1c13a6f30feb23186f6c12d198c9bd2f03dcd5528c16c3761447531c9d`.
- Android debug APK SHA-256:
  `dfcd07ddfb6b1aa321f8038d15bab45a6c622f9d4c538680e776183cee8d9682`.
  Both Android ABIs passed the embedded UI identity check; APK signature
  verification passed with the Android debug certificate.

These are local candidate checks. Physical Android interaction and hosted
qualification have not been established for this candidate.

### U4 failure-path correction

When both a combat submission and its state refresh fail, the browser restores
the legacy controls and exposes the Classic escape. The error does not claim
that a refresh succeeded, and the uncertain action is not resubmitted.
Rejected portable native battle intents consume the fresh authoritative
projection without playing or resubmitting the action. Legacy battle rejection
behavior remains unchanged.

- The local Edge/Chromium and Pyodide proof exercises a lost response after an accepted
  action, a failed refresh and the Classic escape. It verifies one accepted
  submission and one refresh attempt. It is now a hosted
  Tests job, `Portable UI Browser (U4)`, using the pinned UI toolchain and
  Pyodide package.
- The focused Python battle and browser bridge suite passed 74 tests.
  The focused Node UI, glyph and viewport checks passed 22 tests.
- The Windows SDL smoke exercises a stale portable intent against the real
  Python authority, checks that the displayed projection refreshes, and
  verifies no replay. It also checks that legacy rejection leaves the
  displayed state unchanged.
- Corrected Windows Release executable SHA-256:
  `ec057f0b6dedc6769b926b9ae172cb51092cdf36dbf2dc822b5f8db69724c156`.
- Corrected Android debug APK SHA-256:
  `5119b552f7e77cea664050846732b8c8f5c3cabafcf0e99f664b09e6ac399060`.
  APK signature verification passed with the debug certificate.

These are local results; hosted qualification and physical Android acceptance,
including the splash and portal checks, remain outstanding. The earlier
artifact hashes above identify the prior candidate.

### U4 combat visual parity refinement

The shared combat composition uses compact, safe-edge initiative and party
cards, a short command/target rail, and a viewport-relative expanded ability
panel. Empty Items uses the short rail. Ability details retain separate HP,
Mana and Super indicators; target markers and the ground ring use the existing
shared geometry. Playback uses one wrapping, paginated result rail with Skip
and no duplicate native feedback overlay. Python offers and acknowledgments
remain authoritative.

The local visual proof compares the existing graphical web reference with the
portable browser UI at 1280x720, 800x450 and 2048x922 using the same seeded
encounter and resolved action. It asserts rail dimensions, HUD edges, target
ring state and the expanded detail panels. The SDL smoke captures the same
five presentation states and exercises nameplate, body and rail activation,
cancellation, playback and stale-intent recovery.

- Local screenshot pairs: `root/native/out/u4-visual-evidence/u4-parity-pairs-02/`
  (web left, SDL right). Individual browser captures and measured layout data
  are in `u4-parity-web-02/`; SDL captures are in `u4-parity-native-02/`.
- Local root regression: 3,321 passed and 121 subtests passed. The separate
  web run passed 119 tests; the JavaScript run passed 83 tests. These counts
  are not combined.
- All four presentation CTests, content validation, Python compilation,
  browser build, U4 browser interaction/recovery proof, and SDL smoke passed.
  The visual proof passed for both browser presentations at all three sizes.
- Shared UI identity:
  `bcf7e11956f1b7805d04656cf18b9c692269b8968d0ed0be775e5aa27dc3b4f2`.
- WASM SHA-256:
  `a0aa755cb52859fa9c103857ddd0f2b2dc7f7b1744ba9f6d5210bf628ff5bc10`.
- Windows Release executable SHA-256:
  `0442f60bbf55652c81298ec6eb1d3d5801438af2fdeee4193cb4eb5d8d905698`.
- Android debug APK SHA-256:
  `e4ee92fb5bb2d867d182ba387f7306d8ec62f0f300e711773e710ea768139c92`.
  Both ABIs passed the embedded UI identity check. The APK verifies with the
  existing playtest certificate
  `28122567124d96208740f9cf8e8902026276cdf774443bd87c2d7856d1222daa`.

This is a local, uncommitted candidate. Physical Android acceptance and hosted
qualification remain outstanding; no U5 or publication is implied.

### U4 scene-ring and initiative correction

The target ring is drawn only in the scene, behind the selected actor and
below the HUD. The shared projection still supplies the same target identity
and geometry. The current initiative actor is highlighted in gold, bold and
underlined from the authoritative current-actor ID; other actors retain their
ordinary styling.

- The focused C++ checks cover intersecting HUD/ring geometry and changing or
  clearing the current actor. All four CTests and the 18 focused Node tests
  passed.
- The browser visual proof passed at 1280x720, 800x450 and 2048x922. The
  browser interaction/recovery proof and SDL target, intent, playback and
  stale-refresh smoke also passed.
- Matched screenshots are in
  `root/native/out/u4-visual-evidence/u4-parity-pairs-03/` (web left, SDL
  right). Individual captures are in `u4-parity-web-03/` and
  `u4-parity-native-03/` under the same evidence directory.
- Shared UI identity: `347d4c4dcdac879f6b62c41623cecb631e643fe946482a7934e8258b08bdd862`.
- WASM SHA-256: `fe8421dabb450c0cff4316fa06408e6de16ce08121f7b435d0614f03f8fa24b9`.
- Windows Release executable SHA-256:
  `0a51da3d16ea37102cafdf82c90cb2c023ba3462f437a03aa947167a91870ad9`.
- Android debug APK SHA-256:
  `59d2329345cbe8dca36ac5a14f3c0becaeeafc13f57e336fc30d1a3182fdb221`.
  Both ABIs passed the embedded UI identity check. The APK verifies with
  the existing playtest certificate
  `28122567124d96208740f9cf8e8902026276cdf774443bd87c2d7856d1222daa`.

The earlier full regression results above remain historical evidence; the
correction does not change Python gameplay or persistence. Physical Android
acceptance remains pending. This candidate is not committed or published.

### U4 floating nameplate removal

Combat no longer draws floating actor labels. The target rail and detail
panels retain names, and body hit regions still use the shared target binding.
The gold ring is the only scene selection cue; it follows targeting focus or
the selected ability target and clears when leaving those stages.

The native ring is drawn after scene layers and below the HUD using a thin
geometry outline, so it remains visible at small viewport scales. The SDL
proof checks rendered gold pixels during Targeting as well as target identity,
body and rail activation, cancellation, playback and stale-intent recovery.
The expanded panel may cover the scene decal; the ring is not painted over HUD
text.

- Browser visual proofs passed for both graphical paths at 1280x720, 800x450
  and 2048x922. Captures are in
  `root/native/out/u4-visual-evidence/u4-no-nameplates-web-08/` and
  `u4-no-nameplates-native-08/`.
- The focused portable UI suite passed 18 tests. The four presentation CTests
  and the earlier full regression results remain recorded above.
- Android native compilation passed for arm64-v8a and x86_64. This check did
  not package or sign a new APK.
- This is a local correction. Physical Android acceptance and publication
  remain pending; earlier APK hashes do not identify this revised scene code.

### U4 scene damage feedback

Playback projects ordered result events into short-lived scene labels at the
recipient's anchor. Ordinary damage is white, Mana damage is blue, Super
damage is yellow and misses show MISS. Separate recipients retain separate labels.
The labels rise and
fade, while the compact Skip control, scene selection ring and initiative HUD
remain available. The browser's non-portable compatibility projection is
checked against the shared C++ projection.

The result projection carries the authored move's resource classification,
including zero-cost Mana moves. It does not change combat resolution, save
data or persistence. The old playback result rail is not drawn.

- Local paired browser/SDL captures: `root/native/out/u4-feedback-pairs-03/`
  at 800x450, 1280x720 and 2048x922. Individual captures are in
  `u4-feedback-visual-web-02/` and `u4-feedback-native-captures-04/` under
  `root/native/out/`.
- Full root regression: 3,249 passed and 3 subtests passed. The focused
  battle-operation tests, 19 Node tests, four CTests, SDL playback smoke and
  browser combat/recovery proof also passed.
- Windows Release executable SHA-256:
  `01df67224558fb2351c99f3c25ed4b96549f38ddbb12a049f507e2717405a759`.
- Android compiled both ABIs and passed the packaged UI identity check.
  The unsigned APK SHA-256 is
  `d345ad47af8f92c5d438d4ad2f98109fa99cd7a1a7f5215eeddfbd6b9bbcc834`.
  Signature verification confirms it is unsigned.
- Android packaging requires the permanent playtest signing key. The local
  build environment did not provide that key; no replacement signer or
  publication was used. Physical acceptance remains pending.

The artifact-only signing workflow can produce a pinned Android APK without
updating the rolling release. Physical acceptance remains pending.

## U5 retirement candidate

The candidate starts from `62536537fdad475657f4b548f70dd7e083dd42bf`.
The shared battle layout already handles combat before the support layout is
entered. The unreachable combat grid and HUD in `dd_ui.cpp` were removed,
along with their unused combined text and order projections in
`dd_battle.hpp`. Structured combat data, target binding, scene feedback and
the shared layout remain authoritative for portable presentation.

The browser no longer builds a hidden Classic battle interface while the
portable surface owns combat. Classic is still rendered for explicit Classic
selection and on fallback. Shared UI failures now expose a visible
compatibility notice; the SDL host retains its existing compatibility controls
and latches a failed route surface until the next applicable transition.
Legacy browser renderers and SDL drawing paths remain because they serve
Classic, unsupported screens, recovery and opt-out builds. Scene rendering,
accessibility input and Python gameplay and persistence are not retired.

### Local qualification

- Root regression: 3,321 passed. Web regression: 119 passed. All 84 Node tests
  and nine native CTests passed. Content validation and Python compilation
  passed.
- The Chromium/Pyodide startup, overworld and combat proofs passed, as did
  the U5 ownership/failure proof. The latter checks that hidden Classic combat
  is not constructed during portable ownership and that a forced shared UI
  load failure exposes working compatibility controls without a duplicate
  battle submission.
- SDL startup, overworld and combat smoke passed. Matched browser/SDL captures
  at 800x450, 1280x720 and 2048x922 are in
  `root/native/out/u5-web-final-02/` and `root/native/out/u5-sdl-final-02/`.
  These local build artifacts are not tracked.
- The signed APK was exercised on an isolated API 35 emulator through title,
  selection, Approach, targeting, ability selection and a combat result.
  Physical Android interaction was not tested for this candidate.
- Shared UI identity:
  `9b65f145fa9a4ce3ce016101f1943a4509faa190f2406c6ccd8fbbda7beaf917`.
- WASM SHA-256:
  `1a118b28bfbd82d456512b408be901bdfd812aa8f0580161a8c6c399f3f5570e`.
- Windows Release executable SHA-256:
  `40a78a017fc63a09b6bd0e19d5d983fd191afec7615d48bd4ccd2e002e50b011`.
- Android debug APK SHA-256:
  `afb8ead86e1676185c36d40c3bed8682e3c318884845e470e2ada69bc4e840da`.
  Both ABIs contain the shared UI identity. The APK verifies against the
  permanent playtest certificate
  `28122567124d96208740f9cf8e8902026276cdf774443bd87c2d7856d1222daa`.

This is an uncommitted local candidate. Hosted qualification, physical
acceptance, U6 and final NP7 qualification are not implied.

### U5 compatibility handoff hardening

The native host releases pointer capture before a failed shared surface is
unmounted. If synchronization fails during an input event, that event and the
interrupted gesture's release cannot activate compatibility controls. A new
press can deliberately use the compatibility controls. The compatibility
notice remains visible independently of ordinary status messages.

Native failure latches are scoped to startup, combat and overworld. Startup
clears on entering a game, combat clears after leaving combat, and overworld
clears on leaving the supported route surface for combat, story or startup.
A renderer-device reset also permits a fresh shared-surface attempt. Browser
notices are scoped to the failed surface and clear when a healthy shared
surface renders or the failed surface is exited.

The disposable SDL handoff proof exercises startup and combat with mouse and
touch, including failure during input synchronization and painting. It checks
that interrupted gestures make no Python requests or profile changes, that
Back remains usable and that a subsequent deliberate compatibility action
is submitted once. The Chromium/Pyodide handoff proof exercises the equivalent
failure paths, Classic escape, scoped notices and storage preservation.

Local qualification passed the SDL handoff, startup, overworld and battle
proofs and all nine native CTests, including legacy playback. The rebuilt
browser passed the handoff, U5 ownership, startup, overworld and U4 combat
proofs. All 84 Node tests and the patch whitespace check passed. The earlier
full Python and web results above remain historical evidence; no new Android
package or physical-device acceptance is claimed for this correction.
