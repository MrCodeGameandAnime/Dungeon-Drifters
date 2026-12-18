import assert from "node:assert/strict";
import {spawnSync} from "node:child_process";
import {readFileSync} from "node:fs";
import {catalog} from "../../web/play/woodland/catalog.mjs";
import {actorLayout, planMeleeRoute} from "../../web/play/woodland/projection.mjs";

const [exe, bundlePath] = process.argv.slice(2);
const bundle = JSON.parse(readFileSync(bundlePath));
const near = (a,b,label) => assert.ok(Math.abs(a-b) <= .000001, `${label}: ${a} != ${b}`);
const actor = (id,content,side,anchor) => ({instance_id:id,content_id:content,side,...(anchor ? {anchor} : {})});
const cases = [
  [actor("a","branoc","drifter"),actor("t","goblin","enemy")],
  [actor("a","branoc","drifter",[530,829]),actor("b","zhaivra","drifter",[880,829]),actor("t","goblin","enemy",[1340,829])],
  [actor("a","branoc","drifter",[453,851]),actor("b","zhaivra","drifter",[630,735]),
    actor("c","goblin","enemy",[1000,850]),actor("t","goblin","enemy",[1530,748]),actor("d","goblin","enemy",[1255,865])],
  [actor("a","goblin","enemy",[1340,829]),actor("t","branoc","drifter",[530,829]),actor("b","zhaivra","drifter",[800,820])],
  [actor("a","branoc","drifter",[530,829]),actor("t","goblin","enemy",[540,829]),actor("b","goblin","enemy",[650,829])],
  [actor("a","branoc","drifter",[530,829]),actor("t","goblin","enemy",[1750,1000]),actor("b","goblin","enemy",[1000,800])],
];
for (const members of cases) {
  const actors = members.every(a=>a.anchor) ? members : actorLayout({combatants:members});
  const from = actors.findIndex(a=>a.instance_id==="a"), to=actors.findIndex(a=>a.instance_id==="t");
  for (const [reach,height] of [[155,100],[80,120],[0,120]]) {
    const expected=planMeleeRoute(actors[from],actors[to],actors,reach,height);
    const input={actors:actors.map(a=>({...a,footprint:bundle.footprints[a.content_id]})),actor:from,target:to,reach,height};
    const run=spawnSync(exe,["--route"],{input:JSON.stringify(input),encoding:"utf8"});
    assert.equal(run.status,0,run.stderr);
    const actual=JSON.parse(run.stdout);
    assert.equal(actual.points.length,expected.points.length,"route topology");
    for (let i=0;i<actual.points.length;i++) for (let axis=0;axis<2;axis++) near(actual.points[i][axis],expected.points[i][axis],"route point");
    near(actual.length,expected.length,"route length");
  }
}
console.log(`PASS ${cases.length*3} browser route comparisons`);
