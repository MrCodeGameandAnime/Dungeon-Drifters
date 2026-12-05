export const SIZE = [1920, 1080];
const SCALE = .72;
const ENVIRONMENT = "environments/Dungeon Approach/Woodland Road/";
const BRANOC = "sprites/Ser Branoc/base/Ser Branoc ";
const GOBLINOIDS = "sprites/_enemies/goblinoids/";
const asset = (path, cell, pivot, times = [], columns = 1) => ({
  url: new URL("../../../res/" + path + ".png", import.meta.url).href,
  cell, pivot, times, columns,
  duration: times.reduce((total, time) => total + time, 0),
});
const actorIdle = (path, cell, pivot, times) => asset(path, [cell, cell], pivot, times, 3);
const walking = [120, 120, 150, 150, 150, 150, 120, 120];
export const assets = {
  background: asset(ENVIRONMENT + "Background", SIZE, [0, 0]),
  midground: asset(ENVIRONMENT + "Midground", SIZE, [0, 0]),
  ground: asset(ENVIRONMENT + "Combat Ground", SIZE, [0, 0]),
  foreground: asset(ENVIRONMENT + "Foreground", SIZE, [0, 0]),
  leaves: asset("environments/_shared/Animations/Leaves/Falling Leaves", [314, 228], [0, 0], Array(16).fill(400), 4),
  // The Branoc timing notes do not specify pivots. These are source-sampled.
  branoc: actorIdle(BRANOC + "Combat Idle", 512, [256, 474], Array(6).fill(150)),
  approach: asset(BRANOC + "Combat Approach", [672, 576], [336, 505], walking, 4),
  retreat: asset(BRANOC + "Combat Return", [672, 576], [336, 505], walking, 4),
  azhvielle: actorIdle("sprites/Azhvielle/base/Combat Idle", 576, [310, 507], Array(6).fill(200)),
  zhaivra: actorIdle("sprites/Zhaivra Kelyth/base/Combat Idle", 576, [355, 506], [180, 180, 220, 260, 180, 180]),
  joruun: actorIdle("sprites/Joruun Veyr/base/Combat Idle", 576, [318, 505], [120, 130, 155, 110, 155, 130]),
  goblin: actorIdle(GOBLINOIDS + "goblin/base/Combat Idle", 576, [288, 507], [180, 160, 120, 220, 160, 180]),
  warrior: actorIdle(GOBLINOIDS + "goblin warrior/base/Combat Idle", 640, [320, 552], [180, 180, 160, 220, 160, 180]),
  shaman: actorIdle(GOBLINOIDS + "goblin shaman/base/Combat Idle", 640, [320, 552], [220, 200, 180, 300, 180, 220]),
  elite: actorIdle(GOBLINOIDS + "goblin elite/base/Combat Idle", 704, [352, 612], [220, 200, 160, 240, 160, 220]),
  reaping: asset(BRANOC + "Standard Attack", [576, 576], [288, 503], [100, 100, 120, 140, 60, 100, 100, 120], 4),
  brace: asset(BRANOC + "Defend Brace", [576, 576], [288, 503], [100, 120, 380, 150], 2),
  cinder: asset("sprites/Ser Branoc/base/Cinderlung Vesper", [576, 576], [288, 503], [80, 120, 180, 300, 80, 450, 180, 100], 4),
  cinderFx: asset("sprites/Ser Branoc/vfx/Cinderlung Vesper - War Breath", [576, 576], [288, 503], [80, 120, 180, 300, 80, 450, 180, 100], 4),
  gate: asset(BRANOC + "Third Gate Obsequy", [768, 704], [384, 612], [120, 180, 250, 800, 150, 80, 300, 200], 4),
  gateRear: asset("sprites/Ser Branoc/vfx/Ser Branoc Third Gate Obsequy - Rear Gate", [768, 704], [384, 612], [120, 180, 250, 800, 150, 80, 300, 200], 4),
  gateWeapon: asset("sprites/Ser Branoc/vfx/Ser Branoc Third Gate Obsequy - Weapon FX", [768, 704], [384, 612], [120, 180, 250, 800, 150, 80, 300, 200], 4),
  victory: asset(BRANOC + "Victory", [672, 704], [336, 617], [150, 180, 200, 1000, 250, 1], 3),
  goblinDefeat: asset(GOBLINOIDS + "goblin/base/Defeat", [704, 704], [352, 571], [100, 150, 180, 200, 250, 1], 3),
  goblinHit: asset(GOBLINOIDS + "goblin/base/Damage Reaction", [640, 640], [320, 539], [60, 100, 120, 120], 2),
  warriorHit: asset(GOBLINOIDS + "goblin warrior/base/Damage Reaction", [704, 704], [352, 584], [60, 100, 120, 120], 2),
  shamanHit: asset(GOBLINOIDS + "goblin shaman/base/Damage Reaction", [704, 704], [352, 584], [60, 110, 140, 130], 2),
  eliteHit: asset(GOBLINOIDS + "goblin elite/base/Damage Reaction", [768, 768], [384, 644], [60, 100, 120, 140], 2),
};
const identities = {
  branoc: ["Ser Branoc", "Branoc", "drifter", 84],
  azhvielle: ["Azhvielle", "Azhvielle", "drifter", 71],
  zhaivra: ["Zhaivra Kelyth", "Zhaivra", "drifter", 95],
  joruun: ["Joruun Veyr", "Joruun", "drifter", 62],
  goblin: ["Goblin", "Goblin", "enemy"],
  warrior: ["Goblin Warrior", "Warrior", "enemy"],
  shaman: ["Goblin Shaman", "Shaman", "enemy"],
  elite: ["Goblin Elite", "Elite", "enemy"],
};

function actor(key, x, y, instance = key, label) {
  const [name, shortName, faction, hp] = identities[key];
  return { id: instance, key, name, shortName: label ?? shortName, faction, hp, anchor: [x, y] };
}

export const formations = {
  "1v1": [actor("branoc", 530, 829), actor("goblin", 1340, 829)],
  "1v2": [
    actor("branoc", 530, 829), actor("goblin", 1255, 865, "goblin-1", "Goblin I"),
    actor("goblin", 1530, 748, "goblin-2", "Goblin II"),
  ],
  "2v2": [
    actor("branoc", 453, 851), actor("azhvielle", 630, 735),
    actor("goblin", 1270, 850), actor("warrior", 1535, 745),
  ],
  "4v4": [
    actor("zhaivra", 246, 746), actor("azhvielle", 590, 733),
    actor("branoc", 405, 885), actor("joruun", 704, 869),
    actor("shaman", 1410, 710), actor("elite", 1715, 728),
    actor("goblin", 1215, 869), actor("warrior", 1580, 902),
  ],
};
const scenery = ["background", "midground", "ground", "leaves", "foreground"];
export const MOTION_ASSETS = ["approach", "retreat"];
export const MOTION_DURATION = assets.approach.duration + assets.retreat.duration;

export function dependencies(formation) {
  return new Set([...scenery, ...formations[formation].map(member => member.key)]);
}

function frameAt(sheet, time) {
  if (!sheet.times.length) return 0;
  let remaining = time % sheet.duration;
  for (const [index, duration] of sheet.times.entries()) {
    if (remaining < duration) return index;
    remaining -= duration;
  }
  return 0;
}

function picture(id, key, anchor, time = 0, scale = 1, opacity = 1) {
  const sheet = assets[key];
  const [width, height] = sheet.cell;
  const frame = frameAt(sheet, time);
  return {
    id, key, url: sheet.url, scale, width, height, opacity,
    x: anchor[0] - sheet.pivot[0] * scale, y: anchor[1] - sheet.pivot[1] * scale,
    sx: frame % sheet.columns * width, sy: Math.floor(frame / sheet.columns) * height,
  };
}

function interpolate(points, time) {
  for (let index = 1; index < points.length; index++) {
    const [end, dx, dy] = points[index];
    if (time > end) continue;
    const [start, fromX, fromY] = points[index - 1];
    const fraction = (time - start) / (end - start);
    return [fromX + fraction * (dx - fromX), fromY + fraction * (dy - fromY)];
  }
  return points.at(-1).slice(1);
}

// The translation is a mock composition probe. The source sheets remain in-place.
const outbound = [[0, 0, 0], [240, 0, 0], [405, 155, -95], [725, 255, -174], [840, 485, -100], [1080, 485, -100]];
const inbound = [[0, 485, -100], [240, 485, -100], [840, 0, 0], [1080, 0, 0]];
function pose(member, ambient, motion) {
  const {id, key, anchor} = member;
  if (id !== "branoc" || motion === null) {
    return {...member, picture: picture(id, key, anchor, ambient, SCALE)};
  }
  const returning = motion >= assets.approach.duration;
  const elapsed = returning ? motion - assets.approach.duration : motion;
  const [dx, dy] = interpolate(returning ? inbound : outbound, elapsed);
  const shifted = [anchor[0] + dx, anchor[1] + dy];
  return {...member, anchor: shifted, picture: picture(id, returning ? "retreat" : "approach", shifted, elapsed, SCALE)};
}

export function describeScene(formation, ambient, motion, playback, actorTime = ambient) {
  const actors = formations[formation].map(member => {
    const visual = playback?.poses.get(member.id);
    if (!visual) return pose(member, actorTime, motion);
    const anchor = visual.anchor ?? member.anchor;
    return {...member, anchor, picture: picture(member.id, visual.clip, anchor, visual.time, SCALE)};
  });
  // Nearest ground contact paints last. Stable sort preserves authored slot order on a tie.
  const depth = [...actors].sort((left, right) => left.anchor[1] - right.anchor[1]);
  const pictures = [
    picture("background", "background", [0, 0]),
    picture("midground", "midground", [0, 0]),
    picture("ground", "ground", [0, 0]),
    picture("leaves", "leaves", [330, 350], ambient, 1, .82),
    ...depth.flatMap(member => {
      const layers = playback?.effects.get(member.id) ?? [];
      const effect = layer => picture(layer.clip, layer.clip, member.anchor, layer.time, SCALE);
      return [...layers.filter(layer => layer.behind).map(effect), member.picture,
        ...layers.filter(layer => !layer.behind).map(effect)];
    }),
    picture("foreground", "foreground", [0, 0]),
  ];
  return {actors, pictures};
}

