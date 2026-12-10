# Burrowmaw Animation Timings

Read frames left to right, then top to bottom. All cells are 960 × 704 px. The common ground pivot is (480, 570) measured from the top-left of each cell. Use the same scale and pivot for all base and VFX sheets.

| Asset | Grid | Frames | Frame durations (ms) | Playback |
| --- | --- | ---: | --- | --- |
| [Combat Idle](base/Combat%20Idle.png) | 3 × 2 | 6 | 220, 190, 140, 240, 190, 200 | 1,180 ms loop |
| [Crushing Jaws](base/Crushing%20Jaws.png) | 3 × 2 | 6 | 100, 150, 100, 60, 130, 160 | 700 ms |
| [Tremor Slam](base/Tremor%20Slam.png) | 4 × 2 | 8 | 110, 130, 160, 200, 70, 150, 150, 180 | 1,150 ms |
| [Tremor Slam ground burst](vfx/Tremor%20Slam.png) | 2 × 2 | 4 | 40, 60, 60, 40 | 200 ms |
| [Abyssal Rend](base/Abyssal%20Rend.png) | 4 × 2 | 8 | 100, 140, 170, 110, 80, 140, 150, 180 | 1,070 ms |
| [Abyssal Rend trail](vfx/Abyssal%20Rend.png) | 2 × 2 | 4 | 40, 60, 60, 40 | 200 ms |
| [Devouring Charge](base/Devouring%20Charge.png) | 4 × 2 | 8 | 120, 170, 100, 110, 80, 150, 160, 180 | 1,070 ms |
| [Devouring Charge dust](vfx/Devouring%20Charge.png) | 2 × 2 | 4 | 40, 60, 60, 40 | 200 ms |
| [Damage Reaction](base/Damage%20Reaction.png) | 2 × 2 | 4 | 70, 120, 140, 150 | 480 ms |
| [Defeat](base/Defeat.png) | 3 × 2 | 6 | 100, 140, 170, 220, 260, hold | 890 ms before final hold |
| [Combat Approach](base/Combat%20Approach.png) | 4 × 2 | 8 | 100, 120, 120, 120, 120, 120, 110, 130 | 940 ms with one stride cycle |
| [Combat Return](base/Combat%20Return.png) | 4 × 2 | 8 | 110, 150, 130, 130, 130, 130, 150, 160 | 1,090 ms with one stride cycle |

- **Combat Idle** loops all six poses. The grounded paws stay planted as the rib plates, jaw and tail move. Frame 1 is the common ready pose.
- **Crushing Jaws** opens on windup and reaches forward into a single bite on frame 4 at +350 ms. Frame 6 returns to the idle pose. The closing maw carries the strike visually.
- **Tremor Slam** rises on frames 3–4 with rear paws grounded. The front paws crash down on frame 5 at +600 ms. Ground particles begin at +560 ms with a clear cell, appear at +600 ms, and clear at +720 ms. Frame 8 returns to idle.
- **Abyssal Rend** brings the near forepaw high and then down-left. Frame 5 at +520 ms is the visual strike. Start the trail at +480 ms so its strongest cell aligns to +520 ms. It clears at +640 ms. Frame 8 returns to idle.
- **Devouring Charge** coils in place in frames 1–2, then drives left during frames 3–6 from +290 to +730 ms. Movement is external and the frame-5 bite at +500 ms is the visual release. The dust starts at +460 ms with a clear cell, becomes visible at +500 ms, and clears at +620 ms. Frames 7–8 recover at the destination.
- **Damage Reaction** peaks on frame 2 and returns to idle on frame 4.
- **Defeat** plays frames 1–5, then holds frame 6 indefinitely. Frames 5 and 6 share the same settled pose. The review GIF encodes 2,400 ms for the final hold.
- **Combat Approach** enters on frames 1–2 (220 ms), repeats 3–6 forward to the left (480 ms per cycle), then plants in frames 7–8 (240 ms).
- **Combat Return** turns away on frame 2, walks forward right through 3–6 (520 ms per cycle), and turns back in place over 7–8 (310 ms) to match the left-facing idle.

The engine controls combat resolution and travel. The visual impact times and example preview distances describe presentation.
