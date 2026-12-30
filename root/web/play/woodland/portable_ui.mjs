const encoder = new TextEncoder();

// The shared evaluator projects the Python view into UI commands and bindings.
export function overworldSnapshot(view, surface, platform) {
  return {screen: "overworld", ...surface, ...(platform ? {platform} : {}), view};
}

// Platform settings are local; all gameplay payloads still go to Python.
export function createPortableOverworldOperations(runtime, presentView, platform = null) {
  let busy = false, closed = false;
  return {
    async execute(command, stateToken) {
      if (closed || busy || !command || typeof command !== "object" ||
          (command.kind !== "platform_setting" && (typeof stateToken !== "string" || !stateToken))) {
        return {accepted: false};
      }
      busy = true;
      try {
        if (command.kind === "platform_setting") {
          if (!platform) return {accepted: false};
          switch (command.action) {
            case "sound": await platform.toggleSound(); break;
            case "fullscreen": await platform.toggleFullscreen(); break;
            case "volume_up":
            case "volume_down": {
              const volume = platform.read().volume;
              if (!Number.isInteger(volume) || volume < 0 || volume > 100) return {accepted: false};
              await platform.setVolume(Math.max(0, Math.min(100, volume + (command.action === "volume_up" ? 10 : -10))));
              break;
            }
            default: return {accepted: false};
          }
          return {accepted: true};
        }
        const result = await runtime.submitAcknowledged(command, stateToken);
        if (result.view) await presentView(result.view);
        return result;
      } finally {
        busy = false;
      }
    },
    dispose() { closed = true; },
  };
}

export function startupSnapshot(startup, surface) {
  return {screen: "startup", ...surface, startup};
}

export function startupProjection(status, drifters) {
  return {
    status: status.status,
    error: status.error || "",
    roster: drifters.map(d => ({
      id: d.drifter_id, name: d.short_name, archetype: d.archetype_name,
      role: d.combat_role, summary: d.selection_summary,
    })),
    profiles: [],
    selected_profile: "",
    capabilities: {profiles: false, options: true},
  };
}

// The Python runtime remains the authority for save inspection and replacement.
export function createStartupOperations(runtime) {
  let busy = false, closed = false;
  return {
    async execute(command) {
      if (closed || busy || command?.kind !== "startup") return {accepted: false};
      const {action, drifter_id: drifterId} = command;
      if (!["start_flow", "new_game", "confirm_new", "cancel_new", "continue", "start", "options", "retry"].includes(action) ||
          (action === "start" && typeof drifterId !== "string")) return {accepted: false};
      busy = true;
      try {
        let result, view;
        switch (action) {
          case "new_game": result = await runtime.requestNewGame(); break;
          case "confirm_new": result = await runtime.confirmNewGame(true); break;
          case "cancel_new": result = await runtime.confirmNewGame(false); break;
          case "continue": result = await runtime.continueGame(); view = result.view; break;
          case "start": view = await runtime.startGame(drifterId); result = {status: "started"}; break;
          case "start_flow":
          case "retry": result = await runtime.startupStatus(); break;
          case "options": result = {status: "options"}; break;
        }
        if (closed) return {accepted: false};
        return {accepted: true, result: {status: result.status, ...(result.error ? {error: result.error} : {})}, view};
      } catch (error) {
        if (closed) return {accepted: false};
        return {accepted: true, result: {status: "blocked", error: String(error.message || error)}};
      } finally {
        busy = false;
      }
    },
    dispose() { closed = true; },
  };
}

export function createPortableBridge(module) {
  const required = ["_malloc", "_free", "_dd_ui_create", "_dd_ui_destroy", "_dd_ui_update", "_dd_ui_event", "_dd_ui_frame", "_dd_ui_feedback", "UTF8ToString"];
  for (const name of required) {
    if (typeof module[name] !== "function") throw Error(`Portable UI export is missing: ${name}`);
  }
  if (!(module.HEAPU8 instanceof Uint8Array)) throw Error("Portable UI heap is unavailable");
  let handle = module._dd_ui_create();
  if (!handle) throw Error("Portable UI creation failed");
  let lastFrameText = null, lastFrame = null;

  function withJSON(value, call) {
    if (!handle) throw Error("Portable UI is closed");
    const bytes = encoder.encode(JSON.stringify(value));
    const ptr = module._malloc(bytes.length + 1);
    if (!ptr) throw Error("Portable UI allocation failed");
    try {
      // A core call may grow memory; never retain a heap view across calls.
      module.HEAPU8.set(bytes, ptr);
      module.HEAPU8[ptr + bytes.length] = 0;
      return call(handle, ptr);
    } finally {
      module._free(ptr);
    }
  }
  function frame() {
    if (!handle) throw Error("Portable UI is closed");
    const ptr = module._dd_ui_frame(handle);
    if (!ptr) throw Error("Portable UI returned no frame");
    const text = module.UTF8ToString(ptr);
    if (text === lastFrameText) return lastFrame;
    const result = JSON.parse(text);
    if (result.abi !== 1 || !Array.isArray(result.draw) || !Array.isArray(result.nodes)) {
      throw Error("Unsupported portable UI frame");
    }
    lastFrameText = text;
    lastFrame = result;
    return result;
  }
  return {
    update(value) {
      if (withJSON(value, (h, ptr) => module._dd_ui_update(h, ptr)) !== 1) {
        throw Error("Portable UI rejected the snapshot");
      }
    },
    event: value => withJSON(value, (h, ptr) => module._dd_ui_event(h, ptr)),
    feedback: (event, anchors) => withJSON({event, anchors}, (h, ptr) =>
      JSON.parse(module.UTF8ToString(module._dd_ui_feedback(h, ptr)))),
    frame,
    dispose() {
      if (!handle) return;
      module._dd_ui_destroy(handle);
      handle = 0;
      lastFrameText = lastFrame = null;
    },
  };
}

const faces = ["gelasio_regular", "gelasio_bold", "noto_sans_regular", "noto_sans_bold"];
const decoder = new TextDecoder();
const base = new URL("../portable-ui/", import.meta.url);

function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (value && typeof value === "object") {
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
  }
  return value;
}

async function sha256(bytes) {
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(hash), n => n.toString(16).padStart(2, "0")).join("");
}

async function fetchBytes(name, expected) {
  const response = await fetch(new URL(name, base), {cache: "no-cache"});
  if (!response.ok) throw Error(`Portable UI resource unavailable: ${name}`);
  const bytes = new Uint8Array(await response.arrayBuffer());
  if (expected && await sha256(bytes) !== expected) throw Error(`Portable UI resource changed: ${name}`);
  return bytes;
}

async function importGlue(bytes) {
  const url = URL.createObjectURL(new Blob([bytes], {type: "text/javascript"}));
  try { return await import(url); }
  finally { URL.revokeObjectURL(url); }
}

async function decodeAtlas(bytes) {
  const blob = new Blob([bytes], {type: "image/png"});
  if (typeof createImageBitmap === "function") return createImageBitmap(blob);
  const url = URL.createObjectURL(blob);
  try {
    const image = new Image();
    image.src = url;
    await image.decode();
    return image;
  } finally { URL.revokeObjectURL(url); }
}

// Load the bytes named by the artifact manifest, then verify the identity embedded in WASM.
export async function loadPortableUI() {
  const manifest = JSON.parse(decoder.decode(await fetchBytes("manifest.json")));
  const ui = manifest.ui;
  if (manifest.schema !== 1 || manifest.target !== "wasm32" || ui?.abi !== 1 || !ui.fonts ||
      !/^[a-f0-9]{64}$/.test(ui.fonts["font_manifest.json"]) ||
      !/^[a-f0-9]{64}$/.test(manifest.files?.["ui.mjs"]) || !/^[a-f0-9]{64}$/.test(manifest.files?.["ui.wasm"])) {
    throw Error("Unsupported portable UI manifest");
  }
  const {identity_sha256: identity, ...identityFields} = ui;
  if (!/^[a-f0-9]{64}$/.test(identity) || await sha256(encoder.encode(JSON.stringify(canonical(identityFields)))) !== identity) {
    throw Error("Portable UI identity mismatch");
  }
  const [glue, wasmBytes, fontBytes] = await Promise.all([
    fetchBytes("ui.mjs", manifest.files["ui.mjs"]),
    fetchBytes("ui.wasm", manifest.files["ui.wasm"]),
    fetchBytes("fonts/font_manifest.json", ui.fonts["font_manifest.json"]),
  ]);
  const fontManifest = JSON.parse(decoder.decode(fontBytes));
  if (fontManifest.schema !== 1) throw Error("Unsupported portable UI font manifest");
  const atlases = new Map();
  try {
    const decoded = await Promise.allSettled(faces.map(async face => {
      const name = `${face}.png`, info = fontManifest.faces?.[face];
      if (!info || info.atlas !== name || !/^[a-f0-9]{64}$/.test(ui.fonts[name]) || info.sha256 !== ui.fonts[name]) {
        throw Error(`Invalid portable UI font: ${face}`);
      }
      const image = await decodeAtlas(await fetchBytes(`fonts/${name}`, ui.fonts[name]));
      if (image.width !== info.width || image.height !== info.height) {
        image.close?.();
        throw Error(`Invalid portable UI atlas size: ${face}`);
      }
      atlases.set(face, image);
    }));
    // Wait for late decodes before the catch block releases every atlas.
    const failure = decoded.find(result => result.status === "rejected");
    if (failure) throw failure.reason;
    const wasm = await WebAssembly.compile(wasmBytes);
    const {default: createModule} = await importGlue(glue);
    if (typeof createModule !== "function") throw Error("Portable UI module factory is missing");
    const module = await createModule({
      locateFile: name => new URL(name, base).href,
      instantiateWasm(imports, receive) {
        const instance = new WebAssembly.Instance(wasm, imports);
        receive(instance, wasm);
        return instance.exports;
      },
    });
    if (typeof module._dd_ui_build_identity !== "function" || typeof module._dd_ui_build_abi !== "function" ||
        module._dd_ui_build_abi() !== 1 || module.UTF8ToString(module._dd_ui_build_identity()) !== identity) {
      throw Error("Portable UI WASM identity mismatch");
    }
    const bridge = createPortableBridge(module);
    const disposeBridge = bridge.dispose;
    bridge.dispose = () => {
      disposeBridge();
      for (const image of atlases.values()) image.close?.();
      atlases.clear();
    };
    bridge.atlases = atlases;
    bridge.identity = Object.freeze({abi: 1, identitySha256: identity, wasmSha256: manifest.files["ui.wasm"],
      moduleUrl: new URL("ui.mjs", base).href, manifestUrl: new URL("manifest.json", base).href});
    return bridge;
  } catch (error) {
    for (const image of atlases.values()) image.close?.();
    throw error;
  }
}
