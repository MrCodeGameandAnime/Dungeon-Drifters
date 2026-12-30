import {
  loadPortableUI, overworldSnapshot, startupSnapshot, startupProjection, createStartupOperations,
  createPortableOverworldOperations,
} from "./portable_ui.mjs";

function rectOf(rect) {
  if (!Array.isArray(rect) || rect.length !== 4 || !rect.every(Number.isFinite) || rect[2] < 0 || rect[3] < 0) {
    throw Error("Invalid portable UI rectangle");
  }
  return rect;
}

let activeHost = null;

// Read-only inspection of the mounted host; subscribers receive copies of core frames.
export function getPortableUiHost() { return activeHost; }

function roundedPath(ctx, x, y, w, h, radius) {
  const r = Math.max(0, Math.min(radius || 0, w / 2, h / 2));
  ctx.beginPath();
  if (ctx.roundRect) {
    ctx.roundRect(x, y, w, h, r);
    return;
  }
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + w - r, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r);
  ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

export function createAtlasPalette(atlases, makeCanvas = () => document.createElement("canvas")) {
  const tinted = new Map();
  return {
    get(face, color) {
      const key = `${face}:${color}`;
      if (tinted.has(key)) {
        const canvas = tinted.get(key);
        tinted.delete(key);
        tinted.set(key, canvas);
        return canvas;
      }
      const image = atlases.get(face);
      if (!image) throw Error(`Portable UI font is unavailable: ${face}`);
      const canvas = makeCanvas();
      canvas.width = image.width;
      canvas.height = image.height;
      const ctx = canvas.getContext("2d");
      if (!ctx) throw Error("Canvas 2D is unavailable");
      ctx.drawImage(image, 0, 0);
      ctx.globalCompositeOperation = "source-in";
      ctx.fillStyle = color;
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.globalCompositeOperation = "source-over";
      if (tinted.size >= 8) {
        const oldest = tinted.keys().next().value;
        const old = tinted.get(oldest);
        old.width = 0; old.height = 0;
        tinted.delete(oldest);
      }
      tinted.set(key, canvas);
      return canvas;
    },
    dispose() {
      for (const canvas of tinted.values()) { canvas.width = 0; canvas.height = 0; }
      tinted.clear();
    },
  };
}

// Interpret only core-provided primitives; no layout or screen policy lives here.
export function paintPortableFrame(ctx, frame, width, height, pixelWidth, pixelHeight, palette, images = null) {
  const sx = pixelWidth / width, sy = pixelHeight / height;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, pixelWidth, pixelHeight);
  ctx.setTransform(sx, 0, 0, sy, 0, 0);
  ctx.globalCompositeOperation = "source-over";
  for (const op of frame.draw) {
    if (op.type === "image") {
      const image = images?.get(op.asset);
      if (!image) throw Error(`Portable UI image is unavailable: ${op.asset}`);
      const [x, y, w, h] = rectOf(op.rect);
      const iw = image.naturalWidth || image.width, ih = image.naturalHeight || image.height;
      if (![iw, ih].every(n => Number.isFinite(n) && n > 0)) throw Error(`Invalid portable UI image: ${op.asset}`);
      if (w && h) {
        const scale = Math.min(w / iw, h / ih), dw = iw * scale, dh = ih * scale;
        ctx.drawImage(image, x + (w - dw) / 2, y + (h - dh) / 2, dw, dh);
      }
      continue;
    }
    if (!/^#[0-9a-f]{8}$/i.test(op.color)) throw Error("Invalid portable UI color");
    if (op.type === "text") {
      if (![op.x, op.y, op.size].every(Number.isFinite) || op.size <= 0 ||
          !["sans", "serif"].includes(op.font) || ![400, 700].includes(op.weight) || !Array.isArray(op.glyphs)) {
        throw Error("Unsupported portable UI text");
      }
      const face = `${op.font === "serif" ? "gelasio" : "noto_sans"}_${op.weight === 700 ? "bold" : "regular"}`;
      if (op.atlas && op.atlas !== `${face}.png`) throw Error("Portable UI font face mismatch");
      const atlas = palette.get(face, op.color);
      for (const glyph of op.glyphs) {
        const src = rectOf(glyph.src), dst = rectOf(glyph.rect);
        if (src[2] && src[3] && dst[2] && dst[3]) ctx.drawImage(atlas, ...src, ...dst);
      }
    } else if (op.type === "ellipse_stroke") {
      const [x, y, w, h] = rectOf(op.rect);
      if (!w || !h) continue;
      const cx = x + w / 2, cy = y + h / 2;
      ctx.beginPath();
      ctx.moveTo(x + w, cy);
      for (let i = 1; i <= 32; ++i) {
        const angle = i * (6.283185307179586 / 32);
        ctx.lineTo(cx + Math.cos(angle) * w / 2, cy + Math.sin(angle) * h / 2);
      }
      ctx.closePath();
      ctx.strokeStyle = op.color;
      ctx.lineWidth = 1;
      ctx.stroke();
    } else if (op.type === "fill" || op.type === "stroke") {
      let [x, y, w, h] = rectOf(op.rect);
      if (op.type === "fill") {
        ctx.fillStyle = op.color;
        if (!op.radius) {
          // Adjacent translucent rectangles must share a physical pixel edge;
          // fractional Canvas coverage otherwise leaves a visible seam.
          const left = Math.round(x * sx), top = Math.round(y * sy);
          const right = Math.round((x + w) * sx), bottom = Math.round((y + h) * sy);
          ctx.setTransform(1, 0, 0, 1, 0, 0);
          ctx.fillRect(left, top, right - left, bottom - top);
          ctx.setTransform(sx, 0, 0, sy, 0, 0);
        } else {
          roundedPath(ctx, x, y, w, h, op.radius);
          ctx.fill();
        }
      } else {
        const line = Math.max(0, Math.min(op.width ?? op.stroke_width ?? 1, w, h));
        if (!line) continue;
        ctx.strokeStyle = op.color;
        ctx.lineWidth = line;
        x += line / 2; y += line / 2; w -= line; h -= line;
        roundedPath(ctx, x, y, w, h, Math.max(0, (op.radius || 0) - line / 2));
        ctx.stroke();
      }
    } else {
      throw Error(`Unsupported portable UI primitive: ${op.type}`);
    }
  }
}

export async function createPortableHud({runtime, onView, onCommand, onOptions, onError, platform}) {
  const core = await loadPortableUI();
  const operations = runtime ? createPortableOverworldOperations(runtime, onView, platform) : null;
  const surface = createPortableSurface(core, {
    onCommand: operations ? (command, token) => operations.execute(command, token) : onCommand,
    onOptions, onError, platform,
  });
  return {
    get mounted() { return surface.mounted; },
    get healthy() { return surface.healthy; },
    mount: (host, view) => surface.mount(host, view),
    refresh: () => surface.refresh(),
    unmount: () => surface.unmount(),
    dispose() { operations?.dispose(); surface.dispose(); },
  };
}

async function loadStartupImages(drifters, logoUrl) {
  const entries = [["logo", logoUrl], ...drifters.map(d => [`drifter:${d.drifter_id}`, d.sprite_url])];
  const images = new Map();
  await Promise.all(entries.map(async ([key, url]) => {
    if (!url) throw Error(`Missing portable UI image: ${key}`);
    const image = new Image();
    image.src = url;
    await image.decode();
    images.set(key, image);
  }));
  return images;
}

export async function createPortableStartup({
  runtime, drifters, logoUrl, onEnter, onOptions, onBackdrop, onError, beforeAction,
}) {
  const [images, status] = await Promise.all([
    loadStartupImages(drifters, logoUrl), runtime.startupStatus(),
  ]);
  const core = await loadPortableUI();
  const operations = createStartupOperations(runtime);
  let projection = startupProjection(status, drifters), host = null, backdrop = null, closed = false;
  let restartRequested = false;
  const surface = createPortableSurface(core, {
    snapshotFor: startupSnapshot, images, onError,
    async onCommand(command) {
      beforeAction?.(command);
      return await operations.execute(command);
    },
    onFrame(frame) {
      if (frame.backdrop !== backdrop) {
        backdrop = frame.backdrop;
        onBackdrop(backdrop);
      }
    },
    onAcknowledged(response, outcome) {
      if (closed || outcome !== "accepted" || !response?.result) return;
      const result = response.result;
      if (result.status === "loaded" || result.status === "started") {
        if (response.view) onEnter(response.view);
        return;
      }
      if (result.status === "options") { onOptions(); return; }
      if (["missing", "valid", "invalid"].includes(result.status)) {
        projection = startupProjection(result, drifters);
      } else if (result.status === "blocked") {
        projection = {...projection, error: result.error || ""};
      }
      if (host) surface.mount(host, projection);
      if (restartRequested && result.status !== "options") {
        restartRequested = false;
        if (result.status === "valid") queueMicrotask(() => {
          if (!closed) surface.activateCommand("startup", "new_game");
        });
      }
    },
  });
  return {
    get healthy() { return surface.healthy; },
    mount(nextHost) {
      if (closed) throw Error("Portable startup is closed");
      host = nextHost;
      surface.mount(host, projection);
    },
    newGame() {
      restartRequested = true;
      const activated = surface.activateCommand("startup", "start_flow");
      if (!activated) restartRequested = false;
      return activated;
    },
    dispose() {
      if (closed) return;
      closed = true;
      host = null;
      operations.dispose();
      surface.dispose();
      images.clear();
    },
  };
}

export function createPortableSurface(core, {
  onCommand, onOptions = () => false, onError, snapshotFor = overworldSnapshot, images = null,
  onFrame = null, onAcknowledged = null, platform = null,
}) {
  let surface;
  const palette = createAtlasPalette(core.atlases);
  try {
    surface = document.createElement("div");
    surface.className = "portable-ui-surface";
    surface.setAttribute("role", "group");
    surface.setAttribute("aria-label", "Overworld controls");
    surface.dataset.portableUiAbi = String(core.identity.abi);
    surface.dataset.portableUiIdentity = core.identity.identitySha256;
    surface.dataset.portableUiWasm = core.identity.wasmSha256;
    surface.dataset.portableUiModule = core.identity.moduleUrl;
    const canvas = document.createElement("canvas");
    canvas.className = "portable-ui-canvas";
    canvas.setAttribute("aria-hidden", "true");
    const ctx = canvas.getContext("2d");
    if (!ctx) throw Error("Canvas 2D is unavailable");
    const proxies = document.createElement("div");
    proxies.className = "portable-ui-proxies";
    const hitRegions = document.createElement("div");
    hitRegions.className = "portable-ui-hit-regions";
    hitRegions.setAttribute("aria-hidden", "true");
    surface.append(canvas, proxies, hitRegions);

    let host = null, view = null, env = null, frame = null, commands = new Map();
    let nodes = new Map(), pointer = null, suspended = false, restoreId = null, returnFocusId = null;
    let syncingFocus = false, pending = false, failed = false, failure = null, disposed = false;
    let lastSnapshot = null, sequence = 0, mountEpoch = 0;
    const navigationFocus = [];
    let missingGlyphs = 0;
    let padFrame = 0, padButtons = [];
    const subscribers = new Set();
    const copy = value => JSON.parse(JSON.stringify(value));
    const inspection = Object.freeze({
      identity: core.identity,
      getFrame: () => frame ? copy(frame) : null,
      getSnapshot: () => lastSnapshot ? JSON.parse(lastSnapshot) : null,
      subscribe(listener) {
        if (typeof listener !== "function") throw TypeError("A portable UI listener is required");
        subscribers.add(listener);
        return () => subscribers.delete(listener);
      },
    });
    function publish(event) {
      if (!subscribers.size) return;
      const record = {sequence: ++sequence, input: event, frame};
      for (const subscriber of subscribers) {
        try { subscriber(copy(record)); }
        catch (error) { console.warn("Portable UI observer failed", error); }
      }
    }
    const listeners = new AbortController();
    const listen = (target, type, fn, options = {}) =>
      target.addEventListener(type, fn, {...options, signal: listeners.signal});

    function fail(error) {
      if (failed || disposed) return;
      failed = true;
      failure = error;
      const held = pointer !== null;
      releasePointer();
      if (held) {
        try { core.event({type: "pointer_cancel"}); } catch { /* The core may have failed. */ }
      }
      surface.inert = true;
      if (activeHost === inspection) activeHost = null;
      onError(error);
    }

    function focusProxy(id) {
      const node = nodes.get(id);
      if (!node || node.disabled || suspended) return;
      syncingFocus = true;
      try { node.focus({preventScroll: true}); }
      finally { syncingFocus = false; }
    }

    function render(forceFocus = false) {
      if (!frame?.active) throw Error("Portable UI did not activate");
      if (!env) return;
      const {width, height, scale} = env;
      surface.dataset.portableUiMissingGlyphs = String(frame.missing_glyphs ?? 0);
      if (frame.missing_glyphs && frame.missing_glyphs !== missingGlyphs) {
        console.warn(`Portable UI font replaced ${frame.missing_glyphs} unsupported glyphs`);
      }
      missingGlyphs = frame.missing_glyphs ?? 0;
      const pw = Math.max(1, Math.round(width * scale));
      const ph = Math.max(1, Math.round(height * scale));
      if (canvas.width !== pw) canvas.width = pw;
      if (canvas.height !== ph) canvas.height = ph;
      paintPortableFrame(ctx, frame, width, height, pw, ph, palette, images);
      onFrame?.(frame);

      const hadFocus = surface.contains(document.activeElement);
      const next = new Map();
      for (const [index, item] of frame.nodes.entries()) {
        if (typeof item.id !== "string" || next.has(item.id) || !["button", "disclosure"].includes(item.role)) {
          throw Error("Invalid portable UI node");
        }
        const [x, y, w, h] = rectOf(item.rect);
        const button = nodes.get(item.id) ?? document.createElement("button");
        button.type = "button";
        button.disabled = !item.enabled;
        button.className = "portable-ui-proxy";
        button.dataset.portableUiId = item.id;
        button.setAttribute("aria-label", item.label ?? "");
        button.setAttribute("aria-disabled", String(!item.enabled));
        if (typeof item.selected === "boolean") button.setAttribute("aria-pressed", String(item.selected));
        else button.removeAttribute("aria-pressed");
        if (item.role === "disclosure") button.setAttribute("aria-expanded", String(Boolean(item.expanded)));
        else button.removeAttribute("aria-expanded");
        const description = item.description || (!item.enabled && commands.get(item.id)?.reason);
        if (description) {
          button.setAttribute("aria-description", String(description));
          if (!item.enabled) button.title = String(description);
          else button.removeAttribute("title");
        } else {
          button.removeAttribute("aria-description");
          button.removeAttribute("title");
        }
        Object.assign(button.style, {left: `${x}px`, top: `${y}px`, width: `${w}px`, height: `${h}px`});
        if (proxies.children[index] !== button) proxies.insertBefore(button, proxies.children[index] ?? null);
        next.set(item.id, button);
      }
      for (const [id, button] of nodes) if (!next.has(id)) button.remove();
      nodes = next;
      // These are pointer surfaces, not additional focusable commands. Events
      // bubble to the same captured-pointer reducer as the visible rail.
      const regions = [];
      if (frame.battle_stage === 1) {
        for (const [id, marker] of Object.entries(frame.battle_layout?.target_markers ?? {})) {
          if (!marker.body_rect) continue;
          const [x, y, w, h] = rectOf(marker.body_rect);
          const region = document.createElement("div");
          region.className = "portable-ui-hit-region";
          region.dataset.targetId = id;
          region.dataset.hitKind = "body";
          Object.assign(region.style, {left: `${x}px`, top: `${y}px`, width: `${w}px`, height: `${h}px`});
          regions.push(region);
        }
      }
      hitRegions.replaceChildren(...regions);
      if (forceFocus || hadFocus) focusProxy(frame.focus);
    }

    function input(event, forceFocus = false) {
      if (disposed || failed || suspended || pending || !env) return;
      try {
        const emitted = core.event(event);
        if (emitted !== 0 && emitted !== 1) throw Error("Portable UI rejected input");
        const next = core.frame();
        const changed = next !== frame;
        frame = next;
        commands = new Map(next.bindings.map(command => [command.id, command]));
        const id = emitted === 1 ? frame.command : null;
        if (changed) render(forceFocus);
        else if (forceFocus) focusProxy(frame.focus);
        publish(event);
        if (emitted !== 1) return;
        const command = commands.get(id);
        if (!command || !command.enabled) throw Error("Portable UI emitted an unavailable command");
        pending = true;
        const token = frame.command_token;
        if (typeof token !== "string" || frame.command_valid !== true) {
          throw Error("Portable UI emitted an invalid command token");
        }
        const epoch = mountEpoch;
        const stateToken = view?.ui_state_token;
        const origin = snapshotFor === overworldSnapshot
          ? {screen: view?.screen, id: command.id, payload: command.command} : null;
        const action = command.kind === "options" && command.command == null
          ? () => onOptions() : () => onCommand(command.command, stateToken);
        Promise.resolve().then(async () => {
          let outcome = "cancelled";
          let result;
          try {
            sync();
            const current = core.frame();
            if (!disposed && !failed && host && !suspended && epoch === mountEpoch &&
                current.command_token === token && current.command_valid === true) {
              result = await action();
              outcome = result === false || result?.accepted === false ? "rejected" : "accepted";
            }
          } catch (error) {
            outcome = "rejected";
            console.warn("Portable UI command rejected", error);
          } finally {
            if (!disposed) {
              const ack = {type: "ack", token, outcome};
              if (result?.result) ack.result = result.result;
              core.event(ack);
              pending = false;
              if (host && epoch === mountEpoch && outcome !== "cancelled") {
                onAcknowledged?.(result, outcome, command.command);
              }
              sync(true);
              if (origin && host && epoch === mountEpoch && outcome === "accepted" &&
                  result?.view?.screen && result.view.screen !== origin.screen) {
                const index = navigationFocus.findLastIndex(entry => entry.screen === result.view.screen);
                if (index < 0) {
                  navigationFocus.push(origin);
                } else {
                  const previous = navigationFocus[index];
                  navigationFocus.splice(index);
                  const binding = [...commands.values()].find(item => item.enabled &&
                    item.id === previous.id && JSON.stringify(item.command) === JSON.stringify(previous.payload));
                  if (binding) input({type: "focus", id: binding.id}, true);
                }
              }
              restoreSurfaceFocus();
            }
          }
        }).catch(fail);
      } catch (error) { fail(error); }
    }

    function restoreSurfaceFocus() {
      if (!returnFocusId || !host || !env || pending || suspended || failed) return;
      const id = returnFocusId;
      returnFocusId = null;
      if (frame?.nodes.some(node => node.id === id && node.enabled)) input({type: "focus", id}, true);
    }

    function sync(force = false) {
      if (!host || !view || suspended || failed || disposed) return;
      const bounds = surface.getBoundingClientRect();
      if (!bounds.width || !bounds.height) return;
      const style = getComputedStyle(surface);
      const inset = side => parseFloat(style[`padding${side}`]) || 0;
      const nextEnv = {
        width: bounds.width, height: bounds.height, scale: window.devicePixelRatio || 1,
        insets: [inset("Left"), inset("Top"), inset("Right"), inset("Bottom")],
      };
      const snapshot = snapshotFor(view, nextEnv, platform?.read());
      const signature = JSON.stringify(snapshot);
      if (!force && signature === lastSnapshot) return;
      const snapshotChanged = signature !== lastSnapshot;
      env = nextEnv;
      try {
        core.update(snapshot);
        lastSnapshot = signature;
        const next = core.frame();
        commands = new Map(next.bindings.map(command => [command.id, command]));
        const changed = next !== frame;
        frame = next;
        if (changed || snapshotChanged) render();
        publish({type: "update", snapshot});
      } catch (error) { fail(error); }
    }

    function point(event) {
      const bounds = surface.getBoundingClientRect();
      return {x: event.clientX - bounds.left, y: event.clientY - bounds.top};
    }
    listen(surface, "pointerdown", event => {
      if (pointer !== null || !event.isPrimary || event.button !== 0 || suspended || pending) return;
      event.preventDefault();
      pointer = event.pointerId;
      try { surface.setPointerCapture(pointer); } catch { /* Capture may be unavailable after cancellation. */ }
      input({type: "pointer_down", ...point(event)}, true);
    });
    listen(surface, "pointermove", event => {
      if (pointer === event.pointerId || (pointer === null && event.pointerType === "mouse")) {
        input({type: "pointer_move", ...point(event)});
      }
    });
    listen(surface, "pointerup", event => {
      if (pointer !== event.pointerId) return;
      event.preventDefault();
      pointer = null;
      input({type: "pointer_up", ...point(event)});
    });
    const cancelPointer = event => {
      if (pointer !== event.pointerId) return;
      pointer = null;
      input({type: "pointer_cancel"});
    };
    listen(surface, "pointercancel", cancelPointer);
    listen(surface, "lostpointercapture", cancelPointer);
    listen(surface, "focusin", event => {
      const id = event.target.dataset.portableUiId;
      if (id && !syncingFocus) input({type: "focus", id});
    });
    listen(surface, "click", event => {
      const id = event.target.dataset.portableUiId;
      // Pointer releases and key presses already went through the reducer.
      if (!id || event.detail !== 0) return;
      event.preventDefault();
      input({type: "activate", id}, true);
    });
    const keys = {ArrowLeft: "left", ArrowRight: "right", ArrowUp: "up", ArrowDown: "down",
      Enter: "activate", " ": "activate", Escape: "back"};
    listen(surface, "keydown", event => {
      if (event.altKey || event.ctrlKey || event.metaKey || suspended || pending) return;
      let type = keys[event.key];
      if (event.key === "Tab") {
        const ids = [...nodes].filter(([, node]) => !node.disabled).map(([id]) => id);
        const at = ids.indexOf(event.target.dataset.portableUiId);
        if (at < 0 || (event.shiftKey ? at === 0 : at === ids.length - 1)) return;
        type = event.shiftKey ? "previous" : "next";
      }
      if (!type) return;
      event.preventDefault();
      event.stopPropagation();
      if (event.repeat && type === "activate") return;
      input({type}, true);
    });
    listen(surface, "keyup", event => {
      if (event.key === " " || event.key === "Enter") event.preventDefault();
    });
    function cancelHeldPointer() {
      if (pointer === null) return;
      releasePointer();
      input({type: "pointer_cancel"});
    }

    function releasePointer() {
      if (pointer === null) return;
      const id = pointer;
      pointer = null;
      try { if (surface.hasPointerCapture(id)) surface.releasePointerCapture(id); }
      catch { /* Capture may already have been released by the browser. */ }
    }
    listen(window, "blur", cancelHeldPointer);
    listen(document, "visibilitychange", () => { if (document.hidden) cancelHeldPointer(); });

    function pollPad() {
      if (!host) return;
      const pad = Array.from(navigator.getGamepads?.() ?? []).find(p => p?.mapping === "standard");
      if (!pad) { padFrame = 0; padButtons = []; return; }
      const buttons = pad?.buttons ?? [];
      const pressed = index => Boolean(buttons[index]?.pressed) && !padButtons[index];
      if (!suspended && !pending && !document.hidden && !document.querySelector("dialog[open]")) {
        const actions = [[12, "up"], [13, "down"], [14, "left"], [15, "right"],
          [4, "previous"], [5, "next"], [0, "activate"], [1, "back"]];
        for (const [index, type] of actions) if (pressed(index)) input({type}, true);
      }
      padButtons = Array.from(buttons, button => button.pressed);
      padFrame = requestAnimationFrame(pollPad);
    }
    function startPad() {
      if (!host || padFrame) return;
      const pad = Array.from(navigator.getGamepads?.() ?? []).find(p => p?.mapping === "standard");
      if (!pad) return;
      padButtons = Array.from(pad.buttons, button => button.pressed);
      padFrame = requestAnimationFrame(pollPad);
    }
    listen(window, "gamepadconnected", startPad);
    const observer = new ResizeObserver(() => sync());
    listen(window, "resize", () => sync());

    function unmount() {
      if (!host) return;
      ++mountEpoch;
      if (frame?.focus && (pending || surface.contains(document.activeElement))) returnFocusId = frame.focus;
      if (pointer !== null) {
        releasePointer();
        try { core.event({type: "pointer_cancel"}); } catch { /* The surface may have failed. */ }
      }
      observer.disconnect();
      cancelAnimationFrame(padFrame);
      padFrame = 0; padButtons = [];
      surface.remove();
      navigationFocus.length = 0;
      host.style.removeProperty("--portable-ui-anchor-top");
      if (activeHost === inspection) activeHost = null;
      host = null; view = null; env = null; lastSnapshot = null; suspended = false; restoreId = null;
      surface.inert = failed;
    }
    return {
      get mounted() { return Boolean(host); },
      get healthy() { return Boolean(host && lastSnapshot !== null && frame?.active && !failed && !disposed); },
      refresh() { sync(); },
      activateId(id) {
        const binding = commands.get(id);
        if (!binding?.enabled || !host || pending || suspended || failed) return false;
        input({type: "activate", id});
        return true;
      },
      activateCommand(kind, action) {
        const binding = [...commands.values()].find(item => item.enabled &&
          item.command?.kind === kind && item.command?.action === action);
        if (!binding || !host || pending || suspended || failed) return false;
        input({type: "activate", id: binding.id});
        return true;
      },
      mount(nextHost, nextView) {
        if (disposed) throw Error("Portable UI is closed");
        if (failed) throw failure;
        if (host !== nextHost) {
          unmount();
          host = nextHost;
          host.append(surface);
          observer.observe(host);
          // Ignore buttons already held when the surface is attached.
          startPad();
        }
        view = nextView;
        activeHost = inspection;
        sync();
        restoreSurfaceFocus();
        if (failed) throw failure;
      },
      suspend(value) {
        if (!host || suspended === value) return;
        if (value) cancelHeldPointer();
        suspended = value;
        if (value) {
          restoreId = frame?.focus;
          const anchor = frame?.nodes.find(node => node.id === restoreId);
          if (anchor) host.style.setProperty("--portable-ui-anchor-top", `${anchor.rect[1]}px`);
          surface.inert = true;
        } else {
          host.style.removeProperty("--portable-ui-anchor-top");
          surface.inert = failed;
          sync(true);
          if (restoreId) input({type: "focus", id: restoreId}, true);
          restoreId = null;
        }
      },
      unmount,
      dispose() {
        if (disposed) return;
        unmount();
        disposed = true;
        listeners.abort();
        subscribers.clear();
        palette.dispose();
        core.dispose();
      },
    };
  } catch (error) {
    palette.dispose();
    core.dispose();
    throw error;
  }
}
