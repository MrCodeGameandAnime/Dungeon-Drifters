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
if (process.argv.includes("--boss")) {
  const combatants = Array.from({length:4}, (_, i) => ({
    instance_id:String(i), content_id:i === 0 ? "goblin_lord" : "goblin", side:"enemy",
  }));
  console.log(JSON.stringify(actorLayout({combatants}).map(actor => actor.anchor)));
} else {
  console.log(JSON.stringify(formations));
}
