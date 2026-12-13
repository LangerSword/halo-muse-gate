// DOM type overlay for the "42 doors" film (SCRIPT.md, lane C).
//
// overlayFor(beatId) -> array of node specs in exactly the vocabulary that
// film/gen_scale.py emits and film/render.mjs consumes:
//
//   text: {id, k:'text', x, y, w, h, text, size, color, on, font, weight,
//          lh, align, ls, zi, init}
//   box:  {id, k:'box', x, y, w, h, fill, r, stroke, zi, init, bleed}
//
// Beat map (film/choreo.mjs BEATS):
//   1-2, 4-8  are 3D beats: one short caption, lower left, over the corridor.
//   3         paper: the giant 0.
//   9         3D pullback: the giant 32/42 and the McNemar line over the wall.
//   10        paper: the QuixBugs 10/28 grid and its caption.
//   11-12     paper: the honest card, first line then "reported, not hidden".
//   13        ink: the wordmark and the repo URL.
//
// Every text node carries `on` (the colour actually behind it) so the
// contrast audit in render.mjs can grade it. Every box and string is inside
// 1920x1080. Every node starts from a declared init: text rises in from
// {opacity: 0, y: 14}, structure is simply present at {opacity: 1}. Nothing
// is left hidden without an init the renderer's fade-in can reveal.

const INK = '#0B0B0C';
const FOG = '#101318';
const PAPER = '#F4F2ED';
const PLATE = '#FFFFFF';
const ACCENT = '#FF7A45';
const SUCCESS = '#46D39A';
const ERROR = '#F0648C';
const GREEN = '#2E8B57';
const RULE = '#D8D6D1';
const MUTED_LIGHT = '#8A93A1'; // muted text on ink / fog
const MUTED_INK = '#59636E'; // muted text on paper / plate

// The renderer gives every overlay node a short fade-in; a rising text node
// only has to declare where it starts.
const RISE = Object.freeze({opacity: 0, y: 14});
const SOLID = Object.freeze({opacity: 1});

function T(id, text, x, y, w, size, color, on, opts = {}) {
  const node = {
    id,
    k: 'text',
    x,
    y,
    w,
    h: opts.h !== undefined ? opts.h : Math.ceil(size * 1.5),
    text,
    size,
    color,
    on,
    font: opts.font || 'sans',
    weight: opts.weight !== undefined ? opts.weight : 400,
    lh: opts.lh !== undefined ? opts.lh : Math.ceil(size * 1.4),
    align: opts.align || 'left',
    ls: opts.ls !== undefined ? opts.ls : 0,
    zi: opts.zi !== undefined ? opts.zi : 0,
    init: {...(opts.init || RISE)},
  };
  if (opts.style) node.style = opts.style;
  return node;
}

function B(id, x, y, w, h, fill, opts = {}) {
  const node = {
    id,
    k: 'box',
    x,
    y,
    w,
    h,
    fill,
    r: opts.r !== undefined ? opts.r : 0,
    zi: opts.zi !== undefined ? opts.zi : 0,
    init: {...(opts.init || SOLID)},
  };
  if (opts.stroke) node.stroke = opts.stroke;
  if (opts.style) node.style = opts.style;
  if (opts.bleed !== false) node.bleed = true;
  return node;
}

// Full-bleed paper / ink grounds. The ground is opaque from frame zero; it is
// scene furniture, not a reveal.
function ground(id, fill) {
  return B(id, 0, 0, 1920, 1080, fill, {init: SOLID, bleed: true});
}

// One caption for a 3D beat, sitting in the lower-left safe area.
function caption(id, text, opts = {}) {
  const size = opts.size || 44;
  return T(id, text, 96, opts.y !== undefined ? opts.y : 912, opts.w || 1400, size,
    opts.color || PAPER, FOG, {
      font: opts.font || 'sans',
      weight: opts.weight !== undefined ? opts.weight : 600,
      ls: opts.ls !== undefined ? opts.ls : 0.01,
      h: Math.ceil(size * 1.7),
      lh: Math.ceil(size * 1.5),
    });
}

const OVERLAYS = {
  // 1: 0-3s, drifting down the unlit corridor.
  1: () => [caption('b01_cap', '42 episodes', {font: 'mono', size: 38, w: 640, ls: 0.14})],

  // 2: 3-6s, the orb stops at the first door.
  2: () => [caption('b02_cap', 'it stopped at the first one', {w: 1100})],

  // 3: 6-9s, hard flash to paper: the giant 0.
  3: () => [
    ground('b03_bg', PAPER),
    T('b03_kick', 'held-out episodes', 96, 120, 760, 26, MUTED_INK, PAPER,
      {font: 'mono', ls: 0.16, h: 44, lh: 36}),
    T('b03_zero', '0', 96, 210, 1000, 560, INK, PAPER,
      {weight: 700, h: 700, lh: 560, ls: -0.05}),
    T('b03_word', 'recovered', 500, 676, 820, 104, INK, PAPER,
      {weight: 500, h: 150, lh: 132, ls: -0.02}),
    T('b03_sub', 'the base model stopped at the first door', 96, 944, 1400, 30,
      MUTED_INK, PAPER, {font: 'mono', ls: 0.02, h: 48, lh: 42}),
  ],

  // 4: 9-12s, restart, the orb moves again.
  4: () => [caption('b04_cap', 'so I taught it to read the error', {w: 1240})],

  // 5: 12-15s, a door refuses.
  5: () => [caption('b05_cap', 'refused',
    {font: 'mono', size: 54, w: 500, color: ERROR, weight: 600, ls: 0.18, y: 890})],

  // 6: 15-19s, read it, patch it, the door opens.
  6: () => [caption('b06_cap', 'read it, changed it, retried', {w: 1120})],

  // 7: 19-23s, the opening wave.
  7: () => [caption('b07_cap', 'one by one', {size: 54, w: 620, y: 900})],

  // 8: 23-27s, the corridor fills with light.
  8: () => [caption('b08_cap', '32 of 42',
    {font: 'mono', size: 66, w: 660, color: SUCCESS, weight: 700, ls: 0.02, y: 880})],

  // 9: 27-31s, the pullback; the wall resolves into 32/42.
  9: () => [
    T('b09_kick', 'held-out episodes', 96, 110, 760, 26, MUTED_LIGHT, FOG,
      {font: 'mono', ls: 0.16, h: 44, lh: 36}),
    T('b09_num', '32/42', 96, 190, 1500, 400, SUCCESS, FOG,
      {weight: 700, h: 520, lh: 470, ls: -0.04}),
    B('b09_rule', 96, 752, 180, 6, ACCENT, {init: SOLID}),
    T('b09_p', 'McNemar p < 0.001', 100, 784, 1000, 48, PAPER, FOG,
      {font: 'mono', ls: 0.02, h: 76, lh: 68}),
    T('b09_sub', 'doors lit, against 0 for the base model', 100, 884, 1300, 28,
      MUTED_LIGHT, FOG, {font: 'mono', ls: 0.01, h: 44, lh: 38}),
  ],

  // 10: 31-35s, the external grid: 28 squares, 10 turn green.
  10: () => {
    const nodes = [
      ground('b10_bg', PAPER),
      T('b10_kick', 'QuixBugs, an external benchmark', 96, 120, 1140, 26,
        MUTED_INK, PAPER, {font: 'mono', ls: 0.14, h: 44, lh: 36}),
    ];
    for (let i = 0; i < 28; i++) {
      nodes.push(B(`b10_q${i}`, 96 + (i % 14) * 122, 290 + Math.floor(i / 14) * 122,
        96, 96, i < 10 ? GREEN : '#EDEAE3', {r: 10, stroke: RULE, init: RISE}));
    }
    nodes.push(
      T('b10_num', '10 / 28', 96, 596, 920, 132, INK, PAPER,
        {weight: 700, h: 184, lh: 166, ls: -0.02}),
      T('b10_sub', 'on programs I did not write', 96, 812, 1140, 40, INK, PAPER,
        {h: 64, lh: 56, ls: 0.01}),
    );
    return nodes;
  },

  // 11: 35-38s, the honest card, first line.
  11: () => [
    ground('b11_bg', PAPER),
    B('b11_card', 360, 340, 1200, 380, PLATE, {r: 18, stroke: RULE, init: SOLID}),
    T('b11_kick', 'the honest part', 380, 405, 1160, 30, MUTED_INK, PLATE,
      {font: 'mono', ls: 0.12, h: 46, lh: 40, align: 'center'}),
    T('b11_line', 'on a real repo: a wash (0/2 vs 0/2)', 380, 465, 1160, 48, INK,
      PLATE, {weight: 600, h: 74, lh: 64, align: 'center'}),
    T('b11_sub', 'two attempts, zero passes, either way', 380, 575, 1160, 30,
      MUTED_INK, PLATE, {font: 'mono', h: 46, lh: 40, align: 'center'}),
  ],

  // 12: 38-41s, the card continues: reported, not hidden.
  12: () => [
    ground('b12_bg', PAPER),
    B('b12_card', 360, 340, 1200, 380, PLATE, {r: 18, stroke: RULE, init: SOLID}),
    T('b12_prev', 'on a real repo: a wash (0/2 vs 0/2)', 380, 400, 1160, 30,
      MUTED_INK, PLATE, {font: 'mono', h: 48, lh: 40, align: 'center'}),
    T('b12_line', 'reported, not hidden', 380, 452, 1160, 76, INK, PLATE,
      {weight: 700, h: 118, lh: 104, ls: -0.02, align: 'center'}),
    T('b12_sub', 'the result stands either way', 380, 580, 1160, 30, MUTED_INK,
      PLATE, {font: 'mono', h: 46, lh: 40, align: 'center'}),
  ],

  // 13: 41-45s, ink: the wordmark and the repo.
  13: () => [
    ground('b13_bg', INK),
    B('b13_rule', 840, 300, 240, 6, ACCENT, {init: SOLID}),
    T('b13_word', 'halo-muse-gate', 96, 400, 1728, 132, PAPER, INK,
      {weight: 700, align: 'center', h: 200, lh: 176, ls: -0.03}),
    T('b13_url', 'github.com/LangerSword/halo-muse-gate', 96, 660, 1728, 32,
      MUTED_LIGHT, INK, {font: 'mono', align: 'center', ls: 0.01, h: 52, lh: 44}),
    T('b13_tag', '42 doors, 32 open', 96, 790, 1728, 28, MUTED_LIGHT, INK,
      {font: 'mono', align: 'center', ls: 0.16, h: 44, lh: 38}),
  ],
};

// Beats whose overlay is the whole frame rather than a caption over 3D.
export const FULL_BEATS = Object.freeze([3, 9, 10, 11, 12, 13]);

function normaliseId(beatId) {
  if (beatId && typeof beatId === 'object') beatId = beatId.id;
  if (typeof beatId === 'string') {
    const m = beatId.match(/(\d+)/);
    beatId = m ? Number(m[1]) : NaN;
  }
  return Number.isFinite(beatId) ? beatId : null;
}

export function overlayFor(beatId) {
  const id = normaliseId(beatId);
  if (id === null || !OVERLAYS[id]) return [];
  // A fresh array of fresh objects per call: a renderer may tag or mutate the
  // specs it receives without contaminating the next seek.
  return OVERLAYS[id]().map(node => ({...node, init: {...node.init}}));
}

export default overlayFor;