// Served only by the proof harness; the production site never imports this entry.
import {createPresentationScene, loadPresentation} from "/woodland/presentation_wasm.mjs";

const runtime=loadPresentation(new URL("/proof/",location.href));
runtime.catch(()=>{});
export function createScene(viewport,actors,scene) {
  return createPresentationScene(viewport,actors,scene,runtime,detail=>{
    (window.__presentationDiagnostics ??= []).push({scene,...detail});
  });
}
