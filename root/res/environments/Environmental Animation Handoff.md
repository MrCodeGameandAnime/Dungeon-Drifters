# Environmental animation graphical implementation handoff

Use the [animation placement register](Environmental%20Animation%20Placements.json), [asset inventory](Environmental%20Animation%20Inventory.md), and [regional animated galleries](Environmental%20Animation%20Gallery.md). The register is review and transfer data for graphical implementation.

## Registration and rendering

- Use 1920 × 1080 authored coordinates from a top-left origin. Load the RGBA sheet cells in row-major order with four columns. Frame indexes in the register are 1-based. Draw a cell at each placement’s stated top-left and fitted dimensions. This position already accounts for the source anchor, so apply the anchor only when starting from a world-space anchor instead.
- Draw the permanent plate and the named static support stack first, then the environmental animations in listed back-to-front order, followed by actors and combat VFX. Draw the named independent foreground last. Existing static masters remain available as still compositions. Use the specified clean plates whenever an authored overlay is replaced.
- Use alpha compositing at the documented scale, opacity, and tint. In the fitted effect rectangle apply the local polygon for Well Refuge, Dry Archive Ledge, or Curator Archive Court. Keep the mask independent of the background. The review moves only the highlights or air inside those bounds.
- Keep scheduled environment playback independent of combat turns, actor idles, attack effects, and menus. Use the recorded initial offsets for the review. Vary phases between repeated instances when practical. Keep one active instance per listed placement and one of each of smoke, flame, and embers for a fire.
- Keep native PNG sheets for placement, alpha and timing. GIFs are indexed-color review media with reduced scene resolution and held character art. The animated master stays a static composition plus registered effects.

## Room states

| State | Treatment |
| --- | --- |
| Woodland Rest fire | Use the clean pit and original steady local bounce, then smoke, flame and embers. Omit the static flame. Disable the other fire layers as a group for an unlit presentation. |
| Upper Stone Galleries and Supported Workings recovery | The recovery variant uses a clean base, cropped static fire support, and shared campfire trio at 0.69 scale. Omit the original combined Rest Light Kit. The combat variant retains the entrance dust treatment independently. |
| Deep Refuge | Prefer the supplied fire state for lit Rest playback. The clean Background is usable for an unlit state. |
| Ritual Clearing | Replace the still residue in the battle presentation. Keep residue animation off in recovery. |
| Fractured Ceiling Chamber | Play one ambient dust burst with 12 frames at 190 ms, followed by an optional randomized 10–20 s clear gap. The review uses a 12 s gap. The burst carries no rocks, damage, or gameplay telegraph. |
| Well Refuge | Draw the ripple treatment only when the separate Ancient Well is shown. Suppress the still Well Reflection while this treatment runs. |
| Flooded Arcades and Curator Archive Court | Use the unmodified clean Background and omit Peripheral Ripples or Water Sheen respectively. Retain painted stationary reflections. |
| Dungeon Entrance and Ashen Vault | Replace the documented still mist or haze layer. Independent gameplay and discovery props keep their own eligibility and placement. |

## Open graphical and sprite work

The offline previews do not exercise the engine, game transitions, responsive HUD or platform frame pacing. Confirm real-time layer compositing, playback during pause and transition, frame cadence, and coordinate changes under viewport scaling. Qualify the narrower layouts with their own camera and HUD safe areas. Consider texture upload capacity only during platform implementation.

Six late-campaign battle sprite sets are still pending. Those are Reliquary Sentinel, Brine Oracle, Drowned Stalker, Ashbound Hound, Tidebound Curator, and Ashen Regent. Late galleries show the available Drifters and layout references. Complete enemy silhouettes, attack paths, and simultaneous enemy-VFX review when the canonical battle assets are available. Battle Standard playback belongs to its gameplay presentation and stays outside this library.

