# Hub vendor animation layers

The approved masters and all production layers use the same 1920 × 1080 canvas and top-left origin. Each Clean Plate is opaque. The moving parts use PNG alpha and retain their master canvas positions.

| Vendor | Primary layer | Prop and effect source layers |
| --- | --- | --- |
| Merchant | Tossing Hand and Forearm | Coin |
| Blacksmith | Striking Hand and Hammer | Impact Sparks, Far Impact Sparks |
| Enchanter | Writing Hand and Quill | Parchment Contact Glow |
| Alchemist | Stirring Hand and Paddle | Surface Bubbles, Cauldron Vapor |

Draw Master Pose Restoration over the corresponding Clean Plate at (0, 0) for an exact copy of the approved static master. The restoration layer includes the entire edited footprint and is intended for static pose comparison. Start each animation from the Clean Plate and use the respective source parts to develop keyed poses.

ImageGen provided local reconstruction behind the moving parts. The prepared plates blend only those local regions onto the approved masters. The spark, glow, vapor and bubble layers are local source patches for effects compositing. Their soft edges carry some scene color. The furnace and the fire under the cauldron remain embedded in the plates.

Test shared campfire flame, ember and smoke assets before authoring new ambient effects. Pose transitions, temporal effects, frame timing, sprite sheets and animated previews belong to animation production.
