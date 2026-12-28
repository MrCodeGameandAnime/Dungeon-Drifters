import {catalog} from "./catalog.mjs";

export const size = [1920, 1080];

// Match dd_scene_viewport: crop at most five percent per side before adding bleed.
export function sceneViewport(width, height) {
  if (!Number.isFinite(width) || !Number.isFinite(height) || width <= 0 || height <= 0) return null;
  const scale = Math.min(width / (size[0] * .9), height / size[1]);
  const w = size[0] * scale, h = size[1] * scale;
  return {left: (width - w) / 2, top: (height - h) / 2, width: w, height: h, scale};
}

export function sceneBleed(view) {
  return view ? Math.max(0, view.left / view.scale) : 0;
}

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

export function woodlandExploration(view) {
  const {route_id, route_node_id, lead_drifter_id} = view;

  if (route_id !== "surface" ||
      !Object.hasOwn(catalog.actors, lead_drifter_id)) return null;

  let sceneId = null;

  if (Object.hasOwn(catalog.battleScenes, route_node_id)) {
    sceneId = catalog.battleScenes[route_node_id];
  } else if (view.screen === "main" || view.screen === "rest") {
    sceneId = routeSceneForLocation(view);
  }

  if (!sceneId) return null;

  const actor = {
    instance_id: "explorer",
    content_id: lead_drifter_id,
    side: "drifter"
  };

  return {
    sceneId,
    actors: actorLayout({combatants: [actor]})
  };
}

export function routeSceneAfter(eligibility, view) {
  if (!sceneAvailable(eligibility)) return null;
  const destination = catalog.afterBattle[eligibility.route_node_id];
  return destination?.screen === view?.screen ? destination.scene : null;
}

export function routeSceneForLocation(view) {
  const {route_id, route_node_id} = view ?? {};
  if (route_id !== "surface" || !Object.hasOwn(catalog.routeLocationScenes, route_node_id)) return null;
  const destination = catalog.routeLocationScenes[route_node_id];
  if (!destination || (destination.screen && destination.screen !== view.screen)) return null;
  return destination.scene;
}

export function actorLayout({combatants}) {
  return Object.keys(anchors).flatMap(side => {
    const members = combatants.filter(actor => actor.side === side);
    const boss = side === "enemy" && combatants.some(actor => actor.content_id === "goblin_lord");
    const slots = boss ? [[1430,820],[1135,878],[1610,716],[1630,900]]
      : (anchors[side][Math.min(3, members.length) - 1] ?? []);
    return members.map((actor, index) => ({...actor, anchor:slots[index]}));
  });
}



// Authored ground-space limits, independent of viewport scale and sprite lift.
function onBattlefield([x,y]) {
  return x >= 160 && x <= size[0]-160 && y >= 600 && y <= 1000;
}

function contains(box, [x,y]) {
  return x>box.left && x<box.right && y>box.top && y<box.bottom;
}

function crossesInterior(a, b, box) {
  let enter = 0;
  let exit = 1;
  for (const [axis,low,high] of [[0,box.left,box.right],[1,box.top,box.bottom]]) {
    const delta = b[axis]-a[axis];
    if (!delta) {
      if (a[axis]<=low || a[axis]>=high) return false;
      continue;
    }
    const first = (low-a[axis])/delta;
    const last = (high-a[axis])/delta;
    enter = Math.max(enter,Math.min(first,last));
    exit = Math.min(exit,Math.max(first,last));
  }
  return exit-enter>1e-9;
}

function canLeave(a, b, box) {
  // Authored idle poses can overlap already. The first segment may escape that space.
  if (contains(box,b)) return false;
  return (a[0]<=box.x && b[0]<=box.left) || (a[0]>=box.x && b[0]>=box.right) ||
    (a[1]<=box.y && b[1]<=box.top) || (a[1]>=box.y && b[1]>=box.bottom);
}

function routeLengths(points) {
  const distances = [0];
  for (let i=1;i<points.length;i++) distances.push(distances[i-1]+distance(points[i-1],points[i]));
  return {points,distances,length:distances.at(-1)};
}

const distance = (a,b) => Math.hypot(b[0]-a[0],b[1]-a[1]);
// Ground half-extents, projected idle height and left/right silhouette extents in 75px bands.
const footprint = actor => catalog.movementFootprints[actor.content_id] ?? [60,30,340];

export function planMeleeRoute(actor, target, actors, reach, strikeHeight = 120) {
  const home = actor.anchor;
  if (!reach) return routeLengths([home]);

  const direction = actor.side==="drifter" ? 1 : -1;
  const [width,depth,height] = footprint(actor);
  const [targetWidth,,targetHeight,targetBands] = footprint(target);
  const minSeparation = width+targetWidth+8;
  const separation = Math.max(minSeparation,reach+targetWidth*.72);
  const bystanders = actors.filter(member=>member.instance_id!==actor.instance_id &&
    member.instance_id!==target.instance_id);
  const silhouettes = bystanders.map(member=>{
    const [x,y] = member.anchor;
    const [otherWidth,,otherHeight] = footprint(member);
    return {x,y,width:otherWidth*1.35,height:otherHeight};
  });
  const boxes = [...bystanders,target].map(member=>{
    const [x,y] = member.anchor;
    const [otherWidth,otherDepth] = footprint(member);
    const w = width+otherWidth+8;
    const h = depth+otherDepth+12;
    return {x,y,left:x-w,right:x+w,top:y-h,bottom:y+h};
  });
  const free = point => onBattlefield(point) && !boxes.some(box=>contains(box,point));
  const visible = (a,b) => boxes.every(box=>!crossesInterior(a,b,box) ||
    (a===home && contains(box,home) && canLeave(a,b,box)));

  function cover([x,y]) {
    let worst = 0;
    const span = width*1.35;
    for (const other of silhouettes) {
      const overlapX = Math.min(x+span,other.x+other.width)-Math.max(x-span,other.x-other.width);
      const overlapY = Math.min(y,other.y)-Math.max(y-height,other.y-other.height);
      if (overlapX<=0 || overlapY<=0) continue;
      const own = y<=other.y;
      const covered = overlapX*overlapY/(own ? 2*span*height : 2*other.width*other.height);
      worst = Math.max(worst,covered*(own ? 1 : .68));
    }
    return worst;
  }

  function travelCost(a,b) {
    const length = distance(a,b);
    // Sample long edges at the same spatial interval as short detours.
    const samples = Math.max(1,Math.ceil(length/72));
    let penalty = 0;
    let peak = 0;
    for (let i=0;i<samples;i++) {
      const part = (i+.5)/samples;
      const overlap = cover([a[0]+(b[0]-a[0])*part,a[1]+(b[1]-a[1])*part]);
      penalty += overlap*overlap;
      peak = Math.max(peak,overlap);
    }
    return length*(1+6*penalty/samples+4*peak*peak);
  }

  const [tx,ty] = target.anchor;
  const contacts = [];
  for (const offset of [0,-32,32,-64,64,-96,96,-128,128]) {
    const strikeHeightAtTarget = strikeHeight-offset;
    if (strikeHeightAtTarget<0 || strikeHeightAtTarget>targetHeight) continue;
    const band = Math.min(4,Math.floor(strikeHeightAtTarget/75));
    const targetEdge = targetBands?.[band]?.[direction===1?0:1] ?? targetWidth;
    const outer = reach+targetEdge+6;
    if (outer<minSeparation) continue;
    for (const gap of new Set([Math.min(separation,outer),(Math.min(separation,outer)+outer)/2,outer])) {
      const point = [tx-direction*gap,ty+offset];
      if (!free(point)) continue;
      const penalty = cover(point);
      contacts.push({point,cost:Math.abs(offset)*1.2+Math.abs(separation-gap)*.45+3000*penalty*penalty});
    }
  }
  if (!contacts.length) return routeLengths([home]);

  // Formation detours use the corners of ground footprints and wider visual clearances.
  const nodes = [home,...boxes.flatMap(({left,right,top,bottom})=>[
    [left,top],[left,bottom],[right,top],[right,bottom],
    [left-42,top-92],[left-42,bottom+92],[right+42,top-92],[right+42,bottom+92],
  ]).filter(free)];
  const cost = nodes.map((_,i)=>i===0?0:Infinity);
  const visited = new Set();
  const previous = [];
  let best = Infinity;
  let destination, parent;
  for (let count=0;count<nodes.length;count++) {
    let current = -1;
    for (const i of nodes.keys()) {
      if (!visited.has(i) && (current===-1 || cost[i]<cost[current])) current = i;
    }
    if (cost[current]>=best) break;
    visited.add(current);
    const point = nodes[current];
    for (const contact of contacts) {
      if (cost[current]+distance(point,contact.point)+contact.cost>=best || !visible(point,contact.point)) continue;
      const score = cost[current]+travelCost(point,contact.point)+contact.cost;
      if (score>=best) continue;
      best = score;
      destination = contact;
      parent = current;
    }
    for (const [i,next] of nodes.entries()) {
      if (visited.has(i) || cost[current]+distance(point,next)>=cost[i] || !visible(point,next)) continue;
      const score = cost[current]+travelCost(point,next);
      if (score>=cost[i]) continue;
      cost[i] = score;
      previous[i] = current;
    }
  }

  if (!destination) return routeLengths([home]);
  const points = [destination.point];
  for (let at=parent;at!==undefined;at=previous[at]) points.push(nodes[at]);
  return routeLengths(points.reverse());
}

export function positionOnRoute(route, progress) {
  const {points,distances,length} = route;
  if (progress<=0 || !length) return points[0];
  if (progress>=1) return points.at(-1);
  const along = progress*length;
  const i = distances.findIndex(distance=>distance>along);
  const fraction = (along-distances[i-1])/(distances[i]-distances[i-1]);
  return points[i-1].map((value,axis)=>value+(points[i][axis]-value)*fraction);
}

export function moveOffers(eligibility, superMode = false) {
  if (superMode && !eligibility.super_activation_offered) return [];
  return eligibility.offers.filter(offer => offer.intent.action === "move" &&
    (offer.resource_type === "super") === superMode);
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
