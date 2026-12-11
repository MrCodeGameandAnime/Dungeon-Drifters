# G2 · Authoritative Woodland Road preview

Open the built browser site with `?graphics=woodland`, start or continue a game, then enter a Woodland Road encounter. The preview uses the same Python runtime and local save profile as the existing browser. **Classic view** returns to the existing battle UI for the current encounter. The default browser entry continues to use that UI.

## Implemented scope

- The manifest explicitly maps the route, node and encounter IDs for Goblin Ambush, Goblin Pair, Goblin Warrior and Warrior Patrol. It maps stable content IDs for all four starters, Goblin and Goblin Warrior. Actor placement, selection and ordering use battle-scoped instance IDs. Display text is presentation only.
- The HUD groups actual complete offers into Commands → Targeting → Abilities → Execution, with direct handling of available Defend and Heal offers. It translates the chosen offer by forwarding its original `intent`, including the unchanged `move_key`. The engine supplies resource, initiative, status, Momentum and Super eligibility. The browser uses the existing operation and save boundaries.
- Ordered results play once by battle and batch identity. Each resolved event uses `action_content_id` for authored visual lookup. Events without a mapped clip retain their resolved feedback. Cancellation and reduced-motion mode return to the authoritative projection. A completed action can show its resolved battle before presenting the engine's route response. A lost or failed response refreshes from Python without automatically resubmitting the intent.
- The positioned DOM scene keeps the 1920 × 1080 composition, canonical layers and ambient leaf registration. The build copies registered source PNGs byte for byte. It loads only the active scene's idle artwork first and requests action clips on demand. The original G1 mock lab remains outside normal browser packaging.
- The manifest covers the 20 starting move bases, four goblinoid attack bases, and selected registered VFX and reactions. Full advancement, every paired effect, other Approach environments and native/physical device qualification remain later scope. A missing core image offers Classic view. A missing optional clip leaves the actor visible and preserves authoritative feedback.

## Tracked contract limits

- [#33 · Per-offer Super channel](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/33). The engine exposes the activation gate. The preview has explicit presentation binding for the four known starter Super actions and returns to Classic view if an active Super context contains an unregistered move. The client does not infer the channel from a move label or resource amount.
- [#34 · Opening resolved batch](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/34). On enemy-first entry the preview renders the settled initial snapshot. It does not infer a typed attack from the text log. Later actions use the returned O3 batches.
- Woodland Road's early battles advance live route state. Use the existing **Options → Save** flow to reload at that point. The explicit pending-settlement recovery operation is available where the engine exposes it. The opening Road battles do not provide a normal pending-save fixture, so legacy BrowserRuntime and route-operation tests cover that engine contract.

## Qualification

Engine baseline `41fbb6553d60f978da31cb532e08ca85d3272089` resolves #30. [Hosted Tests](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48621674062) · [Rolling export](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48621674132)

The repository's `root/tests_graphics/woodland_smoke.mjs` exercises the opt-in built browser with the real Pyodide bridge. It checks lazy canonical asset loading, target focus and Back, resolved event identities, double input, victory, explicit save/reload, repeated Goblins, Classic view, mobile touch layout, and defeat/retry. The dedicated Graphics job runs the [graphical suite](../../../root/tests_graphics/README.md) independently and uploads evidence. The Tests job still runs the Classic browser smoke and shared build contracts. Check all jobs on the current exact revision for disposition.

Physical devices, integrated application performance and browser/GPU memory remain deferred. The G1 lab's fixture guardrails remain separate from production release budgets. Expansion beyond this Woodland Road slice requires review.
