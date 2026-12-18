// Build-time adapter: compile the browser's existing formation geometry, not a second catalog.
import {actorLayout} from "../web/play/woodland/projection.mjs";

const formations = {};
for (const side of ["drifter", "enemy"]) {
  formations[side] = {};
  for (let count = 1; count <= 4; count++) {
    const combatants = Array.from({length:count}, (_, i) => ({
      instance_id:String(i), content_id:side === "drifter" ? "branoc" : "goblin", side,
    }));
    formations[side][count] = actorLayout({combatants}).map(actor => actor.anchor);
  }
}
console.log(JSON.stringify(formations));
