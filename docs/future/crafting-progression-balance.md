# Crafting Progression Balance Review

**Status:** Explicitly deferred from M9 on 2026-12-14; remains an independent balance campaign. No tuning or implementation is authorized.
**Captured:** 2026-12-05
**Source baseline:** `695609f45e09b1a741606581330a05186f5601c0`

## Purpose

Capture the observed pace of the party-wide weapon Crafting progression for a
future balance review. The current awards make Crafting levels rise quickly
relative to signature-weapon slot progress. This is a finding to evaluate, not
an approved change or a declaration that the current behavior is defective.

B2 was accepted and closed by the owner on 2026-12-12. This note remains a
separate balance campaign; it does not reopen B2, add work to the completed
B2.5 review, authorize another B2 measurement, reopen sealed M8.2 values, or
authorize gameplay changes. Any tuning or implementation requires its own
authorization.

## Current Rules

`PartyState` owns one shared `crafting_experience`; its derived level is shared
across the party. Level 1 starts at 0 XP, each additional level requires 10
cumulative XP, and Level 100 is capped at 990 XP. The level thresholds are
linear rather than progressively increasing.

Successful actions award:

| Action | Crafting XP | Levels gained below the cap |
| --- | ---: | ---: |
| Craft and install a component | 10 | 1 |
| Grade I weapon improvement | 20 | 2 |
| Grade II weapon improvement | 30 | 3 |
| Grade III weapon improvement | 40 | 4 |
| Grade IV weapon improvement | 50 | 5 |

Component crafting awards 10 XP under the sealed M8.2 contract. Improvement
awards are authored by material grade. XP is awarded after successful material
spending and the corresponding operation; rejected or unsuccessful operations
do not award it. Dismantling and Tier V attempts award no Crafting XP. Alchemy
and Enchanting use separate progression.

Sources: [`PartyState`](../../root/src/app/game/party_state.py),
[`WeaponProgressionService`](../../root/src/app/game/weapon_progression.py),
[`weapon_progression_spec.py`](../../root/src/app/content/weapon_progression_spec.py),
and the [M8.2 weapon-grade contract](../current/milestones/m8-02-weapon-grade-expansion.md).

## Pace Observations

| Crafting level | XP required |
| ---: | ---: |
| 1 | 0 |
| 25 | 240 |
| 50 | 490 |
| 75 | 740 |
| 100 | 990 |

The fixed threshold combines with increasing XP awards: each Grade IV
improvement grants five levels, while an ordinary component craft grants one.
Crafting level also improves the weapon-improvement roll distribution and the
chance of receiving a second material when dismantling eligible items.

Two scale checks illustrate the relationship between level and weapon quality:

- The 48 M8 Grade II-IV component recipes award 480 XP if each is successfully
  crafted once: Level 49, before any slot improvements. This is a cumulative
  upper-scope example, not an estimate of what every player will craft.
- Four slots each need at least five successful Grade I improvements to reach
  25 progress, because an improvement adds at most five points. That is a
  minimum of 20 improvements and 400 XP, or Level 41, even on the fastest
  possible roll sequence. Lower rolls require more actions and therefore award
  still more XP while the slots catch up.
- From 25 to 50 progress, the fastest path requires at least 20 Grade II
  improvements across the four slots. Combined with the 20 Grade I improvements,
  that is 1,000 XP before the Level 100 cap is applied. On this minimum-action
  path, the party reaches the Crafting cap by the time all four slots reach 50;
  with smaller rolls, the cap may arrive earlier relative to slot progress.

These comparisons suggest that Crafting level may cease to be a meaningful
quality-gate constraint well before the weapon slots are complete. Materials,
floor unlocks, and slot progress may be the actual constraints. This is a
source-based projection, not a claim about a typical player's material supply
or observed campaign outcomes.

## Future Review Questions

A separately authorized review should measure the Crafting-level distribution
against successful improvement actions, material availability, slot progress,
grade unlocks, and dismantling. It should compare possible tuning locations
without assuming which one is correct:

- Improvement XP awards by material grade.
- The cumulative level-threshold curve.
- The level bands for improvement rolls and dismantling benefits.

Changing the 10-XP M8 component-crafting award would reopen an explicitly
approved M8.2 value and requires owner approval. Repeated crafting of a
component remains permitted when it is not currently installed and the authored
materials are spent; no lifetime crafting limit may be inferred from this note.

Keep weapon Crafting separate from Alchemy, Enchanting, and character Growth
Points. Do not change the 3-GP-per-level rule, authored enemy content, rewards,
economy, or any gameplay values as part of recording this candidate.
