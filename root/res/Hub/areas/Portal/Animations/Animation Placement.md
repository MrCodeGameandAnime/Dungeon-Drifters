# Ready Up chamber portal animation

The portal uses a 1920 × 1080 canvas with a top-left origin. For static or reduced-motion display, draw the [complete master](../../hub_portal.png) by itself. Drawing the [registered energy](../../hub_portal_energy.png) at (0, 0), then the [chamber](../../hub_portal_chamber.png) at the same origin, reconstructs the master exactly in decoded RGB.

## Placement and timing

Draw in the order below, using normal source-over compositing. Each local sheet cell is 448 × 424, with top left at (736, 202), pivot at (224, 212), and opacity 1. Read cells in row-major order with zero-based indices. Alpha is already constrained to the supplied [mask](../../hub_portal_mask.png). Composite the chamber above the effects and the party and controls above that. Scale or crop the finished composition as a unit.

| Order | Track | Sheet grid | Frames and timing | Start index | Playback |
| --- | --- | --- | --- | ---: | --- |
| 1 | [Interior Current](Interior%20Current.png) | 8 × 8 | 64 × 80 ms, 5.12 s | 0 | Loop |
| 2 | [Motes](Motes.png) | 8 × 4 | 32 × 80 ms, 2.56 s | 5 | Independent loop |
| 3 | [Departure](Departure.png) | 4 × 3 | 12 × 80 ms, 960 ms | 0 | One-shot overlay |
| 4 | Chamber | Full canvas | Static | 0 | Foreground |

Each interior cell includes a continuous opaque energy bed wherever the mask is open. The outer band and the center retain the still colors. The chamber supplies the baked cyan lip, light shafts, amber lanterns, and reflections. Spill remains static. All tracks use the proposed durations.

## Departure and reduced motion

Start the presentation overlay only when existing client state confirms departure. Selection alone leaves idle running. Continue the idle and mote clocks underneath the shot. Frame 0 and frame 11 of the departure overlay are transparent. At the end or on interruption, remove the overlay and display the current idle phase. The master alone supplies the static fallback. The asset package defines presentation cues and does not require a new gameplay event.

The [departure preview](Departure%20Preview.gif) plays once. Its 2.56 seconds include 640 ms of idle lead-in, the 960 ms overlay, and 960 ms of idle recovery.

## Review

- [Portal detail](Portal%20Detail.gif) at native aperture scale and [full chamber](Chamber%20Preview.gif) at 1280 × 720 each encode 64 frames at 80 ms.
- Source reconstruction is pixel-identical in decoded RGB. All animated frames, including departure, preserve every pixel outside the aperture mask. The lossless frames keep the mask continuously covered, the outer energy band fixed, and alpha clear of the sheet borders.
- Departure was checked at five idle start phases. Transparent endpoints match the running idle exactly. Simulated interruptions at three cue frames return to the current idle with no residual overlay.
- [Party clearance](Party%20Clearance.png) uses the four available canonical Drifter sprites at provisional foreground anchors, checked at 1920 × 1080 and 1280 × 720. Runtime party spacing, UI clearance, and the client hookup remain for integration.

[Animation manifest](Animation.json)

