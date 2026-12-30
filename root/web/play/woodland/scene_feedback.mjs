import {sceneViewport} from "./projection.mjs";

// Compatibility projection for graphical sites built without the opt-in
// portable UI artifact. Its output is checked against dd_ui_feedback.
export function legacyFeedback(event, anchors) {
  const labels = [];
  if (!event || event.accepted === false) return labels;
  const actor = event.actor_instance_id || "", target = event.target_instance_id || actor;
  const add = (id, text, kind, color, centered = false) => {
    let x = 960, y = 320;
    if (!centered) {
      const point = anchors[id];
      if (!Array.isArray(point) || !point.slice(0, 2).every(Number.isFinite) || point.length < 2) return;
      const sideX = point[0] + (point[0] < 960 ? -230 : 230);
      if (sideX < 100 || sideX > 1820) {
        x = Math.max(100, Math.min(1820, point[0]));
        y = Math.max(100, Math.min(740, point[1] - 420));
      } else {
        x = sideX;
        y = Math.max(100, Math.min(740, point[1] - 180));
      }
      for (const prior of labels) if (prior.target_id === id) y = Math.max(65, y - 55);
    }
    labels.push({target_id:id, text, kind, color, x, y, duration_ms:720, rise:48, fade_start:.42});
  };
  const title = value => value.replaceAll("_", " ").replace(/\b[a-z]/g, c => c.toUpperCase());
  if (event.hit === false || event.event_type === "miss") add(target, "MISS", "miss", "#FFFFFF");
  else if (event.damage > 0) {
    const superDamage = event.action_resource_type === "super";
    const mana = event.action_resource_type === "mana";
    add(target, String(event.damage), superDamage ? "super_damage" : mana ? "mana_damage" : "damage",
      superDamage ? "#FFD84D" : mana ? "#69B8FF" : "#FFFFFF");
  }
  if (event.healing > 0) {
    const mana = event.event_type === "mana_restoration";
    add(target, "+" + event.healing + (mana ? " MP" : " HP"), "restoration", mana ? "#69B8FF" : "#A8E49A");
  }
  for (const outcome of event.outcomes ?? []) {
    if (outcome.amount > 0 && ["backlash_damage","burn_tick","poison_tick","frostbite_tick"].includes(outcome.outcome_type))
      add(outcome.target === "actor" ? actor : target, String(outcome.amount), "damage", "#FFFFFF");
  }
  if (!labels.length) for (const status of event.statuses_applied ?? [])
    if (typeof status === "string") add(target, title(status), "status", "#FFE49A");
  if (!labels.length && ["victory","defeat"].includes(event.event_type))
    add("", title(event.event_type), "outcome", "#FFE49A", true);
  if (!labels.length && event.event_type === "defend") add(actor, "Defend", "status", "#FFE49A");
  return labels;
}

export function createSceneFeedback(viewport, actors, project, reducedMotion = () => false) {
  const anchors = Object.fromEntries(actors.map(actor => [actor.instance_id, actor.anchor]));
  const layer = document.createElement("div");
  layer.className = "woodland-scene-feedback";
  layer.setAttribute("aria-hidden", "true");
  viewport.prepend(layer);
  const seen = new Set(), running = new Set();
  const resize = () => {
    const view = sceneViewport(viewport.clientWidth, viewport.clientHeight);
    if (view) layer.style.transform = `translate(${view.left}px,${view.top}px) scale(${view.scale})`;
  };
  const observer = new ResizeObserver(resize);
  observer.observe(viewport);
  resize();
  function clear() {
    for (const animation of running) animation.cancel();
    running.clear();
    layer.replaceChildren();
    seen.clear();
  }
  function show(event) {
    if (!event.event_id || seen.has(event.event_id)) return;
    seen.add(event.event_id);
    for (const label of project(event, anchors)) {
      const node = document.createElement("span");
      node.className = "woodland-float";
      node.dataset.eventId = event.event_id;
      node.dataset.targetId = label.target_id;
      node.dataset.kind = label.kind;
      node.textContent = label.text;
      node.style.left = label.x + "px";
      node.style.top = label.y + "px";
      node.style.color = label.color;
      layer.append(node);
      const rise = reducedMotion() ? 0 : label.rise;
      const animation = node.animate([
        {transform:"translate(-50%, -50%)", opacity:1, offset:0},
        {transform:`translate(-50%, calc(-50% - ${rise * label.fade_start}px))`, opacity:1, offset:label.fade_start},
        {transform:`translate(-50%, calc(-50% - ${rise}px))`, opacity:0, offset:1},
      ], {duration:label.duration_ms, easing:"linear", fill:"forwards"});
      running.add(animation);
      animation.finished.then(() => {running.delete(animation);node.remove();}, () => {});
    }
  }
  return {show, clear, dispose() {clear();observer.disconnect();layer.remove();}};
}
