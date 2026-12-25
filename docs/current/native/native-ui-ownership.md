# Native UI ownership

## Boundaries

| Responsibility | Owner | Dependency direction |
| --- | --- | --- |
| Rectangles, panels, focus styling and controls | `root/native/presentation/native_ui.hpp` | SDL and `TextRenderer`; no game identities or commands |
| List focus, wrapping and scrolling | `root/native/presentation/ui_focus.hpp` | Integer ranges only; no SDL or game state |
| Text measurement and drawing | `root/native/presentation/text_renderer.hpp` and `.cpp` | Font and SDL rendering |
| UI artwork texture lifetime | `native_ui::Artwork` in `native_ui.hpp` | SDL textures owned by the UI instance and released on reset/destruction |
| Scene, actor and effect rendering | `root/native/presentation/scene_renderer.cpp` and `portable_scene.cpp` | Portable presentation evaluator and renderer resources, not gameplay authority |
| Input translation, focus restoration and modal precedence | `root/native/presentation/game_main.cpp` | SDL events and screen-local UI state; reusable list math is delegated to `ui_focus.hpp` |
| Product screens and command composition | `game_main.cpp` | Dungeon Drifters projections and command keys; uses the shared panels, controls, text and artwork |
| Command submission | `root/native/presentation/game_client.cpp` and the Python bridge | Authoritative Python operations decide legality and persistence |

The product screen owns which controls exist and what they request. The generic
components do not infer combat legality or depend on Drifter, move, or route
identities. Modal state and SDL event routing remain together in the client:
they determine which screen receives input and are not a second gameplay state
store. Platform safe-area conversion remains at the SDL boundary.

## Reuse and verification

Title, settings, battle details, overworld and list controls use
`native_ui::panel` and `native_ui::control` in `game_main.cpp`. Keyboard,
controller and scrolling share `move_focus` and `scroll_focus`; pointer hit
testing still resolves the actual rendered control before dispatch. The
`ui_clock` CTest covers focus wrapping and scroll clamping as well as authored
clock boundary recovery. Screen-specific composition remains in the game
client rather than in a general-purpose GUI framework.
