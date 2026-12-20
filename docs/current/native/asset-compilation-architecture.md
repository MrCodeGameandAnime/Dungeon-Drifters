# Runtime asset compilation architecture

**Status:** Proposed enhancement; investigation and opt-in qualification only.  
**Scope:** Portable presentation resource delivery for browser, Windows SDL and Android SDL.  
**Related:** [Portable presentation architecture](portable-presentation-architecture.md), [P6 execution plan](p6-presentation-resource-management.md), [P6 qualification](p6-qualification.md), [#60](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/60).

## Problem and evidence

P0–P5 demonstrated shared presentation evaluation in native C++ and WebAssembly within the bounded proof. P6 established that the current resource path does not meet the adoption budgets. Moving work from scene initialization to playback is insufficient.

The P6 attribution run identified PNG decoding as the largest exclusive SDL startup span (approximately 384 ms), followed by renderer creation (61 ms), SDL initialization (50 ms), window creation (41 ms), texture upload (40 ms) and file reads (13 ms). These are diagnostic spans from a sampled run, not a universal workload model. Browser startup must be attributed separately; overlapping spans cannot be summed.

| P6 matched metric | Control | Rejected candidate |
| --- | ---: | ---: |
| Browser historical scene ready | 291.5 ms | 376.8 ms |
| Browser historical interaction | 535.1 ms | 620.7 ms |
| Windows hidden scene ready | 453.9 ms | 422.1 ms |
| Windows hidden interaction | 494.6 ms | 569.0 ms |
| Windows logical texture bytes | 62,630,400 | 73,025,248 |

The candidate exceeded the original 10% historical interaction and logical texture budgets. Logical texture bytes do not establish actual GPU residency. P5 warm SDL frame p95 was 16.693 ms for both implementations; evaluator sample/bridge p95 was 0.0052 ms in that workload. The result supports investigating resource delivery without replacing the evaluator. The rejected P6 resource and startup-overlap patches remain evidence, not production changes.

## Objective

Preserve canonical artwork and authored presentation behavior while reducing the cost of supplying renderer-ready resources. Generate reproducible runtime asset representations, expose their resource identity and placement metadata through a versioned manifest, and let each host schedule loading and residency against a measured budget.

This is distinct from the existing presentation compiler: the presentation compiler establishes what is drawn, where and when; an asset compiler prepares the pixels and resource layout needed to draw it. Neither owns gameplay.

```text
Canonical artwork + authored clip / scene definitions
                        |
             Asset analysis and compilation
                        |
           Versioned resource manifest + packs
                        |
    Shared presentation evaluator -> render packets
                        |
    Host resource scheduler -> ready texture / image handles
                        |
              Browser painter / SDL backend
```

## Ownership and contracts

| Component | Responsibility |
| --- | --- |
| Canonical source | Original RGBA artwork, sprite sheets, environmental layers, authoring metadata and stable identifiers |
| Build-time asset compiler | Analyze, validate and generate target artifacts; record source-to-runtime mappings and resource costs |
| Presentation compiler and evaluator | Resolve canonical clip/frame IDs, time, logical geometry, anchors, visibility, ordering and dependencies |
| Host resource manager | Resolve artifacts, verify integrity, read/decode, stage uploads, own/cache renderer resources, cancel and release |
| Painter / SDL backend | Consume ready resources and render packets; apply viewport transforms and platform-specific drawing |

The evaluator must not acquire file, network, image-codec or GPU dependencies. The resource manager must not author independent movement, frame selection, hit timing or gameplay behavior. Runtime draw paths must not block on unplanned filesystem/network I/O or trigger an unbounded decode.

### Manifest

The exact schema is an investigation deliverable, not a committed ABI. Evaluate the minimum needed fields:

- Version, source catalog identity, target profile, tool/configuration identity and artifact sizes/digests.
- Stable logical resource and frame IDs; deterministic lookup to target artifact, subrectangle, dimensions, pixel/alpha representation and sampling requirements.
- Original logical frame bounds, trim offset and registration transform. Preserve pivots, anchors, ground contacts, masks, attachment points and movement footprints.
- Resource/pack dependencies, estimated decoded and upload bytes, compatible fallback and content provenance. Shared frames may reference the same physical resource; do not duplicate merely because their asset IDs differ.
- Explicit compatibility and failure handling for manifest, bundle, target format, version or integrity mismatch.

The build must be reproducible from canonical inputs. Cache keys must include content identity and output-affecting options. Do not publish machine-specific paths. Validate all references and bounds, and reject unsupported formats rather than silently altering appearance. Keep verified execution and packaged reload behavior, including the #61 regression coverage.

## Candidate experiments

Evaluate independently against the same frozen P6 controls. Reject a transformation without measured benefit, rather than adopting a new format on principle.

| Candidate | Question to answer |
| --- | --- |
| Source and decode inventory | Which assets dominate encoded bytes, decoded area, decode time and first-use deadlines? |
| Ownership/deduplication audit | Which legacy/proof handles share immutable pixels? Which physical allocations are duplicate, necessary or unused? |
| Lossless transparent trimming | How much decoded area and residency can be removed while preserving the full logical frame and registration? |
| Atlas / sheet restructuring | Can independently required clips or environmental layers avoid decoding a much larger unused sheet? Measure upload count, padding, sampling bleed and residency granularity. |
| Pre-decoded or faster runtime representations | Does moving decode work to the build reduce end-to-end latency after accounting for disk/network transfer, package size, copy cost and upload cost? |
| Target-appropriate texture formats | Can supported compressed or native-ready formats improve runtime cost without unacceptable alpha, sampling, visual or compatibility changes? |
| Scene/common packs and indexed manifests | Does partitioning reduce cold startup and travel costs without unnecessary duplication, version skew or overfetch? |
| Scheduled decoding and uploads | Can the host meet deadlines with bounded background work and renderer-safe uploads, without moving the stall into first interaction? |

Compressed formats, binary packs and new dependencies are optional hypotheses. Establish actual decoding and rendering support on each target before selecting them. Any lossy transformation requires separate visual acceptance; do not replace or modify canonical masters.

## Resource lifetime

Use per-resource identity and actual first-use dependencies to distinguish immediate, upcoming and conditional work. Start with the existing bounded evaluator dependency query; add temporal queries only if measurements establish the need.

- Coalesce in-flight requests and reuse identical immutable resources when backend generation, format and decode options permit. Account for encoded buffers, decoded surfaces, temporary copies, in-flight uploads and renderer allocations separately.
- Pin visible and scheduled resources with explicit lifetime ownership. Reserve bytes before scheduling work, release unused surfaces and handles, evict only unpinned resources, and cancel stale generation work exactly once.
- Keep renderer-thread-sensitive operations in the correct host execution context. Enforce bounded decode/upload work, restore visible resources after surface/device reset, and test scene disposal and retry.
- Preserve the last accepted authoritative state on missing resources or fallback. Never resubmit a gameplay command to recover presentation; never silently switch evaluators partway through an accepted beat.

## Investigation and qualification sequence

1. Freeze the current P6 controls, runtime/artifact identities and original workload boundaries. Inventory actual source, decoded, uploaded and resident bytes per resource. Attribute browser initialization independently from SDL decode and upload.
2. Compare resource owners, clip IDs, hashes and handles across the legacy and opt-in paths. Quantify duplicate, unused and required allocations before changing cache policy.
3. Run offline compilation experiments on the existing bounded melee, projectile and environmental cases. Record encoded size, decoded area, wall-clock build time, read/decode/upload costs, memory and visual differences for each candidate.
4. Select the smallest beneficial representation and mapping contract. Integrate only an opt-in adapter and bounded resource scheduler; retain canonical assets and the control path.
5. Compare the same authored edit through every target. Verify timestamp-based frame selection, pivots, anchors, effects, timing, layering, alpha, terminal events and layout. Reject deliberately altered registration, missing dependencies, malformed manifests and failed resource ownership.
6. Repeat P6 performance, lifecycle, parity, fault, warm and soak qualification using matched immutable controls, fresh processes where required, identical interaction boundaries and raw evidence. Include broader resource coverage and physical Android/controller qualification; never substitute emulation or scripted input for physical evidence.

## Acceptance

- Preserve all P0–P5 correctness coverage and the existing P6 acceptance contract. Keep original historical cold scene, interaction, first-action, warm frame, process-memory, logical-texture and retained-memory limits; do not redefine the measured interval or move work outside the clock to manufacture a pass.
- The original 10% regression ceiling remains binding wherever specified by P6. For new target/expanded workloads, establish measured budgets and controls before choosing an optimization. Report latency distributions, sample counts, confidence intervals, package/transfer size, decode and upload costs, peak and retained memory, logical texture bytes and actual GPU counters when available.
- Demonstrate deterministic compilation and stable IDs, no canonical artwork changes, preserved logical coordinates and visually acceptable output. Verify packaged offline/reload, integrity rejection, failure recovery, resource release, scene travel, cancellation, eviction and reset.
- Preserve gameplay, save schema, result ordering and settlement. Retain the closed #58, #59 and #61 regression checks. Track any independent defects separately.
- Complete the outstanding P6.4–P6.6 performance, lifecycle and physical qualification. The existing proof accepts only bounded action/scene coverage; fallback during a full Approach journey is not evidence of full shared-evaluator playback.
- Report PROCEED, REVISE or HOLD against the pinned P6 qualification gates. Keep production defaults unchanged until explicit adoption approval. No console support or campaign-wide migration is established by this enhancement.

## Reuse boundary

Build-time pixel preparation, deterministic resource manifests, resource identity, dependency scheduling, budgets and lifetime interfaces are candidates for later 404 Engine extraction. Dungeon Drifters owns authored artwork, gameplay event interpretation, content bindings and visual acceptance. Platform hosts own renderer resources and native services.

Do not extract a new engine or introduce an editor as part of this work. Validate the pipeline within Dungeon Drifters first; broader reuse remains subject to a second consumer.

## Resource policy and architectural invariants

Gameplay authority, shared presentation evaluation and semantics, timely
preparation, predictable playback, valid ownership, bounded memory, correct
disposal, no unintended accumulation and cross-platform functionality remain
architectural requirements. Hard budgets, soft gates, lookahead, concurrency,
retention and eviction parameters are configurable host policies. Establish
them with representative workloads and measured platform capabilities rather
than treating one experimental ceiling as a universal engine constraint.

Browser, Windows, Android and future consoles may use different budgets.
Account separately for visible working sets, preparation overlap, process and
GPU overhead, and operating headroom. The Dungeon Approach alone cannot
establish the final campaign budget. Historical qualification thresholds and
production defaults remain in force until explicitly replaced by qualified
values. See [P6 R4 budget isolation](p6-r4-resource-budget-isolation.md) for the
single-action 512 MiB experiment and its limits.
