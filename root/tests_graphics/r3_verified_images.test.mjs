import test from "node:test";
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {VerifiedImages,initialImages} from "./fixtures/r3_verified_images.mjs";

const bytes = new Uint8Array([1,2,3]).buffer;
const digest = createHash("sha256").update(new Uint8Array(bytes)).digest("hex");
function fixture(overrides={}) {
  const calls={fetch:0,decode:0,revoke:[],signals:[]};
  const pool=new VerifiedImages({
    fetcher:async (_, options)=>{calls.fetch++;calls.signals.push(options.signal);return {ok:true,arrayBuffer:async()=>bytes};},
    hash:async b=>createHash("sha256").update(new Uint8Array(b)).digest("hex"),
    makeUrl:()=>"blob:owned",revoke:url=>calls.revoke.push(url),
    decode:async ()=>{calls.decode++;return {naturalWidth:2,naturalHeight:3};}, ...overrides,
  });
  return {pool,calls};
}

test("shared content is verified once and retained through the last lease", async ()=>{
  const {pool,calls}=fixture();
  const a=pool.acquire(digest,"first",[2,3]), b=pool.acquire(digest,"second",[2,3]);
  assert.equal(await a.ready,await b.ready);
  assert.equal(calls.fetch,1); assert.equal(calls.decode,1);
  assert.throws(()=>pool.acquire(digest,"third",[4,3]),/dimensions/);
  a.release(); a.release(); assert.deepEqual(calls.revoke,[]);
  b.release(); assert.deepEqual(calls.revoke,["blob:owned"]); pool.dispose();
});

test("corrupt bytes never reach decode; failures can be retried", async ()=>{
  let fail=true;
  const {pool,calls}=fixture({hash:async()=>fail?"0".repeat(64):digest});
  const a=pool.acquire(digest,"image");
  await assert.rejects(a.ready,/digest/); assert.equal(calls.decode,0);
  fail=false;
  const b=pool.acquire(digest,"image"); await b.ready;
  assert.equal(calls.fetch,2); a.release(); b.release(); pool.dispose();
});

test("encoded size is verified before decode and cannot differ between leases",async()=>{
  const {pool,calls}=fixture();
  assert.throws(()=>pool.acquire(digest,"image",[2,3],0),/size/);
  const bad=pool.acquire(digest,"image",[2,3],4);
  assert.throws(()=>pool.acquire(digest,"image",[2,3],3),/dimensions/);
  await assert.rejects(bad.ready,/size changed/);assert.equal(calls.decode,0);
  const good=pool.acquire(digest,"image",[2,3],3);await good.ready;
  bad.release();good.release();pool.dispose();
});

test("cancellation prevents late decode and disposal closes the pool", async ()=>{
  let finish;
  const {pool,calls}=fixture({fetcher:async()=>({ok:true,arrayBuffer:()=>new Promise(r=>{finish=r;})})});
  const a=pool.acquire(digest,"image");
  await Promise.resolve(); await Promise.resolve();
  pool.dispose(); finish(bytes);
  await assert.rejects(a.ready,/cancelled/);
  assert.equal(calls.decode,0); assert.throws(()=>pool.acquire(digest,"image"),/lease/);
  a.release(); pool.dispose();
});

test("bad dimensions revoke the URL and invalid metadata cannot fetch", async ()=>{
  const {pool,calls}=fixture();
  const a=pool.acquire(digest,"image",[4,3]);
  await assert.rejects(a.ready,/dimensions/); assert.deepEqual(calls.revoke,["blob:owned"]);
  const images=new Map(),leases=[];
  initialImages(Promise.resolve({assets:{x:{sha256:digest,path:"x"}},
    compiled:{clips:{x:{source_sha256:digest,artifact:digest}},
      artifacts:{[digest]:{format:"png",path:"../bad.png"}}},base:new URL("https://example.test/")}),
    ["x"],p=>p,pool,images,leases);
  await assert.rejects(images.get("x"),/compiled/);
  assert.equal(calls.fetch,1); pool.dispose();
});

test("decode slots are bounded and cancelling a queued lease does not block its successor", async ()=>{
  const pending=[];
  const digests=[0,1,2].map(n=>String(n).repeat(64));
  let decoded=0;
  const {pool}=fixture({maxDecodes:1,hash:async b=>digests[new Uint8Array(b)[0]],
    fetcher:async n=>({ok:true,arrayBuffer:async()=>new Uint8Array([Number(n)]).buffer}),
    decode:()=>{decoded++;return new Promise(resolve=>pending.push(resolve));}});
  const leases=digests.map((d,i)=>pool.acquire(d,String(i)));
  for (let i=0;i<10;i++) await Promise.resolve();
  assert.equal(decoded,1);
  leases[1].release(); pending.shift()({naturalWidth:2,naturalHeight:3});
  await leases[0].ready;
  for (let i=0;i<10;i++) await Promise.resolve();
  assert.equal(decoded,2);
  pending.shift()({naturalWidth:2,naturalHeight:3});
  await leases[2].ready; await assert.rejects(leases[1].ready,/cancelled/);
  leases.forEach(l=>l.release()); pool.dispose();
});
