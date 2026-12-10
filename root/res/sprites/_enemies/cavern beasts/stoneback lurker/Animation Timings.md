# Stoneback Lurker Animation Timings

Read frames left to right and then top to bottom. All frame cells are 832 × 640 px. Base and effect cells share a ground pivot at (416, 514), measured from the cell’s top-left corner. Use one source scale and apply world travel to the pivot.

| Asset | Grid | Frames | Durations (ms) | Playback |
| --- | --- | ---: | --- | --- |
| [Combat Idle](base/Combat%20Idle.png) | 3 × 2 | 6 | 220, 180, 130, 220, 180, 180 | 1,110 ms loop |
| [Carapace Bash](base/Carapace%20Bash.png) | 3 × 2 | 6 | 100, 160, 100, 60, 130, 160 | 710 ms |
| [Carapace Bash chips](vfx/Carapace%20Bash.png) | 2 × 2 | 4 | 40, 60, 60, 40 | 200 ms |
| [Crushing Roll](base/Crushing%20Roll.png) | 4 × 2 | 8 | 100, 150, 140, 110, 110, 110, 160, 160 | 1,040 ms |
| [Crushing Roll dust](vfx/Crushing%20Roll.png) | 2 × 2 | 4 | 40, 60, 60, 40 | 200 ms |
| [Defend](base/Defend.png) | 3 × 2 | 6 | 100, 140, 180, hold, 140, 160 | 420 ms entry, 300 ms exit |
| [Damage Reaction](base/Damage%20Reaction.png) | 2 × 2 | 4 | 60, 110, 130, 140 | 440 ms |
| [Defeat](base/Defeat.png) | 3 × 2 | 6 | 100, 130, 160, 200, 260, hold | 850 ms before final hold |
| [Combat Approach](base/Combat%20Approach.png) | 4 × 2 | 8 | 100, 120, 120, 120, 120, 120, 100, 130 | 930 ms with one stride cycle |
| [Combat Return](base/Combat%20Return.png) | 4 × 2 | 8 | 110, 150, 130, 130, 130, 130, 150, 150 | 1,080 ms with one stride cycle |

- **Combat Idle** loops frames 1–6. Frame 1 is the common ready pose. The paws remain planted while the shell, mouth and tail shift with the breath.
- **Carapace Bash** plays once. Frame 4 is the tucked-shell impact at +360 ms. Stage the chips at +320 ms, with the strongest effect on frame 2 at the visual impact. Effect frame 4 clears at +480 ms. Base frame 6 joins idle.
- **Crushing Roll** coils on frames 2–3, rotates through the leftward travel on frames 4–6, uncurls on frame 7, and joins idle on frame 8. World movement is external. Apply the leftward traversal during frames 4–6 in presentation, from +390 to +720 ms. Frame 5 at +500 ms is the visual impact. The separate dust starts at +460 ms, peaks on its frame 2 at +500 ms, and clears at +620 ms.
- **Defend** plays frames 1–3 once, holds the tucked pose on frame 4 for the duration supplied by the game, then plays 5–6 at release and returns to idle. The timed GIF uses an 800 ms illustrative hold.
- **Damage Reaction** recoils on frames 1–2, rebalances on frame 3, and returns to idle on frame 4.
- **Defeat** holds frame 6 indefinitely. Frames 5 and 6 share the settled pose. The GIF displays the final frame for 2,400 ms then stops on it.
- **Combat Approach** enters on frames 1–2, repeats 3–6 while moving forward left (480 ms per cycle), and plants in frames 7–8. Frame 8 joins either attack or idle.
- **Combat Return** turns away on frame 2, repeats frames 3–6 while moving forward right (520 ms per cycle), then turns back into the shared idle pose over 7–8. Keep both turns in place.

Artwork cues and preview distances describe presentation. The engine controls combat resolution, defense duration and movement.
