# Venomfang Spider Animation Timings

Frames are numbered from 1 in row-major order. Each cell is 832 × 640 px with a ground pivot at (416, 514), measured from the cell’s top-left corner. Use a common source scale for base and effect sheets.

| Asset | Grid | Frames | Frame durations (ms) | Duration |
| --- | --- | ---: | --- | --- |
| [Combat Idle](base/Combat%20Idle.png) | 3 × 2 | 6 | 180, 170, 110, 210, 170, 180 | 1,020 ms per loop |
| [Fang Pierce](base/Fang%20Pierce.png) | 3 × 2 | 6 | 90, 130, 70, 50, 100, 140 | 580 ms |
| [Venomous Lunge](base/Venomous%20Lunge.png) | 4 × 2 | 8 | 100, 100, 130, 90, 60, 120, 140, 150 | 890 ms |
| [Venomous Lunge VFX](vfx/Venomous%20Lunge.png) | 2 × 2 | 4 | 40, 60, 60, 40 | 200 ms |
| [Damage Reaction](base/Damage%20Reaction.png) | 2 × 2 | 4 | 60, 90, 110, 120 | 380 ms |
| [Defeat](base/Defeat.png) | 3 × 2 | 6 | 80, 120, 140, 190, 240, hold | 770 ms to final hold |
| [Combat Approach](base/Combat%20Approach.png) | 4 × 2 | 8 | 90, 100, 100, 100, 100, 100, 100, 110 | 800 ms with one stride cycle |
| [Combat Return](base/Combat%20Return.png) | 4 × 2 | 8 | 100, 130, 110, 110, 110, 110, 130, 140 | 940 ms with one stride cycle |

- **Combat Idle** loops frames 1–6. Foot contacts are fixed. The abdomen breathes and the fangs twitch in the master silhouette. Frame 1 is the shared ready pose.
- **Fang Pierce** plays once. The single downward fang strike starts on frame 4 at +290 ms, then pulls back into the ready pose on frame 6.
- **Venomous Lunge** plays once. Frames 2–3 coil, frame 4 extends, and frame 5 is the visual strike at +420 ms. Frame 6 catches the weight and frames 7–8 return to ready. Keep the pivot on the ground. Movement distances are renderer-controlled.
- **Venomous Lunge VFX** plays once at +380 ms using the common pivot. Frame 2 peaks at +420 ms with the fangs. Frame 4 clears at +540 ms. The small venom accent is presentation artwork.
- **Damage Reaction** peaks on frame 2 and returns to Combat Idle frame 1 through its final pose.
- **Defeat** holds frame 6 indefinitely. Frames 5 and 6 share the settled pose. The review GIF encodes a 2,400 ms final hold.
- **Combat Approach** enters on frames 1–2 (190 ms), repeats frames 3–6 as needed (400 ms per cycle), and settles on frames 7–8 (210 ms). Move the world pivot left during the repeated stride phase.
- **Combat Return** starts facing left and pivots away in frame 2. Frames 3–6 walk forward toward screen right (440 ms per cycle). Move the world pivot right during the stride phase. Frames 7–8 turn back into the left-facing ready pose.

The attack timing and effect cues describe presentation. The headless engine controls combat, travel and damage.
