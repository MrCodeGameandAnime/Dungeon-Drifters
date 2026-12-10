# Gloomfang Ravager Animation Timings

Read frames left to right and then top to bottom. All cells are 832 × 640 px. Base and effect cells share the ground pivot (416, 514) measured from the top-left of the cell. Keep a common source scale and apply world travel to that pivot.

| Asset | Grid | Frames | Durations (ms) | Playback |
| --- | --- | ---: | --- | --- |
| [Combat Idle](base/Combat%20Idle.png) | 3 × 2 | 6 | 180, 160, 120, 210, 160, 170 | 1,000 ms loop |
| [Gloomfang Rend](base/Gloomfang%20Rend.png) | 3 × 2 | 6 | 100, 150, 90, 60, 120, 150 | 670 ms |
| [Gloomfang Rend trail](vfx/Gloomfang%20Rend.png) | 2 × 2 | 4 | 40, 60, 60, 40 | 200 ms |
| [Savage Pounce](base/Savage%20Pounce.png) | 4 × 2 | 8 | 90, 130, 140, 80, 50, 120, 140, 170 | 920 ms |
| [Savage Pounce landing dust](vfx/Savage%20Pounce.png) | 2 × 2 | 4 | 40, 60, 60, 40 | 200 ms |
| [Predator’s Fury](base/Predator%27s%20Fury.png) | 4 × 2 | 8 | 100, 130, 130, 90, 70, 140, 130, 160 | 950 ms |
| [Damage Reaction](base/Damage%20Reaction.png) | 2 × 2 | 4 | 60, 110, 130, 140 | 440 ms |
| [Defeat](base/Defeat.png) | 3 × 2 | 6 | 100, 130, 160, 200, 260, hold | 850 ms before final hold |
| [Combat Approach](base/Combat%20Approach.png) | 4 × 2 | 8 | 90, 100, 100, 100, 100, 100, 100, 120 | 810 ms with one stride cycle |
| [Combat Return](base/Combat%20Return.png) | 4 × 2 | 8 | 100, 120, 110, 110, 110, 110, 120, 130 | 910 ms with one stride cycle |

- **Combat Idle** loops all frames. The lower contact pixels stay fixed through shifts in the shoulders, mane and tail. Frame 1 is the shared ready pose.
- **Gloomfang Rend** winds up on frame 2 and strikes with the near paw on frame 4 at +340 ms. The supporting paws set the presentation baseline while the extended near paw rakes forward toward the camera. The trail starts at +300 ms, peaks at +340 ms, and clears on frame 4 at +460 ms. The base ends in ready.
- **Savage Pounce** loads on frames 2–3, launches on frame 4, extends in the air on frame 5, and lands into its visual strike on frame 6 at +490 ms. Typical review lift in source pixels above the pivot for frames 1–8 is 0, 0, 0, 34, 85, 0, 0, 0. Apply lift once to the base sprite and control horizontal travel externally. The illustrative preview moves during frames 4–6. Dust uses the ground pivot, starts at +450 ms with a clear frame, first appears at landing +490 ms, and clears at +610 ms.
- **Predator’s Fury** braces, rears its jaws, and drives into one grounded snapping bite on frame 5 at +450 ms. The final pose returns to Combat Idle. The silhouette carries the strike.
- **Damage Reaction** peaks on frame 2 and joins Combat Idle at frame 4.
- **Defeat** holds frame 6 indefinitely. Frames 5–6 use the settled pose. The review GIF encodes the final hold as 2,400 ms.
- **Combat Approach** enters on frames 1–2 (190 ms), repeats 3–6 (400 ms per cycle), and plants on 7–8 (220 ms). Move the pivot left during the gait.
- **Combat Return** turns away on frame 2, walks forward right during frames 3–6 (440 ms per cycle), then turns back on frames 7–8 to face left. Keep the entry and exit turns in place.

Strike times and example distances are presentation cues. The engine controls movement, impact, and damage.
