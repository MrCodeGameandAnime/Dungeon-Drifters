# U3 Physical Android Presentation Correction

## Scope

This candidate corrects the responsive scene projection, branded startup and
Drifter selection presentation reported during physical Android playtesting.
U3 remains accepted for its functional scope. Combat migration remains U4;
physical acceptance of this correction is pending.

The shared scene viewport retains the authored 1920 x 1080 geometry. The
hosts cover the available output with the scene plate and project the authored
scene into the centered responsive viewport. Native hit testing uses the
inverse projection. The portable UI uses the window safe area independently
of the scene. Selection uses the authored Hub Portal scene, with a static
plate for reduced motion. Card layout adapts to the available UI dimensions.
Startup retains the existing logo and profile authorization flow.

No gameplay, authored content, save schema, combat balance or production
default changes are included.

## Source and artifact identity

The candidate is an uncommitted working tree on `native-experiments`, based on
`fa3bd38cd0057831cd7c669da41180b3edc3555b`.

| Identity | SHA-256 |
| --- | --- |
| Tracked `git diff --binary HEAD --` | `9EDC3CE9D2BA9C2D6587A165E7BE1AA168C69C35BCF074755AB25EC82A6CFE45` |
| New `root/tests_graphics/portable_ui_viewport_proof.mjs` | `359A0CDD2D8B6A3D910F9EE4F41CBF8E4ECA521048535048DE88A0E9292F7624` |
| Shared UI build identity | `5cc4e0ce57f0a8f00324ac8a7499062dba84a3f2c863b151bb847eb0b5361e46` |
| Windows Release executable | `952D4EBD95BE32CB7F06E712EE4280A8C0AAE51394DC8A4D04A6FD3D17032019` |
| Android debug APK | `AEE044A395989A052FDD3084523353CDBA50128EE9406D97C964261E46E50677` |
| Portable UI WASM | `CA08153A02DD8E39B59F29BE9587E60D0416FA7BB888F85769C92247A8F2B67B` |

The tracked diff digest identifies the U3 changes before the playtest
publication tooling was added. It excludes this record and the separately
hashed new viewport proof.

The APK passed `verifyPortableUiApk` and Android signature verification with
the debug certificate (SHA-256
`a5e813ae3cdd4aedd783c6edf78ed2aca43055290deac450c2d93af087fa02d3`).
This is a debug playtest artifact, not a production-signed release.

## Qualification

| Check | Result |
| --- | --- |
| Shared projection and compiler tests | 6 passed, 63 subtests passed |
| Focused Node UI and glyph tests | 21 passed |
| Native CTest | 4 passed |
| Windows Release startup, confirmation, save, continue and options smoke | Pass |
| Chromium and Edge Pyodide startup and viewport proofs | Pass |
| Windows captures at 1280 x 720, 1280 x 800 and 2048 x 922 | Pass |
| Android debug build, shared UI identity and signature | Pass |
| Isolated API 35 emulator selection and touch | Pass at 16:9, 16:10 and 20:9 |
| `git diff --check` | Pass |

The emulator was launched read-only and stopped after the check. A constrained
16:9 safe area exposed a missing title logo; the shared title layout was
adjusted and the final APK was rebuilt and checked. The final Android captures
cover all three requested sizes. Separate selection captures show the portal
changing frames and a touch changing the selected Drifter. The physical
2048 x 922 device, including its actual cutouts and touch behavior, still
requires owner verification.

Focused checks included `python -m pytest -q
root/presentation/tests/test_compiler.py`,
`node --test root/web/play/woodland/portable_ui.test.mjs
root/tests_graphics/portable_ui_glyph_digest.test.mjs`, the four native
CTest cases, Windows `--ui-startup-proof` and `--ui-overworld-proof`,
the Chromium viewport proof, and Gradle `:app:assembleDebug
:app:verifyPortableUiApk`.

Local build and capture outputs:

- Windows: `root/native/out/u3-viewport-candidate-01/windows/DungeonDrifters.exe`
- APK: `root/native/out/android-portable-ui/u3-viewport-candidate-01/app/outputs/apk/debug/app-debug.apk`
- Captures: `root/native/out/u3-viewport-candidate-01/captures/`
- Final Android selection and title captures: `captures/android-emulator/`
  under the candidate output directory.

These outputs are candidate evidence. The rolling playtest is published after
hosted qualification for physical review; physical acceptance remains pending.
