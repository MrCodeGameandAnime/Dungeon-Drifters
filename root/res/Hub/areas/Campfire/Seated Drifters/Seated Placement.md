# Campfire seated sprite placement

This directory contains the character-side campfire handoff. The 16 transparent stills and their 16 eight-frame idle sheets are in the existing character `base` folders. Their paths and per-seat registration are in [Seated Placement.json](Seated%20Placement.json). Paths in the JSON are relative to `root/res`.

## Draw order and placement

Use the 1920 × 1080 Hub scene. Draw the camp plate, then the still flame or the animated environment tracks, then the two rear slots and the two front slots. Skip the entire character pass for any vacant slot. The original stools are already in the camp plate. [Environment placement](../Animations/Animation%20Placement.md)

Choose the asset for the character and its occupied slot. The JSON records the source cell size, seat pivot, scene seat, offset, drawn size, and rounded draw origin for each assignment. Draw origin is the scene seat plus the offset minus the scaled local pivot. Use the supplied rounded origin at native resolution and scale the complete scene for display.

The character PNGs contain the figure and carried gear only. The previews draw a soft contact shadow at each visible boot contact from the JSON before compositing that sprite. Use a dark warm ellipse at each contact, 28 × 6 scene px in a rear slot or 40 × 8 px in a front slot, at about one-third opacity with a 2 px blur. Branoc's front poses have only one exposed boot contact.

## Timing

Each sheet is a 4 × 2 grid. Extract cells in row-major order, numbered 1 through 8, at 320 ms per frame. Loop frames 1–8. Read `start_frame` for each character's phase. Use its matching still for reduced motion. The loops use subtle head movement. The seat, legs, hands and gear stay anchored.

## Review

- [Four occupied seats at 1080p](Four-Seat%20Fit.png)
- [All 16 character and seat assignments](All%20Seat%20Combinations.png)
- [720p populated loop with the environment tracks](Populated%20Loop.webp)
- [Partial party with two vacant seats](Partial%20Party%20Preview.png)

The fit sheet rotates the four Drifters across the four slots. In some placements Branoc's foreground sword overlaps a rear character's gear or robe in projection. The seat-pair review found no overlap over rear faces. The animated preview covers one seating permutation. The remaining permutations have still fit coverage and have not been individually played back.
