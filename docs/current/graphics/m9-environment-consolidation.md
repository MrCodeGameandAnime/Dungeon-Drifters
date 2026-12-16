# M9 environmental asset consolidation

The [environment manifest](../../../root/res/environments/environments.json) defines the full library. The [file and directory audit](m9-environment-asset-audit.csv) records the measured input, decoded RGBA fingerprints, production references, authoring dependencies, dispositions, and path mappings. This report records the consolidation and integration boundary.

## Measured results

| Metric | Before | After |
| --- | ---: | ---: |
| Environmental files in the active library | 120 | 71 |
| Active storage | 136.52 MiB | 81.98 MiB |
| Static PNGs | 80 | 58 |
| Exact redundant flattened images removed, cumulative | 0 | 13 |
| Shared animation sheets | 10 | 10 |
| Placement JSON files | 3 | 1 |
| Placement and animation handoff Markdown in the active library | 23 | 0 |
| Temporary review artifacts | 2 | 0 |
| Authored environment definitions in the library | 20 in the global register, plus 2 Rest packages | 22 in one manifest |
| Live Surface scenes in the browser catalog | 8 | 8 |

Active storage dropped by **57,184,936 bytes (54.54 MiB, 39.9%)**. This measures the working tree before and after consolidation. Archived source files and Git history are outside that measurement.

## Canonical artwork

The master is the default plate wherever effects can play over it. Four court and battlefield scenes use that approach. Their fixed scenery is already present in the master, and the separate backgrounds and supplies layers are preserved as archived authoring sources. Fractured Ceiling Chamber, Well Refuge, and Dry Archive Ledge also start from their canonical master and retain separately authored event or discovery artwork.

| Exception | Reason for retaining independent artwork |
| --- | --- |
| Woodland Road, Upper Stone Galleries, Supported Workings, and Deep Stone Galleries | Foreground pieces occlude actors and effects. The clean plate and registered foreground have distinct runtime positions in the stack. |
| Ritual Clearing and Final Approach | The original combat masters preserve the accepted stills. The clean plates supply the Rest variants and let combat suppress the baked residue or retain the removable barricade as appropriate. |
| Dungeon Entrance, Flooded Arcades, Curator Archive Court, and Ashen Vault scenes | The clean plate allows the shared effect to replace baked mist, ripples, sheen, or haze. The independent still layer preserves pixel-exact reconstruction of the accepted composition. The original Surface entrance master remains the canonical reference. |
| Woodland Rest and Deep Refuge | The clean plate supports the unlit state. Steady lighting and the separate still fire treatment support the intended lit state without baking over live flame playback. |
| Ritual Clearing Rest and Final Approach Rest | The existing combat plate supplies the scenery. The new Rest package keeps only the independent hearth and bounce light. The manifest recreates the delivered lit still at its initial animation phase. |

All original Surface combat masters stayed in place. Their decoded equivalence to the appropriate static layer stacks was verified where the required layers exist in the active library or the authoring archive. The file audit identifies exactly which flattened exports were redundant and which files supplied their reconstruction.

## Graphics X migration

The current browser build still reads the catalog. This consolidation preserved every live catalog path and retained its current bytes. The two new Rest compositions remain staged in the manifest.

1. Point the eight existing Surface scene entries at their matching manifest IDs. Keep gameplay route mappings, the Hub Portal, actor assets, and Battle Standard behavior in their existing owners. The bridge should accept the ordered `beforeActors` and `afterActors` lists. Preserve the Lord scene's gameplay-owned Standard assignment.
2. Resolve paths relative to `root/res/environments/` and package the resolved PNGs for the currently supported Surface scenes. Validate each lookup before switching consumers. Collect the files reachable through the scene layers and any enabled states. Carry the same authoritative values into the renderer at load or packaging time.
3. Install the manifest-based `ritual-rest` and `final-rest` scenes on the existing standalone and post-battle routes. Final Approach combat and Rest both reference the one existing falling-leaf placement. Activate additional campaign environments only through their own qualification.
4. Coordinate the Woodland Rest directory move with the browser cutover. Move the three retained Woodland Rest PNGs from `Dungeon Approach/Woodland Rest/` into `rests/Woodland Rest/` and update their manifest asset paths in that change. The current catalog names the old background and light paths, so they remain available until Graphics X updates loading and packaging. Update the offline [foundation sheet builder](../../../root/res/environments/_shared/Animations/Source/Build%20Foundation%20Sheets.py) in the same move. Its flame generator uses the registered Woodland still as source material. Ritual Clearing Rest's retained assets are under `rests/Ritual Clearing Rest/`, and Final Approach Rest's retained assets are under `rests/Final Approach Rest/`.
5. Verify a clean browser build and asset requests, then run the targeted Surface routes. Check both entry paths into the Rest scenes, foreground occlusion, ambient timing, the existing gameplay props, and the shortest supported landscape viewport with the information panel open. Remove the legacy environment declarations from the graphical catalog in that coordinated change. Engine X can then qualify the integrated M9 build.

### Manifest contract

- Asset IDs are stable across directory moves. Static layers are drawn at native size from (0, 0) unless a layer supplies an origin or draw size. A string in a layer list is an asset ID. An object supplies a registered asset or references a single reusable placement.
- Animation atlases use row-major frames. The cell size, column count, frame count, and default frame duration live on the asset. `offsetMs` shifts the playback clock. A layer-level duration represents a real authored variation, such as the Well Refuge ripples. Art pivots support authoring registration. Runtime origins are already projected top-left positions.
- Opacity multiplies alpha. Polygon masks use fitted effect-local coordinates and tints use the stored RGB and blend weight. Intermittent playback runs one sequence followed by its declared idle interval. The original mineral fall review used the recorded fixed review interval.
- `canonicalStill` is either an ordered static layer list or a sample of the scene stack at a stated clock time. `beforeActors` and `afterActors` define live ordering. `states` record an alternative composition or still treatment. Conditional props remain tied to the owning game state. A variant names its base environment and explicitly selects the needed base art.
- General playback remains independent of actor idles and combat turns. The current integration check covers manifest data and asset equivalence. The responsive viewport and live browser cutover remain with Graphics X.

## Preservation

Superseded placement files, historical route coverage, independent source art folded into canonical masters, and the remaining temporary review media were moved out of the active library. They are preserved in the local project support directory under `.Dungeon Drifters/Environmental Consolidation M9/` with their original relative paths. The audit carries their hashes. The owner’s prior removal of Woodland Road's Layer Preview was already reflected in the baseline.

The shared PNG atlas library and original authoring tools remain in place. No separate Rest-specific animation library was needed. The original animated playback and static reconstruction checks use decoded PNG content.
