import test from "node:test";
import assert from "node:assert/strict";
import {firstUseNeeds,planNeeds} from "../web/play/woodland/deadline_schedule.mjs";
import {initialImages} from "../web/play/woodland/verified_images.mjs";
import {VerifiedImages} from "../web/play/resources/verified_images.mjs";
import {selectPresentationUses} from "../web/play/woodland/presentation_delivery.mjs";
import {selectResourceUses} from "../web/play/resources/select_resource_uses.mjs";
const need=(key,priority,deadline,bytes=10)=>({key,bytes,priority,deadline});

test("the game adapter retains the generic selection contract",()=>{
  assert.equal(selectPresentationUses,selectResourceUses);
});

test("first-use scheduling preserves sub-frame evaluator boundaries",()=>{
  const plan={duration:500,clipUses:()=>[{clip:"scene",firstMs:0},{clip:"flash",firstMs:7}]};
  assert.deepEqual(firstUseNeeds(plan,()=>8,100,2),[
    {key:"scene",bytes:8,priority:0,deadline:100},
    {key:"flash",bytes:8,priority:1,deadline:103.5}]);
  assert.throws(()=>firstUseNeeds(plan,()=>8,100,0),/horizon/);
});

test("plan changes, terminal seeks and speed preserve evaluator-owned identities",()=>{
  const plan={duration:32,requiredClips:()=>["idle","impact","possible"],
    sample:t=>[{clip:t<16?"idle":"impact"}]};
  const result=planNeeds(plan,()=>10,{speed:4});
  assert.deepEqual(result,[need("idle",0,0),need("impact",1,4),need("possible",2,Infinity)]);
  assert.throws(()=>planNeeds({...plan,sample:()=>[{clip:"foreign"}]},()=>10));
  assert.throws(()=>planNeeds({...plan,duration:30001},()=>10));
});

test("invalid compiled image mapping cannot fetch",async()=>{
  let fetched=0;
  const pool=new VerifiedImages({fetcher:async()=>{fetched++;throw Error("unexpected fetch");}});
  const digest="a".repeat(64);
  const images=new Map(),leases=[];
  initialImages(Promise.resolve({assets:{x:{sha256:digest,path:"x"}},
    compiled:{clips:{x:{source_sha256:digest,artifact:digest}},
      artifacts:{[digest]:{format:"png",path:"../bad.png"}}},base:new URL("https://example.test/")}),
    ["x"],p=>p,pool,images,leases);
  await assert.rejects(images.get("x"),/compiled/);
  assert.equal(fetched,0);pool.dispose();
});
