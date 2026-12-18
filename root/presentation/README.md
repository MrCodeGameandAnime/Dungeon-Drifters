# Portable presentation proof

This is an opt-in, bounded renderer-neutral evaluator, not a gameplay engine. The
compiler reads the existing Woodland catalog and calls the existing environment
resolver and `actorLayout` at build time. Asset maps remain target-specific; the
bundle contains logical clip IDs, placement and timing, not file paths. The native
and Wasm builds use the same C++ source. The browser reference fixtures are never
generated from this evaluator.

## Build and test

From `root/`, use the pinned native `json.hpp` dependency from
`native/cmake/bootstrap-presentation.ps1` and an installed C++17 compiler, CMake,
Python and Node. Create a fresh output directory for each compiler run:

```powershell
python tools/build_presentation.py --output native/out/proof-bundle
cmake -S presentation -B native/out/proof -DDD_PROOF_BUNDLE="$PWD/native/out/proof-bundle/bundle.json"
cmake --build native/out/proof --config Release
ctest --test-dir native/out/proof -C Release --output-on-failure --no-tests=error
```

The source catalog and reference capture are authoritative. Do not update the
reference to make a candidate pass. Numeric clip indices are valid only for the
bundle digest that supplied them.

## ABI and ownership

`include/dd_present.h` is the C interface. `dd_load` validates a compiled JSON
bundle; `dd_prepare` copies a scene, roster and one event or ordered `events`
array. Each actor has `instance_id`, `content_id`, `side`, optional `alive` and
optional explicit `anchor`; otherwise the compiled formation is used. The host
must validate battle/batch identity before passing ordered events. Unsupported
content fails preparation rather than silently selecting a different scene.
Release plans before their bundle. Returned name/error strings are borrowed and
must not outlive their owner or the next failing call. Handles are single-threaded;
do not pass freed pointers.

`dd_sample` is read-only. Scene time drives ambience and idle clips; beat time
drives the ordered sequence. Both are unsigned milliseconds. A picture is 56 bytes:
four little-endian 32-bit fields (`id`, `clip`, `frame`, `order`), followed by
five 64-bit floating-point fields (`x`, `y`, `width`, `height`, `opacity`). Source
cells follow the bundle grid. `dd_advance` is the separate monotonic cue cursor:
the first call at zero includes zero-time cues, a short buffer does not advance,
and silent advancement consumes cues without emitting them. Cancellation
invalidates both operations. Hosts own generation, scheduling, drawing, input,
audio and fallback; none of these calls may submit a gameplay command.

`dd_required_clips` returns a sorted, unique, conservative list of clip IDs for
preloading a plan. A short buffer reports the required count without writing.
The list includes all clips the plan may sample, not just the first frame.

## Browser proof

Build into a new directory with Emscripten 7.0.5 at revision
`8a4769663e53a3b44b1da03809cb079b45e032a4` and the pinned `json.hpp`:

```powershell
python tools/build_presentation.py --output native/out/proof-bundle
python tools/build_presentation_wasm.py --sdk <emsdk> --bundle native/out/proof-bundle --output native/out/proof-wasm
```

Add `--site <fresh-built-site>` to opt in a disposable browser build. This copies
the verified package and adapter without changing the default scene selection.
Serve `.wasm` as `application/wasm`; the adapter resolves resources relative to
its module and checks package digests before instantiating. The existing scene
remains the fallback. Test from `root/`:

```powershell
node tests_graphics/presentation_wasm_smoke.mjs <built-site> native/out/proof-wasm <new-evidence-dir> --packaged
node tests_graphics/presentation_wasm_smoke.mjs <built-site> native/out/proof-wasm <new-evidence-dir>
```
