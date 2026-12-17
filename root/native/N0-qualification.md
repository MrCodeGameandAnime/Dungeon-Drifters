# Native N0 qualification record

**Disposition: ready for owner review.** The Windows and physical Android
diagnostic hosts passed the shared gameplay and recovery checks. This is not a
game release or authorization to start N1. Standalone probe variability is
recorded below; the prescribed matrix passed, but supplemental runs were not
uniformly stable.

## Baseline and artifacts

- Branch: `native`; base: `f530e17fe78592ad952b9f6d8875212beb73a8de`.
- Embedded MicroPython v1.29.0: upstream
  `0fd6c573ea815774668bbb16b8e197c8822368b2`.
- Windows diagnostic executable SHA-256:
  `3123FC3D608A8BCC95A62CDFF437A68D1A6AA1D05FAE1BF96E99A7C7CD9BC362`.
- The 30-minute Android soak used APK SHA-256
  `AE1DE6F1E7FC70FE89944796BF13F4FF14B4F2794CFB07B797DD4B441E74BC4C`
  and source manifest SHA-256
  `35A3C8D6A456CB827D59D46449E4F8D1B6E28ECFAAD048A454A0633AA052C262`.
- The supplemental Android inventory and story checks used APK SHA-256
  `A019F9D3F272077893095D70AE95F8B51033BDA9ADF3129054F8A91198C7F8C9`
  and manifest SHA-256
  `9A90F906518E52381928EF614C77BE83D8DE36910473A6B7103FA478ED676911`.
  The Python manifests differ only by the added diagnostic
  `diagnostics/extended_stress.py`; the APK also adds a diagnostic launch flag.
  The production Python runtime and original soak workload are unchanged.
- Windows: Clang 11.0.1, MSVC linker 14.51.36231, CMake 4.3.1-msvc1,
  Ninja, CPython 3.14.6 and pytest 9.2.0. Android: physical arm64-v8a,
  Android 15/API 35, SDK 34, build tools 35.0.0, NDK 27.0.12077973,
  CMake 3.22.1, JDK 17 and Gradle 8.11.1. No device identifiers are recorded.
- The diagnostic hosts use a 32 MiB heap. This does not change the separate
  standalone probe's 1488/1216 KiB profiles. The pinned standalone executable
  is v1.29.0, 488,960 bytes, SHA-256
  `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.

## Behavior and qualification

- Windows CTest: 3/3. The CPython, Windows embedded and physical Android
  reference traces matched at 17 checkpoints after normalizing generated
  UUIDs only. A changed-reward negative control failed at the changed
  checkpoint. This is a seeded diagnostic journey, not exhaustive campaign
  equivalence.
- Real session operations covered rejected stale and duplicate intents,
  ordered results, settlement, failed saves, retry, restore and a subsequent
  encounter. Fresh-process cross-reads passed between CPython, Windows and
  Android. Android also passed a missing-module recovery check and a retained
  battle settlement failure, repeated failure and successful retry without
  replay or duplicate rewards. Windows bridge tests covered forced collection
  and undersized response buffers without resubmitting the operation.
- Supplemental inventory and story checks passed on both embedded hosts:
  20 inventory/save/restore iterations with 20 item types, and 20 repeated
  pair/archive entry and cancellation iterations followed by archive completion
  and duplicate prevention. These are synthetic valid fixtures, not campaign
  progression evidence. They ran separately from the 30-minute soak.
- Full root pytest: 3,226 passed. Web pytest: 114 passed. Content validation,
  compilation, browser build and full Playwright smoke passed. Earlier smoke
  attempts included a missing local browser path and a local Chromium
  `ERR_NO_BUFFER_SPACE`; the final retry passed. No hosted CI, PostgreSQL or
  migration-service qualification was run for this local native branch.
- Embedded compatibility changes replace starred list construction and
  `str.removeprefix` in save validation with equivalent portable operations.
  No save schema, game rules or reward policy changed.

## Resource measurements

| Measurement | Windows | Physical Android |
| --- | ---: | ---: |
| Soak sessions | 1,065 | 1,328 |
| Elapsed seconds | 1,800.17 | 1,801 |
| Warm retained bytes | 2,025,632 | 2,053,024 |
| Final retained bytes | 2,025,632 | 2,053,088 |
| Max sampled retained bytes | 2,054,976 | 2,053,088 |
| Sampled pending-result / pre-GC max used bytes | 2,054,976 | 9,445,600 |
| Minimum sampled post-GC largest free block | 28,823,168 | unavailable |
| GC count / max observed pause (us) | 37,670 / 1,465,790 | 1,329 / 44,544 |
| Sampled stack bytes | 384 | 4,400 |
| Process measurement | 9,510,912 peak working set; 51,109,888 private bytes | 11,263,344 native heap; 38,697 KiB PSS |
| Request latency median / p95 / max (ms) | 84.80 / 179.70 / 1,893.78 | unavailable |

Windows made 18,835 requests. Its largest-free value is the minimum of
per-request samples; Android's final largest free block was 25,137,600 bytes,
not a minimum. The heap and stack values are samples, not true high-water
marks. Android uses an in-VM workload and differs from the Windows
per-request forced collection, so pause, peak and process values are not
directly comparable. Android latency tails and allocation-request sizes for
successful runs were not measured. The soaks exercise four starters, battle
settlement and save failures/reload; inventory and story stress were separate
targeted runs. No production performance budget is inferred.

## Standalone MicroPython

The prescribed `runtime_qualification_matrix.py` run reported native and
forced-overlay CPython PASS, semantic parity PASS, 1488 KiB stable 3/3 and
1216 KiB expected limit 3/3 (`CLOSURE_COMPLETE`). Thresholds were not changed.
The original failed matrix and all supplemental runs remain in the evidence
folder. Supplemental batches showed variability: one matched comparison at
ordinary paths was baseline 3/3 and candidate 2/3 at 1488 KiB; another was
baseline 1/3 and candidate 2/3. A deliberately longer identical source path
gave baseline 2/3 and candidate 0/3. Failures requested 472 or 584 bytes at
Floor III/expedition probes. All supplemental 1216 KiB runs reached the
expected memory limit. The long-path comparison also failed on the baseline;
these results do not establish that the candidate is universally stable or
isolate a single cause. No selective reruns replace the failed evidence.

## Reproduction

See [README.md](README.md) for builds. From the repository root, use the
appropriate Python, host, package and pinned executable paths:

```powershell
Push-Location root
try {
    & $python -m pytest -q
    & $python -m pytest web_tests -q
    & $python -m tools.validate_content
    & $python -m compileall -q src tests web_tests tools native/python native/tests
    & $python tools/build_browser_site.py --output $site
    node web_tests/browser_smoke.mjs http://127.0.0.1:8765
} finally { Pop-Location }
ctest --test-dir root/native/out/windows-relocated --no-tests=error --output-on-failure
& $python root/native/tests/compare.py --host $hostExe --package $package --output $parityDir --android-log $androidTrace
& $python root/native/tests/qualify_bridge.py --host $hostExe --package $package
& $python root/native/tests/hub_stress.py --host $hostExe --package $package --iterations 20
& $python root/native/tools/extended_check.py --host $hostExe --package $package
& $python root/native/tests/soak.py --host $hostExe --package $package --sessions 100 --seconds 1800 --output $soakJson
& $python root/tools/runtime_qualification_matrix.py --python $python --micropython $pinnedMp
```

For Android, launch the debug activity with `--ez soak true` and extract its
private trace after completion. Use `device_cross_read.py make-stress --mode
inventory` or `--mode story` with `--ez extended true --es restore_b64` for
the supplemental checks. See the README for device and cross-read commands.
Raw synthetic traces, failed runs and tool logs are retained outside Git in
`native-n0/N0-20261216-2203` under the shared project scratch folder.
