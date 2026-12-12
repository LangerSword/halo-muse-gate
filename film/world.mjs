// Deterministic Three.js world for the "42 doors" film (lane A).
//
// buildWorld(THREE, spec) -> {scene, camera, update(frame), doors, ...}
//
// Everything is a function of the frame number: update(frame) recomputes every
// transform, colour and light intensity from `frame` alone (no clock, no rAF,
// no accumulated state), so a renderer can seek to any frame, in any order,
// and get exactly the same picture. There is no rendering here and the camera
// is never moved by update() — camera choreography belongs to lane B.
//
// spec (all optional):
//   openSchedule  frame number at which each door starts to open, per door
//                 index (array of 42, a function (i) => frame, or indexable
//                 object). null/undefined/Infinity entries never open.
//                 Default: door i starts at 570 + i*10 (one by one from ~19s
//                 at 30fps), each taking openDuration frames to swing open.
//   openDuration  frames for one door to go from shut (0) to open (1). 18.
//   doorCount     42.  doorSpacing 2.0.  firstDoorZ -5.
//   doorW/doorH   frame opening size: 1.6 x 2.8.
//   fps           30 (used only to place the default schedule / orb keys when
//                 a caller supplies timing in seconds via openStart).
//   openStart     seconds at which door 0 opens under the default schedule.
//   fogColor/fogDensity, bg, palette, fov, aspect, cameraPos, cameraLookAt.
//   orbColor, orbStartZ etc. are not needed: the orb path below is fixed to
//                 the beat sheet and is a pure function of frame.

const DOOR_COUNT = 42;
const DEFAULT_PALETTE = ['#46D39A', '#FF7A45', '#6D8CFF'];
const INK = '#0B0B0C';
const FOG = '#101318';
const ACCENT = '#FF7A45';
const PAPER = '#F4F2ED';
const ERROR = '#F0648C';

function clamp01(v) {
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

function smoothstep(v) {
  const t = clamp01(v);
  return t * t * (3 - 2 * t);
}

function hexRgb(hex) {
  const n = parseInt(String(hex).slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

// Radial-gradient texture. In a browser this is drawn on a detached canvas
// (never attached to the page); where no document exists (e.g. a node check)
// the same gradient is produced as a DataTexture, so the module still runs.
function radialGradientTexture(THREE, size, inner, innerStop, outer) {
  const doc = globalThis.document;
  if (doc && typeof doc.createElement === 'function' && THREE.CanvasTexture) {
    const canvas = doc.createElement('canvas');
    canvas.width = size;
    canvas.height = size;
    const ctx = canvas.getContext('2d');
    if (ctx) {
      const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
      g.addColorStop(0, inner);
      g.addColorStop(Math.max(0, Math.min(1, innerStop)), inner);
      g.addColorStop(1, outer);
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, size, size);
      return new THREE.CanvasTexture(canvas);
    }
  }
  const data = new Uint8Array(size * size * 4);
  const [ir, ig, ib] = hexRgb(inner.startsWith('#') ? inner : '#FF7A45');
  const [or, og, ob] = hexRgb(outer.startsWith('#') ? outer : '#0B0B0C');
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const dx = (x + 0.5) / size - 0.5;
      const dy = (y + 0.5) / size - 0.5;
      const r = Math.min(1, Math.sqrt(dx * dx + dy * dy) * 2);
      const t = smoothstep((r - innerStop) / Math.max(1e-6, 1 - innerStop));
      const o = (y * size + x) * 4;
      data[o] = Math.round(ir + (or - ir) * t);
      data[o + 1] = Math.round(ig + (og - ig) * t);
      data[o + 2] = Math.round(ib + (ob - ib) * t);
      data[o + 3] = 255;
    }
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.needsUpdate = true;
  return tex;
}

function scheduleFor(spec, i, fallbackStart, fallbackStep) {
  const s = spec.openSchedule;
  let v;
  if (typeof s === 'function') v = s(i);
  else if (s && typeof s === 'object') v = s[i];
  if (typeof v === 'number' && Number.isFinite(v)) return v;
  if (v === null || v === Infinity || v === -Infinity) return Infinity;
  // Absent entry (no schedule, or a short one): synthesize one by one from
  // ~19s. With a schedule present a missing entry also lands here, which
  // keeps a partial schedule usable instead of leaving doors shut forever.
  const hasScheduleEntry = s !== undefined && s !== null &&
    (Array.isArray(s) || typeof s === 'object' || typeof s === 'function');
  if (hasScheduleEntry && v === undefined && Array.isArray(s)) {
    return fallbackStart + i * fallbackStep;
  }
  return fallbackStart + i * fallbackStep;
}

// Orb flight keyframes, fixed to the beat sheet: [frameAt30fps, z, brightness].
// 0-3s drift in the middle distance, 3-6s reach door 0 and stall/dim, 6-9s
// dark pause, 9-12s restart, then a slow read, then the 19s+ time-lapse run.
const ORB_KEYS = [
  [0, -3.5, 0.55],
  [90, -4.6, 1.0],
  [180, -4.92, 0.22],
  [270, -4.92, 0.3],
  [360, -8.0, 1.0],
  [450, -10.2, 0.85],
  [570, -12.8, 1.15],
  [690, -30.0, 1.4],
  [810, -58.0, 1.6],
  [950, -82.0, 1.3],
  [1350, -84.0, 0.9],
];

function orbAt(frame) {
  if (frame <= ORB_KEYS[0][0]) return {z: ORB_KEYS[0][1], brightness: ORB_KEYS[0][2]};
  for (let k = 1; k < ORB_KEYS.length; k++) {
    const [f1, z1, b1] = ORB_KEYS[k];
    if (frame <= f1) {
      const [f0, z0, b0] = ORB_KEYS[k - 1];
      const t = smoothstep((frame - f0) / Math.max(1, f1 - f0));
      return {z: z0 + (z1 - z0) * t, brightness: b0 + (b1 - b0) * t};
    }
  }
  const last = ORB_KEYS[ORB_KEYS.length - 1];
  return {z: last[1], brightness: last[2]};
}

export function buildWorld(THREE, spec = {}) {
  const fps = Number.isFinite(spec.fps) && spec.fps > 0 ? spec.fps : 30;
  const doorCount = spec.doorCount || DOOR_COUNT;
  const spacing = spec.doorSpacing || 2.0;
  const firstDoorZ = spec.firstDoorZ !== undefined ? spec.firstDoorZ : -5;
  const doorW = spec.doorW || 1.6;
  const doorH = spec.doorH || 2.8;
  const bar = spec.doorBar || 0.09;
  const openDuration = spec.openDurationFrames || spec.openDuration || 18;
  const paletteHex = Array.isArray(spec.palette) && spec.palette.length
    ? spec.palette : (Array.isArray(spec.colors) && spec.colors.length ? spec.colors : DEFAULT_PALETTE);
  const fallbackStart = spec.openStart !== undefined
    ? Math.round(spec.openStart * fps) : Math.round(19 * fps);
  const fallbackStep = spec.openStep !== undefined
    ? Math.round(spec.openStep * fps) : 10;

  const schedule = [];
  for (let i = 0; i < doorCount; i++) {
    schedule.push(scheduleFor(spec, i, fallbackStart, fallbackStep));
  }

  const doorZ = i => firstDoorZ - i * spacing;
  const doorCenterY = doorH / 2;
  const corridorEndZ = doorZ(doorCount - 1);

  // --- scene, fog, camera (posed once; lane B owns it afterwards) ---
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(spec.bg || INK);
  scene.fog = new THREE.FogExp2(
    new THREE.Color(spec.fogColor || FOG).getHex(),
    spec.fogDensity !== undefined ? spec.fogDensity : 0.026);

  const camera = new THREE.PerspectiveCamera(
    spec.fov || 55, spec.aspect || 1920 / 1080, 0.1, 400);
  const cp = spec.cameraPos || [0, 1.6, 7.5];
  camera.position.set(cp[0], cp[1], cp[2]);
  const look = spec.cameraLookAt || [0, 1.35, -12];
  camera.lookAt(look[0], look[1], look[2]);

  scene.add(new THREE.AmbientLight(0x8a97ad, 0.25));

  // --- floor: radial-gradient pools repeating down the corridor ---
  const floorTex = radialGradientTexture(THREE, 256, '#39404d', 0.08, '#0e1013');
  floorTex.wrapS = THREE.RepeatWrapping;
  floorTex.wrapT = THREE.RepeatWrapping;
  floorTex.repeat.set(3, 40);
  const floorLen = Math.abs(corridorEndZ) + 24;
  const floor = new THREE.Mesh(
    new THREE.PlaneGeometry(16, floorLen),
    new THREE.MeshStandardMaterial({map: floorTex, roughness: 1, metalness: 0}));
  floor.rotation.x = -Math.PI / 2;
  floor.position.set(0, 0, corridorEndZ / 2 + 4);
  scene.add(floor);

  // Low guide rails so the fog has something to recede against.
  const railGeo = new THREE.BoxGeometry(0.08, 0.05, floorLen);
  const railMat = new THREE.MeshBasicMaterial({color: 0x272e3a});
  for (const sx of [-1, 1]) {
    const rail = new THREE.Mesh(railGeo, railMat);
    rail.position.set(sx * (doorW / 2 + 0.35), 0.025, corridorEndZ / 2 + 4);
    scene.add(rail);
  }

  // --- door frames: one InstancedMesh of thin bars (4 per door) ---
  const dummy = new THREE.Object3D();
  const frameGeo = new THREE.BoxGeometry(1, 1, 1);
  const frames = new THREE.InstancedMesh(
    frameGeo, new THREE.MeshBasicMaterial({color: 0xffffff}), doorCount * 4);
  frames.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  const barDepth = 0.14;
  for (let i = 0; i < doorCount; i++) {
    const z = doorZ(i);
    const bars = [
      // left, right (vertical), top, bottom (horizontal)
      {x: -doorW / 2 - bar / 2, y: doorCenterY, sx: bar, sy: doorH + bar},
      {x: doorW / 2 + bar / 2, y: doorCenterY, sx: bar, sy: doorH + bar},
      {x: 0, y: doorH + bar / 2, sx: doorW + 2 * bar, sy: bar},
      {x: 0, y: bar / 2, sx: doorW + 2 * bar, sy: bar},
    ];
    bars.forEach((b, j) => {
      dummy.position.set(b.x, b.y, z);
      dummy.rotation.set(0, 0, 0);
      dummy.scale.set(b.sx, b.sy, barDepth);
      dummy.updateMatrix();
      frames.setMatrixAt(i * 4 + j, dummy.matrix);
    });
  }
  frames.instanceMatrix.needsUpdate = true;
  scene.add(frames);

  // --- door panes: hinged emissive planes + additive glow backdrops ---
  const paneW = doorW;
  const paneH = doorH;
  const paneGeo = new THREE.PlaneGeometry(paneW, paneH);
  paneGeo.translate(paneW / 2, 0, 0); // hinge on the left edge
  const panes = new THREE.InstancedMesh(
    paneGeo,
    new THREE.MeshBasicMaterial({color: 0xffffff, transparent: true, opacity: 0.96, side: THREE.DoubleSide}),
    doorCount);
  panes.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  scene.add(panes);

  const glowGeo = new THREE.PlaneGeometry(doorW + 0.9, doorH + 0.9);
  const glows = new THREE.InstancedMesh(
    glowGeo,
    new THREE.MeshBasicMaterial({
      color: 0xffffff, transparent: true, opacity: 0.55,
      blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
    }),
    doorCount);
  glows.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  scene.add(glows);
  for (let i = 0; i < doorCount; i++) {
    dummy.position.set(0, doorCenterY, doorZ(i) - 0.45);
    dummy.rotation.set(0, 0, 0);
    dummy.scale.set(1, 1, 1);
    dummy.updateMatrix();
    glows.setMatrixAt(i, dummy.matrix);
  }
  glows.instanceMatrix.needsUpdate = true;

  // --- volumetric light shafts: one cone per 7 doors ---
  const shaftDoors = [];
  for (let i = 0; i < doorCount; i += 7) shaftDoors.push(i);
  const shaftGeo = new THREE.CylinderGeometry(0.1, 1.05, 3.8, 20, 1, true);
  const shafts = shaftDoors.map(i => {
    const mat = new THREE.MeshBasicMaterial({
      color: new THREE.Color(spec.shaftColor || PAPER),
      transparent: true, opacity: 0.04,
      blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
    });
    const cone = new THREE.Mesh(shaftGeo, mat);
    cone.position.set(0.35, doorCenterY + 1.5, doorZ(i) - 0.2);
    cone.rotation.z = 0.16;
    cone.rotation.x = 0.06;
    scene.add(cone);
    return cone;
  });

  // --- the orb: emissive core, soft halo, and its point light ---
  const orbColor = new THREE.Color(spec.orbColor || ACCENT);
  const orb = new THREE.Group();
  const orbCore = new THREE.Mesh(
    new THREE.SphereGeometry(0.16, 28, 18),
    new THREE.MeshBasicMaterial({color: orbColor.clone()}));
  orb.add(orbCore);
  const haloTex = radialGradientTexture(THREE, 128, '#FF7A45', 0.02, '#000000');
  const halo = new THREE.Sprite(new THREE.SpriteMaterial({
    map: haloTex, transparent: true, opacity: 0.7,
    blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  halo.scale.set(1.15, 1.15, 1);
  orb.add(halo);
  scene.add(orb);

  const orbLight = new THREE.PointLight(orbColor.getHex(), 1.1, 20, 1.6);
  scene.add(orbLight);

  // Live per-door state, mutated by update() and returned for inspection.
  const doors = schedule.map((start, i) => ({
    index: i,
    open: 0,
    openState: 0,
    startFrame: start,
    z: doorZ(i),
    color: paletteHex[i % paletteHex.length],
  }));
  const doorBaseColors = doors.map(d => new THREE.Color(d.color));
  const dimFrame = new THREE.Color(0x39404c);
  const litFrame = new THREE.Color(0xb9c2d0);
  const refused = new THREE.Color(ERROR);
  const tmpColor = new THREE.Color();

  function openAmount(frame, i) {
    if (!Number.isFinite(schedule[i])) return 0;
    return smoothstep((frame - schedule[i]) / Math.max(1, openDuration));
  }

  // Pure function of frame: calling update(f) twice, or seeking backwards,
  // always reproduces exactly the state for f. Returns the door states.
  function update(rawFrame) {
    const frame = Number.isFinite(rawFrame) ? Math.max(0, rawFrame) : 0;
    const opens = new Array(doorCount);

    for (let i = 0; i < doorCount; i++) {
      const open = openAmount(frame, i);
      opens[i] = open;
      doors[i].open = open;
      doors[i].openState = open;

      const base = doorBaseColors[i];
      // Refusal flicker in the run-up to opening (the orb reads the error,
      // then the door opens): red pulses before the scheduled start.
      const start = schedule[i];
      const refusing = Number.isFinite(start) && frame >= start - 36 && frame < start;
      const flicker = refusing ? (0.5 + 0.5 * Math.sin(frame * 0.85)) : 0;

      // Pane: hinged swing + colour from near-black (shut) to lit (open).
      dummy.position.set(-paneW / 2, doorCenterY, doorZ(i));
      dummy.rotation.set(0, open * 1.9, 0);
      dummy.scale.set(1, 1, 1);
      dummy.updateMatrix();
      panes.setMatrixAt(i, dummy.matrix);
      tmpColor.copy(refusing ? refused : base);
      if (refusing) tmpColor.lerp(base, flicker * 0.35);
      const paneLevel = refusing ? 0.35 + 0.65 * flicker : 0.07 + 1.15 * open;
      panes.setColorAt(i, tmpColor.clone().multiplyScalar(paneLevel));

      // Glow backdrop behind the opening, and the frame bars themselves.
      const glowLevel = open * (0.85 + 0.1 * Math.sin(frame * 0.11 + i));
      glows.setColorAt(i, base.clone().multiplyScalar(Math.max(0, glowLevel)));
      tmpColor.copy(dimFrame).lerp(litFrame, open);
      if (refusing) tmpColor.lerp(refused, 0.35 + 0.4 * flicker);
      for (let j = 0; j < 4; j++) frames.setColorAt(i * 4 + j, tmpColor);
    }
    panes.instanceMatrix.needsUpdate = true;
    if (panes.instanceColor) panes.instanceColor.needsUpdate = true;
    glows.instanceMatrix.needsUpdate = true;
    if (glows.instanceColor) glows.instanceColor.needsUpdate = true;
    frames.instanceMatrix.needsUpdate = true;
    if (frames.instanceColor) frames.instanceColor.needsUpdate = true;

    // Shafts brighten with the doors around them.
    shafts.forEach((cone, k) => {
      const i = shaftDoors[k];
      let sum = 0;
      let n = 0;
      for (let d = Math.max(0, i - 3); d <= Math.min(doorCount - 1, i + 3); d++) {
        sum += opens[d];
        n++;
      }
      const near = n ? sum / n : 0;
      cone.material.opacity = 0.032 + 0.055 * near +
        0.008 * Math.sin(frame * 0.05 + k * 1.7);
    });

    // Orb, halo and light: all derived from the same keyframed path.
    const o = orbAt(frame);
    const weaveX = 0.16 * Math.sin(frame * 0.03);
    const bobY = doorCenterY + 0.07 * Math.sin(frame * 0.045);
    orb.position.set(weaveX, bobY, o.z);
    orbCore.scale.setScalar(1 + 0.08 * Math.sin(frame * 0.21));
    orbCore.material.color.copy(orbColor).multiplyScalar(0.35 + 0.85 * o.brightness);
    const haloScale = 0.75 + 0.55 * o.brightness;
    halo.scale.set(haloScale, haloScale, 1);
    halo.material.opacity = Math.min(0.9, 0.18 + 0.5 * o.brightness);
    orbLight.position.set(weaveX, bobY, o.z);
    orbLight.intensity = 0.25 + 1.5 * o.brightness;

    return {
      frame,
      doors,
      openStates: opens,
      orb: {
        position: {x: weaveX, y: bobY, z: o.z},
        brightness: o.brightness,
      },
    };
  }

  update(0);

  return {
    scene,
    camera,
    update,
    doors,
    openSchedule: schedule.slice(),
    orb,
    orbCore,
    orbLight,
    shafts,
    frames,
    panes,
    glows,
    floor,
  };
}

export default buildWorld;
