import test from "node:test";
import assert from "node:assert/strict";
import {legacyFeedback} from "./scene_feedback.mjs";

const anchors = {hero:[530,829], enemy:[1340,829], second:[1530,748]};
const hit = {event_id:"b:1", actor_instance_id:"hero", target_instance_id:"enemy",
  accepted:true, hit:true, event_type:"damage", damage:27, action_resource_type:"none"};

test("scene feedback projects authoritative hits, mana, misses and separate recipients", () => {
  const [regular] = legacyFeedback(hit, anchors);
  assert.deepEqual([regular.text, regular.color, regular.target_id], ["27", "#FFFFFF", "enemy"]);
  assert.equal(regular.x, 1570);
  const [edge] = legacyFeedback(hit, {enemy:[1715,748]});
  assert.deepEqual([edge.x, edge.y], [1715,328]);
  const [mana] = legacyFeedback({...hit, action_resource_type:"mana"}, anchors);
  assert.deepEqual([mana.text, mana.color], ["27", "#69B8FF"]);
  const [superDamage] = legacyFeedback({...hit, action_resource_type:"super"}, anchors);
  assert.deepEqual([superDamage.text, superDamage.kind, superDamage.color], ["27", "super_damage", "#FFD84D"]);
  const [miss] = legacyFeedback({...hit, hit:false, damage:0}, anchors);
  assert.deepEqual([miss.text, miss.kind], ["MISS", "miss"]);
  assert.equal(legacyFeedback({...hit, hit:false, damage:0, action_resource_type:"super"}, anchors)[0].color, "#FFFFFF");
  const [second] = legacyFeedback({...hit, event_id:"b:2", target_instance_id:"second"}, anchors);
  assert.equal(second.target_id, "second");
  assert.notEqual(second.x, regular.x);
  const backlash = legacyFeedback({...hit, outcomes:[
    {outcome_type:"backlash_damage", target:"actor", amount:4}
  ]}, anchors);
  assert.deepEqual(backlash.map(x => [x.target_id, x.text]), [["enemy","27"], ["hero","4"]]);
  assert.deepEqual(legacyFeedback({...hit, accepted:false}, anchors), []);
  assert.deepEqual(legacyFeedback({...hit, target_instance_id:"missing"}, anchors), []);
});
