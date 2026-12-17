# Native N0 | Qualification record

**Disposition: HOLD.** The Windows diagnostic host and shared gameplay journey
work. Android ARM64 has not been built or run on an authorized physical device;
N0 is not closed. No SDL3 presentation or distribution work is included.

## Reference

- Branch: `native`; base: `f530e17fe78592ad952b9f6d8875212beb73a8de`.
- Base tree: `f8fdb43d0ba1c2d19eb9183dedc1fdc0ef883523`.
- Embedded MicroPython v1.29.0: clean upstream commit
  `0fd6c573ea815774668bbb16b8e197c8822368b2`.
- Windows compiler: Clang 11.0.1, MSVC x64 linker 14.51.36231; CMake
  4.3.1-msvc1, Ninja, CPython 3.14.6, pytest 9.2.0. GNU Make 4.4.1-3
  package SHA-256 `AF0BDBA17F06FE037F0194069ADAA31A8FE45F1A11381501896AEA1FAE37BD5D`;
  executable SHA-256 `91B7E155590D59DB22E5EB0A3FFEEC6350149F70F9ED2C242D133E584EB72FEE`.
- Windows diagnostic executable SHA-256:
  `3123FC3D608A8BCC95A62CDFF437A68D1A6AA1D05FAE1BF96E99A7C7CD9BC362`.
- Final source-package manifest SHA-256:
  `6EC8F347ED6C56B9329D29837FABC246DEFEBDF8FD9332F81B6B6A22C5F17682`.
  The 32 MiB diagnostic heap and 512 KiB stack limit are host settings, not
  changes to the standalone probe thresholds.
- The separate, pinned standalone Windows executable is v1.29.0, 488,960
  bytes, SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.

## Windows and reference results

- CTest: 3/3 passed (VM lifecycle, missing import, allocation failure and recovery).
- CPython versus embedded MicroPython: 17 matching checkpoints, including a
  rejected stale intent, ordered result, duplicate request, failed save, retry,
  restore and next encounter. Only generated UUIDs are normalized; changing a
  gold value is rejected at the exact changed checkpoint. The test uses a
  seeded diagnostic RNG, not a claim of exhaustive campaign equivalence.
- The bridge cross-read synthetic saves in fresh CPython and embedded VM
  processes; stale/duplicate requests and failed-save retry passed. The VM
  retains output across forced collection and buffer resizing without replay.
- Hub stress: 20 iterations, 20 item types, 340 samples; maximum retained
  2,061,600 bytes and minimum sampled post-GC largest free block 28,313,248
  bytes. This uses an existing valid test Hub fixture, not a played campaign.
- Windows soak: 1,616 sessions, 28,584 requests, 1,800.46 seconds, four
  starting Drifters, battle settlement and failed-save/reload cycles. Warm and
  final retained heap were both 2,026,912 bytes; maximum sampled retained was
  2,056,256 bytes. The smallest sampled post-GC free block was 28,821,888
  bytes. The run preceded the test-helper extraction; the runtime package was
  byte-identical, and the extracted workload also passed a four-session check.
- Soak: 57,168 collections, maximum observed GC pause 820,087 microseconds;
  sampled stack 384 bytes, process peak working set 9,515,008 bytes and private
  bytes 51,179,520. Request latency median/p95/max was 50.62/132.87/1,796.31 ms.
  Other tests ran concurrently, and forced GC and measurement are included;
  these are not production performance budgets.
- Root pytest: 3,226 passed. Web pytest: 114 passed. Authored-content
  validation, compilation, browser build and cumulative Playwright smoke passed.
  No profile server or hosted CI qualification was run for this local branch.

The real embedded save path initially rejected starred list construction in
`save_document_relationships.py`. Replacing that expression with `extend`
preserves the same roster and validation; no save schema or gameplay rule changed.

## Standalone runtime comparison

The existing full matrix passed native and forced-overlay CPython and semantic
parity, but its 1488 KiB batch was **2/3**, so it stopped before the 1216 KiB
batch. This is not a fresh stable-profile pass. A separate 3-by-3 comparison
against an archive of the base and the candidate source produced:

| Source | 1488 KiB | 1216 KiB |
| --- | --- | --- |
| Base | 2/3 pass; one 584-byte `MemoryError` at Floor III probe | 3/3 expected limit |
| Candidate | 3/3 pass | 3/3 expected limit |

The separate batch does not erase the failed full-matrix result. No heap
thresholds were changed. Preserve all raw runs; repeat the full matrix before
claiming stable standalone qualification.

## Reproduction

See [README.md](README.md) for the pinned build and package commands. From the
repository root, with `$python`, `$hostExe`, `$package`, and `$pinnedMp` set to
the corresponding local executables and package:

```powershell
Push-Location root
try {
    & $python -m pytest -q -o cache_dir=native/out/pytest-cache
    & $python -m pytest -q web_tests -o cache_dir=native/out/pytest-cache
    & $python -m tools.validate_content
    & $python -m compileall -q src tests web_tests tools native/python native/tests
} finally { Pop-Location }
& $python root/native/tests/compare.py --host $hostExe --package $package --output root/native/out/evidence/parity
& $python root/native/tests/qualify_bridge.py --host $hostExe --package $package
& $python root/native/tests/hub_stress.py --host $hostExe --package $package --iterations 20
& $python root/native/tests/soak.py --host $hostExe --package $package --sessions 100 --seconds 1800 --output root/native/out/evidence/soak.json
& $python root/tools/runtime_qualification_matrix.py --python $python --micropython $pinnedMp
& $python root/native/tests/standalone_compare.py --tool root/tools/micropython_heap_sweep.py --micropython $pinnedMp --bootstrap root/tools/micropython_probe_bootstrap.py --baseline $baselineSrc --candidate root/src --output $newEvidenceDirectory
```

Run the site build and browser smoke as documented by the existing browser test
suite. Use a fresh output directory for each package and parity run. Raw logs
and the standalone comparison are retained in the shared scratchpad run
`native-n0/N0-20261216-2203`, not in Git.

## Android and remaining limits

The ARM64 diagnostic shell, manifest verification and device-soak entry point
are present. The portable device workload passed four short sessions in the
Windows embedded VM. Android SDK terms were not accepted and the required NDK
and CMake were not installed; no final APK or physical-device run exists.
The available device check found no authorized device. See the README for
installation, trace extraction and soak commands after authorization.

Windows heap samples are taken after collection with the response pending and
after it is copied. The original soak JSON field named
`sampled_pre_gc_max_used_bytes` is the former, not a true allocation peak.
Stack sampling is not a true stack high-water mark. The
separate Hub test does not cover repeated story-scene entry, and no physical
Android process, latency, fresh-process cross-read or soak evidence exists.
Resolve those gaps and the standalone matrix instability before N0 closure.
