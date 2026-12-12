import assert from "node:assert/strict";
import test from "node:test";
import {catalog} from "../web/play/woodland/catalog.mjs";
import {actorLayout, planMeleeRoute, positionOnRoute} from "../web/play/woodland/projection.mjs";

const drifterMove = "branoc_starting_ironwake_dismemberment";
const lordMove = "enemy_goblin_lord_move_iron_decree";

function formation(drifters, enemies) {
  const combatants = [...drifters.map(content_id => ({side:"drifter",content_id})),
    ...enemies.map(content_id => ({side:"enemy",content_id}))];
  return actorLayout({combatants:combatants.map((actor,index)=>({...actor,instance_id:String(index)}))});
}

function meleeRoute(actors, from, to, move) {
  const {reach,strikeHeight} = catalog.actions[move];
  return planMeleeRoute(actors[from], actors[to], actors, reach, strikeHeight);
}

function checkRoute(route, actor, bystanders) {
  assert.ok(route.length > 0, "The formation should allow a melee approach");
  assert.deepEqual(positionOnRoute(route,-.2), actor.anchor);
  assert.deepEqual(positionOnRoute(route,1.2), route.points.at(-1));
  const [width,depth] = catalog.movementFootprints[actor.content_id];
  // A formation may already contain overlapping presentation footprints. Allow a clean
  // departure from that existing pose, then check that the route never enters it again.
  for (const defender of bystanders) {
    const [otherWidth,otherDepth] = catalog.movementFootprints[defender.content_id];
    const startsOutside = point => Math.abs(point[0]-defender.anchor[0]) >= width+otherWidth ||
      Math.abs(point[1]-defender.anchor[1]) >= depth+otherDepth;
    let outside = startsOutside(actor.anchor);
    for (let i=1; i<=150; i++) {
      const free = startsOutside(positionOnRoute(route,i/150));
      if (outside) assert.ok(free, "Transit re-enters the footprint of " + defender.content_id);
      outside ||= free;
    }
    assert.ok(outside, "The mover never clears " + defender.content_id);
  }
}

test("single-target contact reflects impact reach and target size", () => {
  const actors = formation(["branoc"],["goblin"]);
  const [home,target] = actors;
  const route = meleeRoute(actors,0,1,drifterMove);
  assert.equal(route.points.length,2);
  assert.equal(route.points.at(-1)[1], target.anchor[1]);
  assert.notEqual(target.anchor[0]-route.points.at(-1)[0],205);
  const bigger = formation(["branoc"],["goblin_warrior"]);
  assert.ok(bigger[1].anchor[0]-meleeRoute(bigger,0,1,drifterMove).points.at(-1)[0] >
    target.anchor[0]-route.points.at(-1)[0]);

  const variations=formation(["branoc"],["goblin_lord"]);
  const short = meleeRoute(variations,1,0,"enemy_goblin_lord_move_tyrant_s_ruin");
  const long = meleeRoute(variations,1,0,lordMove);
  assert.ok(long.points.at(-1)[0]>short.points.at(-1)[0]);
  checkRoute(route,home,[]);
});

test("a rear target in a staggered formation can be approached around the front actor", () => {
  const actors = formation(["branoc"],["goblin_warrior","goblin_warrior"]);
  const route = meleeRoute(actors,0,2,drifterMove);
  checkRoute(route,actors[0],[actors[1]]);
  const strikeY = route.points.at(-1)[1]-catalog.actions[drifterMove].strikeHeight;
  const [,,height] = catalog.movementFootprints[actors[2].content_id];
  assert.ok(strikeY>=actors[2].anchor[1]-height && strikeY<=actors[2].anchor[1]+12);
});

test("boss routes avoid both sides' blockers and retrace exactly to home", () => {
  const actors = formation(["branoc"],["goblin_lord","goblin","goblin_warrior"]);
  const heroRoute = meleeRoute(actors,0,3,drifterMove);
  checkRoute(heroRoute,actors[0],[actors[1],actors[2]]);
  const bossRoute = meleeRoute(actors,1,0,lordMove);
  assert.ok(bossRoute.points.length>2,"The Lord needs a detour around the front Goblin");
  checkRoute(bossRoute,actors[1],actors.slice(2));
  assert.deepEqual(positionOnRoute(bossRoute,0),actors[1].anchor);
});

test("dense formations route allies and enemies with the same presentation geometry", () => {
  const actors = formation(["branoc","azhvielle","zhaivra","joruun"],
    ["goblin_warrior","goblin","goblin_elite","goblin_shaman"]);
  for (const [from,to,move] of [[0,6,drifterMove],[4,0,"enemy_goblin_warrior_move_cleaver_strike"]]) {
    const route=meleeRoute(actors,from,to,move);
    checkRoute(route,actors[from],actors.filter((_,i)=>i!==from && i!==to));
  }
});

test("every authored melee action has impact reach and ranged actions remain stationary", () => {
  for (const action of Object.values(catalog.actions)) {
    if (action.melee) assert.ok(action.reach>0 && Number.isFinite(action.strikeHeight));
  }
  const actors = formation(["zhaivra"],["goblin"]);
  const route = meleeRoute(actors,0,1,"zhaivra_starting_mournpoint_verdict");
  assert.deepEqual(positionOnRoute(route,.5),actors[0].anchor);
});
