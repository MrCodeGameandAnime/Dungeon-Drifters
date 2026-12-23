# Native experiments: release disposition

## Scope and baseline

The packaged comparison uses the declared source
`7d2e4f92b9775d74528f8aa2523d652130297897`. The subsequent native delta
through `c7966496866aa2f9410522d0f6735a1c29304dad` changes the smoke-only
pacing probe and its parser/tests, not the Release gameplay or rendering
implementation. Later 404 CLI changes are independently governed.
The shared baseline `c3c14119bc4431259f9612814f3d861086ad482d` passed
[hosted Tests](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/51381975928).
That run predates the observer additions described here.

Gameplay authority, save schema, canonical art and production defaults remain
unchanged. Graphical scope ends at first Hub arrival. Experimental resource
budgets and acceptance thresholds are unchanged.

## Packaged configurations

All three Windows Release builds use game-manifest SHA-256
`30f1c45de50edb012e20dcddcb739be1aa21926679b785a5cd425da47480df2e`.
Each packaged executable matched its associated build output, and all 563 data
files in each package matched the manifest with no extra files. The Release
CMake cache recorded the flags below. This is a build-output/cache association,
not a signed source-to-binary attestation.

An independent Git-blob comparison of the exported build tree matched all 1,278
present tracked `root/` files to the declared commit. The export omitted 427
files in development tests, web and profile-service directories; none of the
native or game-data source files differed. This checks the source export, not
whether a compiler produced the executable from it.

| Configuration | Proof / resource experiment | Executable SHA-256 |
|---|---|---|
| V1 established | OFF / OFF | `d4263242ffeaefb96a43b4cb58c1011d82c391e97bc8297cbdab0a5aef1d2ca7` |
| V2 shared | ON / OFF | `a3fa273deed5aeaf18d5427a20ee9e55067f6390d5b57192d8b9b1c23c198f4a` |
| V3 deadline | ON / ON | `5fd838d359f5319af3807fd886b80e3dbfb5bd65aac9c54b5156f682adbbd5b7` |

V3's isolated launcher requests deadline policy, two workers, canonical assets,
one upload and the 256 MiB budget; speculative P3 is not enabled. A requested
policy and build flags do not alone prove effective runtime behavior. Each
launcher uses its own profile directory. Direct executable launches bypass
that isolation and, for V3, the launcher's process-local environment.

## Comparative evidence

| Configuration | Owner playtest observations | Interpretation |
|---|---|---|
| V1 | Visually janky compared with V2; no obvious Goblin Lord startup delay reported. | Established fallback, not equivalent visual quality. |
| V2 | Target ring and corrected animations were appreciated; some Goblin Lord action startup delay; save, close and load worked. | Visual improvement, but higher measured process memory. |
| V3 | No obvious Goblin Lord startup delay; possible delay during actions, not confidently distinguished from authored timing; save, close and load worked. | Lower sampled memory than V2, but the historical pacing gate remains incomplete. |

These are owner observations, not calibrated timing measurements. They do not
establish exhaustive action coverage, physical input latency or production
release qualification. Existing functional and persistence evidence remains in
[GAME-QUALIFICATION.md](../../../root/native/GAME-QUALIFICATION.md); its source,
configuration and hardware limitations still apply.

### Matched packaged Goblin Lord observation

One focused run per build used the same Branoc save payload and first offered
attack. The original save envelopes differed only in their creation timestamp.
The generator now fixes that metadata for reproducible future fixtures. A
separate check validated the generated profile through the canonical envelope
parser; the generator does not invoke the parser. The three runs were not
randomized or repeated as a timing qualification.

| Build | First observed nonblank | OS peak working set | Working set after 30 s idle |
|---|---:|---:|---:|
| V1 | 2,711 ms | 302.1 MiB | 240.5 MiB |
| V2 | 3,000 ms | 714.0 MiB | 373.1 MiB |
| V3 | 2,834 ms | 395.3 MiB | 302.7 MiB |

Idle values are from separate bounded runs. The V3 idle run peaked at 503.5 MiB,
showing variation. These are process working sets, not GPU residency or logical
resource reservations. The first nonblank observation is not a cold-start
qualification. Captures add overhead. All three entered the encounter and
accepted the first offer; reviewed frames show playback. V3's automatic
scene-change detector was inconclusive because its idle-noise threshold was
high. No input-to-pose or action-completion percentile is established.

Both V2 and V3 exceeded 1.10x V1's process-memory measurements on this
workload; V3 used less memory than V2. The historical gate is defined for the
original workload, so these observations do not establish failure of the
proof-matched historical memory gate or replace qualification. V2 prepares and
pins the proof's dependencies together;
V3 reduces that working set using its resource owner, but its logical 256 MiB
budget is not a process-memory cap. V3's runtime log confirmed deadline,
canonical, two workers, one upload and 256 MiB, with no reported fallback or
timeout in the observed run.

The historical [native pacing record](p6-r4-native-pacing.md) retains failed
and incomplete comparisons. Its original and deadline paths differ at the final
held frame; only seven matched actions were collected per 60-second run rather
than the required 100 actions per arm across five paired runs. The earlier
538 ms gap is not attributable to resource waits from that trace. Neither a
short sample nor a successful visual launch satisfies that contract. The
experimental target is not automatically a product release blocker.

## External observer

The development-only observer captures visible desktop pixels and records
monotonic capture intervals, process memory and controlled inputs. It stops
if the launched process loses foreground. The scenario generator creates
isolated profiles from the authoritative seeded fixture. Provenance checks bind
the package executable and verified data inventory to the declared Release cache. An observed
pixel change is only a candidate response: idle animation can also change
pixels, so saved frames must be reviewed for the intended action and return to
an actionable state. Sampling and capture add overhead; neither measures GPU
presentation timestamps or physical controller latency.

Run from the repository root on an interactive Windows desktop with Python and
Pillow installed. Use new output directories and disposable profiles:

~~~powershell
python root/native/tests_game/packaged_provenance.py --variant shared `
  --source-sha 7d2e4f92b9775d74528f8aa2523d652130297897 `
  --cache $cache --built-exe $builtExe --packaged-exe $exe --output $provenance
python root/native/tests_game/packaged_scenarios.py --variant shared `
  --encounter goblin-lord --output $scenarioDir
python root/native/tests_game/packaged_observer.py --variant shared `
  --exe $exe --provenance $provenance --scenario "$scenarioDir/scenario.json" `
  --profile "$scenarioDir/profile.json" --output $captureDir --allow-focus --manual-focus --idle-ms 30000
~~~

The observer requires exclusive foreground interaction for the duration.
It waits for an idle desktop before launch. If Windows refuses automatic
activation, `--manual-focus` allows the operator to focus the game window
within 90 seconds. Without that option a denied activation stops the run.
The observer attaches its own console only when none exists, so SDL can write
to redirected stderr on Windows. It hides only a console it allocated itself.
The Windows synthetic test covers the SDL console-attachment and WriteFile path.
A missing deadline marker is an inconclusive policy check, not a pass. Do not
interpret an unverified capture as evidence that the intended policy was active.
No debugger is attached to timed runs.

Focused observer tests: `python -B -m unittest discover -s root/native/tests_game -p 'test_packaged_*.py' -v`
(11 passed). The full native Python test discovery passed 19 tests, including
those eleven. Pillow is required for live capture; image tests skip if it is
unavailable. The observer waits for an idle desktop and never sends input to a
different foreground process. Earlier focus attempts stopped without sending
input. Runtime fallback, timeout and worker errors are rejected. The shared
Release client has no positive renderer marker; its configuration is established
by the cache, package and visual evidence, not an emitted marker.
The local evidence folder is `Native Comparison Evidence-5c9641c45a1943e391bc205055585eb8`
under the Dungeon Drifters scratch area. Raw frames remain local to avoid
committing large captures. Report SHA-256 values:

| Capture | SHA-256 |
|---|---|
| `capture-original-keyboard` | `8dc774934174b81985cc958698447b4ae0eb516f19361bd99b6f64ec027f3df4` |
| `capture-shared-keyboard` | `485ec57a124f999cc088a2137ec85d49b93867ab9bc3af357f96e25f353cc176` |
| `capture-deadline-keyboard` | `2257dee82a20dc680a9fc1203f2a9b187b9dcb7eb4ed370ea36102d7bbbd4a` |
| `capture-original-retention-1798046517322` | `f2bb2bb1e5961f2039dcc1bac520a16a80803b824e91b0632788e53228c4e526` |
| `capture-shared-retention-1798046431629` | `efabef71c8fabf6bd947c3a0600cf971b35a0ffd0bb30698334d9f897e773b00` |
| `capture-deadline-retention-1798046628701` | `ae329fdbae3305fb4fc6888b52557d7488076f2d44cc5a7332f7b0d612c5f3ea` |

The earlier title/route diagnostic, including all 109 byte-verified copied
files, is preserved in `V1-diagnostic`. It did not verify an attack.

## Closure checklist

| Requirement | Disposition |
|---|---|
| Artifact identity and Release selectors | Three package/build-output hash matches; same game manifest. |
| Gameplay, persistence and profile isolation | Historical functional checks and owner save/reload observations retained; no gameplay change. |
| Presentation correctness | Owner observations and reviewed action frames support playback; no exhaustive automated semantic or timing pass is claimed. |
| Responsive packaged comparison | Matched single-action captures completed visually; V3's pixel detector was inconclusive. No calibrated latency ranking. |
| Pacing and resource experiment | Not qualified against historical experimental thresholds; memory screening and pacing do not justify adoption. |
| Android | Owner reported touch, restart and resume working; signed upgrade remains deferred. Newton owns CLI packaging, not physical qualification. |
| Packaging and distribution | Windows artifacts inspected; no release publication or protected-branch change. |
| Independent review | Bacon reviewed the observer; runtime failure markers, dependency preflight and fixture reproducibility were corrected. Source attestation and positive V2 runtime marking remain limitations. |

**Selection:** retain V1 as the established release baseline. V2 improved the
owner's visual experience, but its observed process memory is substantially
higher; V3 reduces that cost without meeting the historical pacing contract.
Neither experiment has sufficient evidence for adoption. Preserve both paths
and their evidence without changing production defaults. This closes the
configuration selection, not a new production release or platform seal.
Production signing and physical Android upgrade remain separate. Keep #60 and
#62 open for their separately governed dispositions.
