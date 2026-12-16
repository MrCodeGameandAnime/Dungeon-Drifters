import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {actorLayout, sceneAvailable, moveOffers, targetChoices, resultText, orderedBatch}
  from "../web/play/woodland/projection.mjs";
import {routeSceneForLocation} from "../web/play/woodland/projection.mjs";
import {catalog} from "../web/play/woodland/catalog.mjs";

const rows = JSON.parse(readFileSync(new URL("fixtures/woodland-projection.json", import.meta.url), "utf8"));
const opening = {route_id:"surface",route_node_id:"surface_goblin_solo",encounter_id:"surface_goblin_solo"};

test("canonical scene and positions use instance and content IDs", () => {
  for (const fixture of rows.filter(row => row.actors)) {
    const input = {...opening, combatants: fixture.actors};
    assert.equal(sceneAvailable(input), true);
    assert.deepEqual(actorLayout(input).map(actor => actor.content_id), [fixture.id, "goblin"]);
  }
  assert.equal(sceneAvailable({...opening, route_id:"floor_one"}), false);
  assert.equal(sceneAvailable({...opening, combatants:[{content_id:"bogus",side:"enemy"}]}), false);
});

test("the engine resource channel groups offers independently of clip availability", () => {
  const make = (target, key, enabled, content, resource_type) => ({
    intent:{action:"move",target_instance_id:target,move_key:key,expected_revision:8},
    enabled,move_content_id:content,resource_type,
  });
  // An existing Super clip cannot decide the channel of a move.
  const first = make("first","Opaque execution key",true,"branoc_starting_third_gate_obsequy","none");
  const denied = make("second","Unavailable spell",false,"unregistered_spell","mana");
  const superOffer = make("first","Renamed execution key",true,"unregistered_super","super");
  const unaffordableSuper = make("second","Unaffordable Super",false,"different_unregistered_super","super");
  const state = {offers:[first,denied,superOffer,unaffordableSuper],super_activation_offered:true};
  assert.deepEqual(moveOffers(state,false), [first,denied]);
  assert.deepEqual(targetChoices(moveOffers(state,false)), [{id:"first",enabled:true},{id:"second",enabled:false}]);
  assert.equal(moveOffers(state,false)[0].intent, first.intent);
  assert.deepEqual(moveOffers(state,true), [superOffer,unaffordableSuper]);
  assert.deepEqual(moveOffers({...state,super_activation_offered:false},true), []);
});

test("resolved playback keys and amounts come from O3 and issue #30", () => {
  const events = rows[1].events;
  assert.ok(catalog.actions[events[0].action_content_id]);
  assert.ok(catalog.actions[events[1].action_content_id]);
  assert.match(resultText(events[0]), /11 damage/);
  const batch = {batch_id:"id",battle_id:"battle-1",events:[...events].reverse()};
  assert.deepEqual(orderedBatch(batch,"battle-1"), events);
  assert.deepEqual(orderedBatch(batch,"different"), []);
  assert.deepEqual(orderedBatch({...batch,events: [events[0],events[0]]},"battle-1"), []);
});

test("all eight authored Approach battles have canonical scene and actor bindings", () => {
  const cases = {
    surface_goblin_solo: ["woodland-road", "goblin"],
    surface_goblin_pair: ["woodland-road", "goblin", "goblin"],
    surface_warrior_solo: ["woodland-road", "goblin_warrior"],
    surface_warrior_pair: ["woodland-road", "goblin_warrior", "goblin_warrior"],
    surface_shaman_solo: ["ritual-clearing", "goblin_shaman"],
    surface_shaman_pair: ["ritual-clearing", "goblin_shaman", "goblin_shaman"],
    surface_elite_patrol: ["final-approach", "goblin_elite", "goblin"],
    surface_goblin_lord: ["lord-battlefield", "goblin_lord", "goblin", "goblin_warrior"],
  };
  assert.equal(Object.keys(catalog.encounters).length, 8);
  for (const [id, [scene, ...enemies]] of Object.entries(cases)) {
    assert.equal(catalog.encounters[id], id);
    assert.equal(catalog.battleScenes[id], scene);
    assert.equal(catalog.scenes[scene].environment, scene);
    assert.ok(sceneAvailable({
      route_id: "surface", route_node_id: id, encounter_id: id,
      combatants: [{side: "drifter", content_id: "joruun"},
        ...enemies.map(content_id => ({side: "enemy", content_id}))],
    }));
  }
});

test("Surface Rest and Hub scenes resolve from canonical route location identity", () => {
  const cases = [
    ["surface_rest_after_warrior_solo", "woodland-rest", "rest"],
    ["surface_rest_after_shaman_pair", "ritual-rest", "rest"],
    ["surface_rest_before_goblin_lord", "final-rest", "rest"],
    ["surface_dungeon_entrance", "dungeon-entrance", "hub"],
  ];
  for (const [route_node_id, sceneId, screen] of cases) {
    assert.equal(routeSceneForLocation({
      screen,
      route_id:"surface", route_node_id, lead_drifter_id:"branoc",
    }), sceneId);
  }
  assert.equal(routeSceneForLocation({
    screen:"rest",
    route_id:"floor_one",route_node_id:"floor_one_rest_midpoint",lead_drifter_id:"branoc",
  }), null);
  assert.equal(routeSceneForLocation({
    screen:"hub",
    route_id:"surface",route_node_id:"unknown_node",lead_drifter_id:"branoc",
  }), null);
  assert.equal(routeSceneForLocation({
    screen:"hub",
    route_id:"surface",route_node_id:"__proto__",lead_drifter_id:"branoc",
  }), null);
  assert.equal(routeSceneForLocation({screen:"hub"}), null);
  assert.equal(routeSceneForLocation({
    screen:"vendors",
    route_id:"surface",route_node_id:"surface_dungeon_entrance",lead_drifter_id:"branoc",
  }), null);
});
