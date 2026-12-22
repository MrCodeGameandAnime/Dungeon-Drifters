import test from "node:test";
import assert from "node:assert/strict";
import {registerHooks} from "node:module";

// Exercise the real scene and queue lifecycle with deterministic resource and
// painter substitutes; no browser, network, or gameplay execution is needed.
const modules={
  "./presentation_wasm.mjs": `
    export function loadPresentation() {
      const assets={idle:{sha256:"a".repeat(64),encoded_bytes:8,path:"idle.png"},
        next:{sha256:"b".repeat(64),encoded_bytes:8,path:"next.png"}};
      const bundle={clips:{idle:{image_size:[2,2]},next:{image_size:[2,2]}}};
      return Promise.resolve({assets,bundle,memoryBytes:()=>0,dispose(){},createPlan(input) {
        const clip=input.event?.clip??"idle";
        return {duration:10,clipUses:()=>[{clip,firstMs:0}],sample:()=>[{clip}],advance:()=>[],dispose(){}};
      }});
    }
    export function createPacketPainter() {
      return {paint(){},publish(){},release(){},dispose(){},snapshotBytes:()=>0};
    }
    export function createPresentationScene() {throw Error("unexpected fallback");}
  `,
  "./verified_images.mjs": `
    export class VerifiedImages {
      acquire(key) {
        const fixture=globalThis.__p3Fixture;
        let reject, released=false;
        const ready=key.startsWith("b") ? new Promise((_,fail)=>{reject=fail;}) : Promise.resolve({});
        fixture.loads.push({key,release() {if (!released) {released=true;fixture.released.push(key);reject?.(Error("cancelled"));}}});
        return {ready,release:fixture.loads.at(-1).release};
      }
      dispose() {}
    }
  `,
};
const hooks=registerHooks({resolve(specifier,context,next) {
  if (context.parentURL?.endsWith("/presentation_delivery.mjs") && modules[specifier])
    return {url:`data:text/javascript,${encodeURIComponent(modules[specifier])}`,shortCircuit:true};
  return next(specifier,context);
}});
const {createDeliveryScene}=await import("../web/play/woodland/presentation_delivery.mjs");
hooks.deregister();

test("scene replacement and reconciliation release staged in-flight ownership",async t=>{
  const oldDocument=globalThis.document,oldRaf=globalThis.requestAnimationFrame,oldCancel=globalThis.cancelAnimationFrame;
  globalThis.document=Object.assign(new EventTarget(),{hidden:false});
  globalThis.requestAnimationFrame=()=>1;globalThis.cancelAnimationFrame=()=>{};
  t.after(()=>{globalThis.document=oldDocument;globalThis.requestAnimationFrame=oldRaf;
    globalThis.cancelAnimationFrame=oldCancel;delete globalThis.__p3Fixture;});
  for (const end of ["reconcile","dispose"]) {
    const fixture=globalThis.__p3Fixture={loads:[],released:[]},events=[];
    const trace=()=>{};trace.resource=(type,data)=>{events.push({type,...data});return events.length;};
    const viewport={dataset:{}};
    const scene=createDeliveryScene(viewport,[],"test","deadline",trace);
    await scene.start();
    const first={event_id:"first",clip:"idle"},second={event_id:"second",clip:"next"};
    await scene.prepareBatch([first,second]);
    await scene.play(first,()=>{},new AbortController().signal,true);
    await new Promise(resolve=>setImmediate(resolve));
    assert.ok(events.some(e=>e.type==="batch-stage" && e.eventId==="second" && e.accepted));
    assert.ok(fixture.loads.some(l=>l.key==="b".repeat(64)),"staged load started");
    if (end==="reconcile") await scene.reconcile([]); else scene.dispose();
    await new Promise(resolve=>setImmediate(resolve));
    assert.ok(fixture.released.includes("b".repeat(64)),"in-flight resource released");
    assert.ok(events.some(e=>e.type==="batch-release" && e.eventId==="second" && e.reason==="invalidate"));
    scene.dispose();
    const replacement=createDeliveryScene({dataset:{}},[],"replacement","deadline",trace);
    await replacement.start();replacement.dispose();
    await new Promise(resolve=>setImmediate(resolve));
    assert.equal(events.filter(e=>e.type==="batch-stage").length,1,"no inherited batch");
  }
});
