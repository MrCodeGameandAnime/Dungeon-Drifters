# Ready Up Drifter sprite placement

This is the party-art package for the Ready Up Chamber. The four standing poses come from the same canonical artwork used in the chamber's Party Clearance reference. Each character has one transparent standing master, an eight-frame RGBA idle sheet, and a matching static fallback. The same assets serve all four party positions. The animation moves a small area around the head, with different motion and phase per character. Footwear, weapons, and clothing below the head stay fixed.

[Party asset manifest](Animation.json) · [Portal placement and timing](../Animations/Animation%20Placement.md)

## Formation on the 1920 × 1080 canvas

| Slot | Ground anchor | Depth scale | Draw order |
| --- | --- | ---: | ---: |
| Rear left | (510, 850) | 0.93 | 1 |
| Rear right | (1410, 850) | 0.93 | 2 |
| Front left | (775, 972) | 1.00 | 3 |
| Front right | (1145, 972) | 1.00 | 4 |

Any Drifter can use any slot. Use each sprite's native facing and the placement listed for the selected slot. Each entry provides its scale, drawn size, and integer origin. The origin is the slot anchor minus the scaled local ground pivot. Scale the assembled view as a unit for 720p or other resolutions. Branoc is 326 scene pixels tall at front depth. The others are 272–280 pixels tall at that depth.

Composite the portal current and motes, then the departure overlay when active, then the chamber plate. Below the sprites, draw a small soft contact shadow at each listed contact coordinate. The review uses a dark blue-black ellipse with an approximately 2 px blur. Draw the rear pair and then the front pair. Skip the sprite and its shadow for any empty slot. The RGB mix in the manifest is optional cyan fill applied per sprite during composition. It changes color only and preserves character alpha.

## Timing and departure

Extract an eight-frame, 4 × 2 grid in row-major order using the per-character cell dimensions. The sheet uses zero-based indices. Frames last 320 ms and the complete 0–7 loop is 2.56 s. Use the manifest's character phase offset or the standalone still for reduced motion.

The preview keeps the party in formation and runs both idle clocks through the existing 960 ms portal departure overlay. The departure file has 640 ms of lead-in and 960 ms of recovery. The same portal and standing anchors apply through that overlay. Game state, graphics orchestration, and the scene transition sit with Graphics X.

## Review files

- [Full party idle at 720p](Full%20Party%20Idle.webp)
- [Full party departure at 720p](Party%20Departure%20Preview.webp)
- [1080p four-party composition](Full%20Party%201080p.png) and [720p still](Full%20Party%20720p.png)
- [Formation validation](Formation%20Validation.png), with each character shown in each slot
- [One-, two-, and three-Drifter previews](Partial%20Parties.png)

All 16 character-slot fits were checked, including silhouette clearance between different characters in different slots and against the portal aperture. The animated previews show the example party from the manifest. Other party assignments were qualified for positioning as stills.

