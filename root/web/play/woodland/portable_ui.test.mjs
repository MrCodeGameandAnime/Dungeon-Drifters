import test from "node:test";
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {
  createPortableBridge, loadPortableUI, overworldSnapshot, startupSnapshot, startupProjection,
  createStartupOperations, createPortableOverworldOperations,
} from "./portable_ui.mjs";
import {createAtlasPalette, createPortableSurface, getPortableUiHost, paintPortableFrame} from "./portable_ui_surface.mjs";

const surface = {width: 800, height: 450, scale: 2, insets: [1, 2, 3, 4]};

test("startup projects the real roster and single browser profile capability", () => {
  const roster = [{drifter_id:"branoc", short_name:"Branoc", archetype_name:"Warden",
    combat_role:"Defender", selection_summary:"A steadfast defender.", sprite_url:"unused"}];
  const projection = startupProjection({status:"invalid", error:"Unreadable"}, roster);
  assert.deepEqual(projection, {
    status:"invalid", error:"Unreadable",
    roster:[{id:"branoc", name:"Branoc", archetype:"Warden", role:"Defender", summary:"A steadfast defender."}],
    profiles:[], selected_profile:"", capabilities:{profiles:false, options:true},
  });
  assert.deepEqual(startupSnapshot(projection, surface), {screen:"startup", ...surface, startup:projection});
});

test("startup actions use the authoritative save and game operations", async () => {
  const calls = [], view = {screen:"main"};
  const runtime = {
    startupStatus:async () => { calls.push("inspect"); return {status:"valid"}; },
    requestNewGame:async () => { calls.push("request"); return {status:"confirmation"}; },
    confirmNewGame:async value => { calls.push(["confirm", value]); return {status:value ? "selection" : "valid"}; },
    continueGame:async () => { calls.push("continue"); return {status:"loaded", view}; },
    startGame:async id => { calls.push(["start", id]); return view; },
  };
  const ops = createStartupOperations(runtime);
  const run = action => ops.execute({kind:"startup", action});
  assert.deepEqual((await run("start_flow")).result, {status:"valid"});
  assert.deepEqual((await run("new_game")).result, {status:"confirmation"});
  assert.deepEqual((await run("cancel_new")).result, {status:"valid"});
  assert.deepEqual((await run("confirm_new")).result, {status:"selection"});
  assert.equal((await run("continue")).view, view);
  assert.deepEqual((await ops.execute({kind:"startup", action:"start", drifter_id:"joruun"})).result,
    {status:"started"});
  assert.deepEqual((await run("retry")).result, {status:"valid"});
  assert.deepEqual((await run("options")).result, {status:"options"});
  assert.deepEqual(calls, ["inspect", "request", ["confirm", false], ["confirm", true],
    "continue", ["start", "joruun"], "inspect"]);
  assert.equal((await run("profile")).accepted, false);
  assert.equal((await run("start")).accepted, false);
});

test("startup rejects overlapping and disposed operations and reports runtime failures", async () => {
  let resolve;
  const ops = createStartupOperations({
    startupStatus:() => new Promise(done => { resolve = done; }),
    startGame:async () => { throw Error("Save changed"); },
  });
  const command = {kind:"startup", action:"start_flow"};
  const pending = ops.execute(command);
  assert.equal((await ops.execute(command)).accepted, false);
  resolve({status:"invalid", error:"Unreadable"});
  assert.deepEqual((await pending).result, {status:"invalid", error:"Unreadable"});
  assert.deepEqual((await ops.execute({kind:"startup", action:"start", drifter_id:"branoc"})).result,
    {status:"blocked", error:"Save changed"});
  const closing = ops.execute(command);
  ops.dispose();
  resolve({status:"missing"});
  assert.equal((await closing).accepted, false);
  assert.equal((await ops.execute(command)).accepted, false);
});

test("contains startup images within shared rectangles without distortion", () => {
  const calls = [], image = {naturalWidth:10, naturalHeight:20}, ctx = new Proxy({}, {
    get:(obj, key) => obj[key] ?? ((...args) => calls.push([key, ...args])),
    set:(obj, key, value) => { obj[key] = value; return true; },
  });
  const frame = {draw:[{type:"image", asset:"drifter:branoc", rect:[1, 2, 30, 40]}]};
  paintPortableFrame(ctx, frame, 100, 100, 100, 100, null, new Map([["drifter:branoc", image]]));
  assert.ok(calls.some(call => call[0] === "drawImage" && call[1] === image && call.slice(2).join() === "6,2,20,40"));
  assert.throws(() => paintPortableFrame(ctx, frame, 100, 100, 100, 100, null), /image is unavailable/);
});

test("passes the authoritative view and viewport to the shared evaluator", () => {
  const view = {
    screen: "main", route_node_id: "approach", adventure_text: "A path.", notice: "Notice.",
    contextual_route_option: {action: "enter_encounter", label: "Enter", enabled: true},
    options: [
      {action: "map", label: "Map", enabled: true},
      {action: "items", label: "Items", enabled: false, disabled_reason: "no_items"},
      {action: "options", label: "Options", enabled: true},
    ],
  };
  const snapshot = overworldSnapshot(view, surface);
  assert.deepEqual(snapshot, {screen: "overworld", ...surface, view});
  assert.equal(snapshot.view, view);
  assert.equal(snapshot.commands, undefined);
  assert.equal(overworldSnapshot({...view, notice: "Changed"}, surface).view.notice, "Changed");
});

test("rest is passed through without host-created options", () => {
  const rest = overworldSnapshot({screen: "rest", options: []}, surface);
  assert.deepEqual(rest.view, {screen: "rest", options: []});
  assert.equal(rest.commands, undefined);
});

test("overworld snapshots include current platform settings without changing startup", () => {
  const view = {screen:"options"};
  const platform = {sound_enabled:true, fullscreen:false, volume:30};
  assert.deepEqual(overworldSnapshot(view, surface, platform), {screen:"overworld", ...surface, platform, view});
  assert.equal(startupSnapshot(view, surface).platform, undefined);
});

test("platform settings use local services, clamp volume and never submit gameplay", async () => {
  const calls = [], state = {sound_enabled:false, fullscreen:false, volume:95};
  const platform = {
    read: () => ({...state}),
    toggleSound() { calls.push("sound"); state.sound_enabled = !state.sound_enabled; },
    async toggleFullscreen() { calls.push("fullscreen"); state.fullscreen = !state.fullscreen; },
    setVolume(value) { calls.push(value); state.volume = value; },
  };
  const operations = createPortableOverworldOperations({submitAcknowledged() { throw Error("Unexpected Python submission"); }},
    () => { throw Error("Unexpected gameplay view"); }, platform);
  for (const action of ["sound", "fullscreen", "volume_up", "volume_down", "volume_down"]) {
    assert.deepEqual(await operations.execute({kind:"platform_setting", action}, null), {accepted:true});
  }
  assert.deepEqual(calls, ["sound", "fullscreen", 100, 90, 80]);
  assert.deepEqual(state, {sound_enabled:true, fullscreen:true, volume:80});
  state.volume = 3;
  await operations.execute({kind:"platform_setting", action:"volume_down"});
  assert.equal(state.volume, 0);
  state.volume = NaN;
  assert.deepEqual(await operations.execute({kind:"platform_setting", action:"volume_up"}), {accepted:false});
  assert.deepEqual(await operations.execute({kind:"platform_setting", action:"unknown"}), {accepted:false});
  operations.dispose();
  assert.deepEqual(await operations.execute({kind:"platform_setting", action:"sound"}), {accepted:false});
});

test("overworld bindings submit unchanged and present the authoritative view, including rejections", async () => {
  const calls = [], view = {screen:"map_inspect", ui_state_token:"session:next"};
  const commands = [
    {kind:"overworld_action", action:"map"},
    {kind:"overworld_action", action:"options"},
    {kind:"overworld_item", selection_key:"carried:tonic"},
    {kind:"character_target", drifter_id:"branoc"},
    {kind:"equipment_confirmation", confirmed:false},
  ];
  let accepted = true;
  const operations = createPortableOverworldOperations({
    async submitAcknowledged(command, token) {
      calls.push(["submit", command, token]);
      return {accepted, reason:accepted ? null : "stale_state", view};
    },
  }, async next => { calls.push(["present", next]); });
  for (const command of commands) {
    accepted = command !== commands.at(-1);
    const result = await operations.execute(command, "session:previous");
    assert.equal(result.accepted, accepted);
    assert.equal(calls.at(-2)[1], command);
    assert.deepEqual(calls.slice(-2), [["submit", command, "session:previous"], ["present", view]]);
  }
});

test("overworld operations reject overlap and missing tokens, then allow retry after failure", async () => {
  let finish, attempts = 0;
  const operations = createPortableOverworldOperations({
    submitAcknowledged() {
      attempts++;
      if (attempts === 1) return new Promise(resolve => { finish = resolve; });
      if (attempts === 2) return Promise.reject(Error("Runtime unavailable"));
      return Promise.resolve({accepted:true, view:{screen:"hub"}});
    },
  }, () => {});
  const command = {kind:"overworld_action", action:"back"};
  assert.equal((await operations.execute(command, null)).accepted, false);
  const first = operations.execute(command, "one");
  assert.equal((await operations.execute(command, "one")).accepted, false);
  finish({accepted:false, reason:"stale_state", view:{screen:"hub"}});
  assert.equal((await first).accepted, false);
  await assert.rejects(operations.execute(command, "two"), /Runtime unavailable/);
  assert.equal((await operations.execute(command, "two")).accepted, true);
  operations.dispose();
  assert.equal((await operations.execute(command, "two")).accepted, false);
  assert.equal(attempts, 3);
});

function fakeModule() {
  const encoder = new TextEncoder(), decoder = new TextDecoder();
  let cursor = 16, frame = {abi: 1, active: true, draw: [], nodes: [], focus: ""};
  const calls = [];
  const module = {
    HEAPU8: new Uint8Array(4096),
    _malloc(size) {
      const ptr = cursor;
      cursor += size;
      if (cursor > module.HEAPU8.length) {
        const next = new Uint8Array(cursor * 2);
        next.set(module.HEAPU8);
        module.HEAPU8 = next;
      }
      return ptr;
    },
    _free(ptr) { calls.push(["free", ptr]); },
    UTF8ToString(ptr) {
      const end = module.HEAPU8.indexOf(0, ptr);
      return decoder.decode(module.HEAPU8.subarray(ptr, end));
    },
    _dd_ui_create: () => 7,
    _dd_ui_destroy: handle => calls.push(["destroy", handle]),
    _dd_ui_update(handle, ptr) {
      calls.push(["update", handle, JSON.parse(module.UTF8ToString(ptr))]);
      return 1;
    },
    _dd_ui_event(handle, ptr) {
      calls.push(["event", handle, JSON.parse(module.UTF8ToString(ptr))]);
      return 0;
    },
    _dd_ui_feedback(handle, ptr) {
      calls.push(["feedback", handle, JSON.parse(module.UTF8ToString(ptr))]);
      const output = encoder.encode("[]");
      const result = module._malloc(output.length + 1);
      module.HEAPU8.set(output, result);
      module.HEAPU8[result + output.length] = 0;
      return result;
    },
    _dd_ui_frame() {
      const bytes = encoder.encode(JSON.stringify(frame));
      const ptr = module._malloc(bytes.length + 1);
      module.HEAPU8.set(bytes, ptr);
      module.HEAPU8[ptr + bytes.length] = 0;
      return ptr;
    },
  };
  return {module, calls, setFrame: value => { frame = value; }};
}

test("bridge copies UTF-8, refreshes grown heaps and reuses unchanged frames", () => {
  const fake = fakeModule(), bridge = createPortableBridge(fake.module);
  const snapshot = {text: "Aé".repeat(3000)};
  bridge.update(snapshot);
  assert.deepEqual(fake.calls[0], ["update", 7, snapshot]);
  assert.equal(bridge.event({type: "focus", id: "option:map"}), 0);
  assert.deepEqual(bridge.feedback({event_id: "event-1"}, {enemy: [1300, 820]}), []);
  const first = bridge.frame();
  assert.equal(bridge.frame(), first);
  fake.setFrame({abi: 1, active: true, draw: [], nodes: [], focus: "option:map"});
  assert.notEqual(bridge.frame(), first);
  bridge.dispose();
  bridge.dispose();
  assert.equal(fake.calls.filter(c => c[0] === "destroy").length, 1);
  assert.throws(() => bridge.event({type: "activate"}), /closed/);
});

test("bridge rejects invalid snapshots and incompatible frames", () => {
  const fake = fakeModule();
  fake.module._dd_ui_update = () => 0;
  const bridge = createPortableBridge(fake.module);
  assert.throws(() => bridge.update({}), /rejected/);
  fake.setFrame({abi: 2, draw: [], nodes: []});
  assert.throws(() => bridge.frame(), /Unsupported/);
  bridge.dispose();
});

test("loader rejects a changed WASM artifact before instantiation", async () => {
  const hash = value => createHash("sha256").update(value).digest("hex");
  const glue = "export default () => {};", wasm = "expected wasm", fonts = "{}";
  const ui = {abi: 1, fonts: {"font_manifest.json": hash(fonts)}};
  ui.identity_sha256 = hash(JSON.stringify(ui));
  const manifest = {schema: 1, target: "wasm32", ui,
    files: {"ui.mjs": hash(glue), "ui.wasm": hash(wasm)}};
  const original = globalThis.fetch;
  globalThis.fetch = async url => {
    const name = new URL(url).pathname.split("/").at(-1);
    const bytes = {"manifest.json": JSON.stringify(manifest), "ui.mjs": glue,
      "ui.wasm": "changed wasm", "font_manifest.json": fonts}[name];
    assert.notEqual(bytes, undefined);
    return new Response(bytes);
  };
  try {
    await assert.rejects(loadPortableUI(), /Portable UI resource changed: ui\.wasm/);
  } finally { globalThis.fetch = original; }
});

test("loader closes atlases decoded after another atlas fails", async () => {
  const hash = value => createHash("sha256").update(value).digest("hex");
  const faces = ["gelasio_regular", "gelasio_bold", "noto_sans_regular", "noto_sans_bold"];
  const fontManifest = JSON.stringify({schema: 1, faces: Object.fromEntries(faces.map(face =>
    [face, {atlas: `${face}.png`, width: 1, height: 1, sha256: hash(face)}]))});
  const fonts = {"font_manifest.json": hash(fontManifest),
    ...Object.fromEntries(faces.map(face => [`${face}.png`, hash(face)]))};
  const ui = {abi: 1, fonts: Object.fromEntries(Object.keys(fonts).sort().map(key => [key, fonts[key]]))};
  ui.identity_sha256 = hash(JSON.stringify(ui));
  const manifest = {schema: 1, target: "wasm32", ui,
    files: {"ui.mjs": hash("glue"), "ui.wasm": hash("wasm")}};
  const files = {"manifest.json": JSON.stringify(manifest), "font_manifest.json": fontManifest,
    "ui.mjs": "glue", "ui.wasm": "wasm", ...Object.fromEntries(faces.map(face => [`${face}.png`, face]))};
  const originalFetch = globalThis.fetch, originalBitmap = globalThis.createImageBitmap;
  let ready;
  const started = new Promise(resolve => { ready = resolve; });
  const decodes = new Map(), closed = [];
  globalThis.fetch = async url => new Response(files[new URL(url).pathname.split("/").at(-1)]);
  globalThis.createImageBitmap = async blob => {
    const face = await blob.text();
    return new Promise((resolve, reject) => {
      decodes.set(face, {resolve, reject});
      if (decodes.size === faces.length) ready();
    });
  };
  try {
    const rejected = assert.rejects(loadPortableUI(), /decode failed/);
    await started;
    decodes.get(faces[1]).reject(Error("decode failed"));
    await new Promise(resolve => setImmediate(resolve));
    for (const face of [faces[0], faces[2], faces[3]]) {
      decodes.get(face).resolve({width: 1, height: 1, close() { closed.push(face); }});
    }
    await rejected;
    assert.deepEqual(closed.sort(), [faces[0], faces[2], faces[3]].sort());
  } finally {
    globalThis.fetch = originalFetch;
    if (originalBitmap === undefined) delete globalThis.createImageBitmap;
    else globalThis.createImageBitmap = originalBitmap;
  }
});

test("paints core glyph rectangles from the selected shared atlas", () => {
  const calls = [];
  const ctx = new Proxy({}, {get: (obj, key) => obj[key] ?? ((...args) => calls.push([key, ...args])),
    set: (obj, key, value) => { obj[key] = value; return true; }});
  const atlas = {};
  const palette = {get(face, color) { calls.push(["face", face, color]); return atlas; }};
  const frame = {draw: [{type: "text", color: "#FFF0CDFF", x: 1, y: 2, size: 16,
    font: "serif", weight: 700, atlas: "gelasio_bold.png", glyphs: [
      {src: [2, 3, 4, 5], rect: [10, 11, 12, 13]}, {src: [0, 0, 0, 0], rect: [0, 0, 0, 0]},
    ]}]};
  paintPortableFrame(ctx, frame, 800, 450, 1600, 900, palette);
  assert.deepEqual(calls.find(c => c[0] === "face"), ["face", "gelasio_bold", "#FFF0CDFF"]);
  assert.deepEqual(calls.filter(c => c[0] === "drawImage"), [["drawImage", atlas, 2, 3, 4, 5, 10, 11, 12, 13]]);
  assert.throws(() => paintPortableFrame(ctx, {draw: [{type: "text", ...frame.draw[0], atlas: "wrong.png"}]}, 1, 1, 1, 1, palette), /mismatch/);
});

test("adjacent translucent rectangles share physical pixel edges at fractional scale", () => {
  const calls = [];
  const ctx = {setTransform(...args) { calls.push(["transform", ...args]); }, clearRect() {},
    fillRect(...args) { calls.push(["fill", ...args]); }};
  paintPortableFrame(ctx, {draw: [
    {type: "fill", rect: [0.1875, 0, 26, 10], color: "#25231ADC"},
    {type: "fill", rect: [26.1875, 0, 26, 10], color: "#25231ADC"},
  ]}, 100, 10, 125, 13, null);
  const fills = calls.filter(call => call[0] === "fill");
  assert.deepEqual(fills, [["fill", 0, 0, 33, 13], ["fill", 33, 0, 32, 13]]);
});

test("atlas tints are cached and bounded", () => {
  const canvases = [];
  const makeCanvas = () => {
    const canvas = {width: 0, height: 0, getContext: () => ({drawImage() {}, fillRect() {}})};
    canvases.push(canvas);
    return canvas;
  };
  const palette = createAtlasPalette(new Map([["face", {width: 16, height: 32}]]), makeCanvas);
  const first = palette.get("face", "#000000FF");
  assert.equal(palette.get("face", "#000000FF"), first);
  for (let i = 1; i <= 8; i++) palette.get("face", `#${String(i).padStart(8, "0")}`);
  assert.equal(first.width, 0);
  palette.dispose();
  assert.ok(canvases.every(c => c.width === 0));
});

test("retains the originating focus through a legacy screen and a suspended overlay", async () => {
  const doc = {activeElement: null, hidden: false};
  class Element {
    constructor(tag) {
      this.tag = tag; this.children = []; this.dataset = {}; this.listeners = new Map();
      this.style = {setProperty() {}, removeProperty() {}};
    }
    setAttribute() {}
    removeAttribute() {}
    addEventListener(type, fn, options = {}) {
      const list = this.listeners.get(type) ?? [];
      list.push({fn, signal: options.signal}); this.listeners.set(type, list);
    }
    emit(type, fields = {}) {
      const event = {target: this, preventDefault() {}, stopPropagation() {}, ...fields};
      for (let node = this; node; node = node.parent) {
        for (const {fn, signal} of node.listeners.get(type) ?? []) if (!signal?.aborted) fn(event);
      }
    }
    append(...items) { for (const item of items) { item.parent = this; this.children.push(item); } }
    replaceChildren(...items) {
      for (const child of [...this.children]) child.remove();
      this.append(...items);
    }
    insertBefore(item, before) {
      if (item.parent) item.remove();
      item.parent = this;
      const index = before ? this.children.indexOf(before) : -1;
      this.children.splice(index < 0 ? this.children.length : index, 0, item);
    }
    contains(item) { return Boolean(item && (item === this || this.children.some(child => child.contains(item)))); }
    remove() {
      if (this.contains(doc.activeElement)) doc.activeElement = null;
      if (this.parent) this.parent.children.splice(this.parent.children.indexOf(this), 1);
      this.parent = null;
    }
    focus() { if (doc.activeElement !== this) { doc.activeElement = this; this.emit("focusin"); } }
    getBoundingClientRect() { return {left: 0, top: 0, width: 800, height: 450}; }
    getContext() { return {setTransform() {}, clearRect() {}}; }
  }
  const documentStub = Object.assign(new Element("document"), doc, {createElement: tag => new Element(tag), querySelector: () => null});
  // Element methods use the same active-element holder as the document.
  Object.defineProperty(documentStub, "activeElement", {get: () => doc.activeElement, set: value => { doc.activeElement = value; }});
  const globals = {
    document: documentStub, window: Object.assign(new Element("window"), {devicePixelRatio: 1}),
    getComputedStyle: () => ({}), ResizeObserver: class { observe() {} disconnect() {} },
    cancelAnimationFrame() {}, requestAnimationFrame: () => 1,
  };
  const prior = new Map(Object.keys(globals).map(key => [key, Object.getOwnPropertyDescriptor(globalThis, key)]));
  for (const [key, value] of Object.entries(globals)) Object.defineProperty(globalThis, key, {configurable: true, writable: true, value});
  let hud;
  try {
    const nodes = ["character", "map", "options"].map((action, index) => ({id: `option:${action}`, role: "button",
      label: action, enabled: true, rect: [index * 50, 10, 50, 40]}));
    nodes.push({id: "local:options", role: "button", label: "Options", enabled: true, rect: [150, 10, 50, 40]});
    nodes.push({id: "platform:volume", role: "button", label: "Volume up", enabled: true, rect: [200, 10, 50, 40]});
    const bindings = ["character", "map", "options"].map(action => ({id: `option:${action}`,
      kind: action === "options" ? "options" : "action",
      enabled: true, command: {kind: "overworld_action", action}}));
    bindings.push({id: "local:options", kind: "options", enabled: true, command: null});
    bindings.push({id: "platform:volume", kind: "platform_setting", enabled: true,
      command: {kind: "platform_setting", action: "volume_up"}});
    let frame = {abi: 1, active: true, focus: "", draw: [], nodes, bindings};
    let context, token = 0;
    const acknowledgments = [], snapshots = [];
    const core = {identity: {}, atlases: new Map(), update(snapshot) {
        snapshots.push(snapshot);
        const next = JSON.stringify([snapshot.view.route_node_id, snapshot.view.ui_state_token]);
        if (frame.command && next !== context) frame = {...frame, command_valid: false};
        context = next;
      }, frame: () => frame, dispose() {},
      event(input) {
        if (input.type === "ack") {
          if (input.token === frame.command_token) {
            acknowledgments.push(input);
            const {command, command_token, command_valid, ...rest} = frame;
            frame = rest;
          }
          return 0;
        }
        if (input.type === "focus") frame = {...frame, focus: input.id, command: undefined};
        if (input.type === "activate" && !frame.command) {
          frame = {...frame, command: input.id ?? frame.focus, command_token: String(++token), command_valid: true};
          return 1;
        }
        return 0;
      }};
    const commands = [], tokens = [], errors = [], host = new Element("host");
    let localOptions = 0, respond = () => { hud.unmount(); };
    const platformState = {sound_enabled:true, fullscreen:false, volume:30};
    const platform = {read: () => ({...platformState}), setVolume: value => { platformState.volume = value; }};
    const settings = createPortableOverworldOperations(null, null, platform);
    hud = createPortableSurface(core, {platform, onCommand: (command, token) => {
      if (command.kind === "platform_setting") return settings.execute(command, token);
      commands.push(command); tokens.push(token); return respond();
    },
      onOptions() { localOptions++; }, onError: error => errors.push(error)});
    const view = {screen: "main", route_node_id: "r1", ui_state_token: "session:state:1", options: [{action: "character", label: "Character", enabled: true},
      {action: "map", label: "Map", enabled: true}]};
    hud.mount(host, view);
    assert.ok(getPortableUiHost());
    const proxy = id => host.children[0].children[1].children.find(node => node.dataset.portableUiId === id);
    proxy("option:character").focus();
    proxy("option:character").emit("keydown", {key: "Enter"});
    await new Promise(resolve => setImmediate(resolve));
    assert.deepEqual(commands, [{kind: "overworld_action", action: "character"}]);
    assert.equal(getPortableUiHost(), null);
    hud.mount(host, view); // Legacy Character -> Back.
    assert.equal(doc.activeElement, proxy("option:character"));
    proxy("option:map").focus();
    hud.suspend(true);
    doc.activeElement = null;
    hud.suspend(false);
    assert.equal(doc.activeElement, proxy("option:map"));
    proxy("option:options").focus();
    proxy("option:options").emit("keydown", {key: "Enter"});
    await new Promise(resolve => setImmediate(resolve));
    assert.deepEqual(commands.at(-1), {kind: "overworld_action", action: "options"});
    assert.equal(localOptions, 0, "An offered Options action must retain its payload");
    hud.mount(host, {...view, screen: "rest"});
    proxy("local:options").focus();
    proxy("local:options").emit("keydown", {key: "Enter"});
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(localOptions, 1, "A local fallback must use the host settings handler");
    proxy("platform:volume").focus();
    proxy("platform:volume").emit("keydown", {key: "Enter"});
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(acknowledgments.at(-1).outcome, "accepted");
    assert.equal(snapshots.at(-1).view.screen, "rest");
    assert.equal(snapshots.at(-1).platform.volume, 40, "The same view is refreshed after a local action");
    platformState.fullscreen = true;
    hud.refresh();
    assert.equal(snapshots.at(-1).platform.fullscreen, true, "External settings changes refresh the frame");

    // A fresh object with equivalent authoritative state must still dispatch once.
    respond = () => true;
    hud.mount(host, view);
    proxy("option:map").focus();
    proxy("option:map").emit("keydown", {key: "Enter"});
    hud.mount(host, {...view});
    const before = commands.length;
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(commands.length, before + 1);
    assert.equal(acknowledgments.at(-1).outcome, "accepted");

    // A changed context cancels the queued command, even if the old view returns.
    proxy("option:map").emit("keydown", {key: "Enter"});
    hud.mount(host, {...view, route_node_id: "r2"});
    hud.mount(host, view);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(commands.length, before + 1);
    assert.equal(acknowledgments.at(-1).outcome, "cancelled");

    proxy("option:map").emit("keydown", {key: "Enter"});
    hud.mount(host, {...view, ui_state_token: "session:replacement:1"});
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(commands.length, before + 1);
    assert.equal(acknowledgments.at(-1).outcome, "cancelled");
    hud.mount(host, view);

    // Rejection releases the token so a deliberate retry can be submitted.
    respond = () => ({accepted: false});
    proxy("option:map").emit("keydown", {key: "Enter"});
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(acknowledgments.at(-1).outcome, "rejected");
    respond = () => true;
    proxy("option:map").emit("keydown", {key: "Enter"});
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(commands.length, before + 3);
    assert.equal(acknowledgments.at(-1).outcome, "accepted");
    assert.equal(tokens.at(-1), view.ui_state_token);

    // Updates and repeated input cannot release an in-flight submission.
    let finish;
    respond = () => new Promise(resolve => { finish = resolve; });
    proxy("option:map").emit("keydown", {key: "Enter"});
    await Promise.resolve();
    assert.equal(commands.length, before + 4);
    hud.mount(host, {...view, notice: "Unrelated presentation update"});
    proxy("option:map").emit("keydown", {key: "Enter"});
    assert.equal(commands.length, before + 4);
    finish(false);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(acknowledgments.at(-1).outcome, "rejected");
    const warn = console.warn;
    try {
      console.warn = () => {};
      respond = () => Promise.reject(Error("Submission failed"));
      proxy("option:map").emit("keydown", {key: "Enter"});
      await new Promise(resolve => setImmediate(resolve));
      assert.equal(acknowledgments.at(-1).outcome, "rejected");
    } finally { console.warn = warn; }
    respond = () => true;
    proxy("option:map").emit("keydown", {key: "Enter"});
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(acknowledgments.at(-1).outcome, "accepted");
    assert.deepEqual(errors, []);
  } finally {
    hud?.dispose();
    for (const [key, descriptor] of prior) {
      if (descriptor) Object.defineProperty(globalThis, key, descriptor);
      else delete globalThis[key];
    }
  }
});
