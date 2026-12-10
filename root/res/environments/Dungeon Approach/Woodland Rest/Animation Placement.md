# Woodland Rest animation placement

The original [unlit background](Background.png) supplies the kindling, stones, and floor. Keep the [existing local bounce](Campfire%20Light.png) steady underneath the independent effects. Use one instance of each effect. The master and its original reconstruction layer order remain unchanged.

| Order after the light pass | Asset | Local anchor | Screen anchor | Timing | Starting frame in the review |
| --- | --- | --- | --- | --- | --- |
| 1 | [Campfire Smoke](../../_shared/Animations/Smoke/Campfire%20Smoke.png) | (30, 202) | (1291, 681) | 16 × 320 ms, 5.12 s | 6 |
| 2 | [Campfire Flame](../../_shared/Animations/Campfire/Campfire%20Flame.png) | (68, 133) | (1289, 706) | 16 × 80 ms, 1.28 s | 1 |
| 3 | [Campfire Embers](../../_shared/Animations/Embers/Campfire%20Embers.png) | (30, 96) | (1290, 680) | 16 × 160 ms, 2.56 s | 4 |

The stone ring stays fixed. The original [registered still flame](Campfire%20Flame.png) is reserved for static reconstruction and omitted during animated playback. Enable the three effects with the fire. Turn off smoke, embers and bounce when presenting an unlit version. Apply the artwork at its native authored alpha and scale. Hold the light tint steady. The independent cycles and phase offsets give variation without visible brightness jumps. Draw Drifters in front of the effects.

[Detail loop](Animations/Detail%20Preview.gif) · [Full environment loop](Animations/Environment%20Preview.gif) · [Joruun composition](Animations/Populated%20Preview.gif)

The combined review loops every 5.12 s. Its 80 ms preview clock samples the independent clips without tying them to the character pose.

