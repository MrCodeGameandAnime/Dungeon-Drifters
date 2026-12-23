# P6 R4 adoption assessment

**Disposition: REVISE.** No integrated finalist is qualified. Keep the production
defaults and the original browser loader. The Windows deadline policy is a
screening lead, not an adoption decision.

## Evidence and scope

The control is `58aab418b54740f3c02490b255e6f9e91fc6b85d`. R4.1-R4.4 were
published through `5c8b1f705f438608db6dcc4a0625f2276a688ec7`. The following
diagnostics were collected on a later **uncommitted working state**, not on that
commit or on a clean release candidate. The reports identify the tracked delta,
untracked files and code and artifact hashes. Their source fingerprint must not
be treated as a qualified commit.

- [Selection](p6-r4-evidence/finalist.json) and [decision](p6-r4-evidence/decision-a.json)
- [Windows screen](p6-r4-evidence/screen-windows.json)
- [Browser preflight](p6-r4-evidence/screen-browser.json)

The assessment produced identical decision hashes on two runs; expected exit
status is 1 for REVISE. The preflight stopped after a confirmed failure instead
of running the full browser matrix. The local browser diagnostic changes and
screening tools are not yet committed; the evidence is diagnostic, not a
reproducible clean-SHA qualification.

## Results

Windows completed 60 real journeys and 50 action probes: five paired rounds,
two starters and six arms. Deadline passed the screen; visible failed the
two-refresh active-block limit for both starters. Deadline/full pose ratios
were 0.293 (95% interval 0.282-0.302) for Branoc and 0.383 (0.333-0.391) for
Zhaivra. These are software timings, not physical display measurements.
The full control used its historical diagnostic budget, not a matched-memory
candidate budget. The native visual, live, parity and mutation checks passed.

Both browser candidates fell back on the Branoc journey. With the fixed
256 MiB budget, the visible frame or the overlap with the previous frame
exceeded the limit: examples include 299,073,024 bytes at Warrior Pair and
365,873,664 bytes at the Shaman Pair frame swap, against 268,435,456 bytes.
These are logical reservations, not measured GPU memory. Increasing the budget
was not accepted as a correction. The browser has no screened finalist.

## Remaining gates

The cold runner was stopped before producing qualification evidence; it repeated
full journeys for individual action measurements. Warm pacing, endurance,
physical Android, DualSense and calibrated external video remain unqualified.
The R4.3 APK build is not physical-device evidence. No production adoption or
issue closure is claimed.

The smallest next step is to correct browser residency at the existing budget,
then screen the changed browser path. Reuse already valid native diagnostics
where their source and artifacts still match; bind any final qualification to a
clean committed candidate. Replace the redundant cold journey loop with a
bounded first-scene/first-action measurement before running cold qualification.
Keep #60 and #62 open for owner review.

The subsequent [experimental browser checkpoint](p6-r4-experiment-checkpoint.md)
records the bounded residency correction and isolated action checks. It does
not change this assessment's adoption disposition.

The [native pacing checkpoint](p6-r4-native-pacing.md) records the later
focused wait traces and stopped paired warm run. Native functional and fault
results remain valid within their tested scope; pacing remains REVISE.
