import {catalog} from "./catalog.mjs";

export const size = [1920, 1080];

const anchors = {
  drifter: [[[530, 829]], [[453, 851], [630, 735]], [[405,885],[590,733],[246,746],[704,869]]],
  enemy: [[[1340, 829]], [[1255, 865], [1530, 748]], [[1215,869],[1410,710],[1715,728],[1580,902]]],
};

export function sceneAvailable(eligibility) {
  const {route_id, route_node_id, encounter_id, combatants} = eligibility ?? {};
  return route_id === "surface" && Object.hasOwn(catalog.encounters, route_node_id) &&
    catalog.encounters[route_node_id] === encounter_id &&
    Array.isArray(combatants) && combatants.length > 0 &&
    combatants.every(actor => Object.hasOwn(catalog.actors, actor.content_id) &&
      Object.hasOwn(anchors, actor.side)) &&
    Object.keys(anchors).every(side => combatants.filter(actor => actor.side === side).length <= 4);
}

// Complete offers do not yet expose a per-move Super channel (#33).
export function supportsSuperOffers(eligibility) {
  return !eligibility.super_activation_offered ||
    eligibility.offers.every(offer => offer.intent.action !== "move" ||
      Object.hasOwn(catalog.actions,offer.move_content_id));
}

export function actorLayout({combatants}) {
  return Object.keys(anchors).flatMap(side => {
    const members = combatants.filter(actor => actor.side === side);
    const slots = anchors[side][Math.min(3, members.length) - 1] ?? [];
    return members.map((actor, index) => ({...actor, anchor:slots[index]}));
  });
}

export function moveOffers(eligibility, superMode = false) {
  if (superMode && !eligibility.super_activation_offered) return [];
  return eligibility.offers.filter(offer => offer.intent.action === "move" &&
    Boolean(catalog.actions[offer.move_content_id]?.super) === superMode);
}

export function targetChoices(offers) {
  const groups = new Map();
  for (const {intent, enabled} of offers) {
    const id = intent.target_instance_id;
    if (id != null) groups.set(id, Boolean(groups.get(id) || enabled));
  }
  return Array.from(groups, ([id, enabled]) => ({id, enabled}));
}

export function orderedBatch(batch, battleId) {
  if (!batch?.batch_id || batch.battle_id !== battleId || !Array.isArray(batch.events)) return [];
  const ordered = [...batch.events].sort((a, b) => a.sequence - b.sequence);
  const valid = ordered.every((event, index) => event.sequence === index + 1 && event.event_id) &&
    new Set(ordered.map(event => event.event_id)).size === ordered.length;
  return valid ? ordered : [];
}

const readable = value => value?.replaceAll("_", " ");
export const labelStatus = readable;

export function resultText(event) {
  const label = event.action_name ?? event.action_key;
  let result;
  if (event.hit === false || event.event_type === "miss") result = "Miss";
  else if (event.damage) result = `${event.damage} damage${event.critical ? " · Critical" : ""}`;
  else if (event.healing) result = `+${event.healing} ${event.event_type === "mana_restoration" ? "MP" : "HP"}`;
  else result = readable(event.event_type);
  return label ? `${label} · ${result}` : result;
}
