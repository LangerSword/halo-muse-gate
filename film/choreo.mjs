// Camera choreography for "42 doors" (see SCRIPT.md, lane B).
//
// Pure functions of the frame number: no clock, no random, no DOM, no
// imports. cameraAt(frame) returns {position, lookAt, fov} on a Catmull-Rom
// path, or null on the paper beats (3, 10, 11, 12, 13), which have no 3D.
//
// Corridor axis is -Z: the camera starts far back at z=+30, pushes forward
// (decreasing z) through beats 1-8 following the orb, then in beat 9 pulls
// back, rises and widens to reveal the wall of doors as 32/42. Beat 9 is a
// 3D beat ("camera pulls back"); the cuts to the external grid (10) and the
// paper/ink cards (11-13) are non-3D, hence null there.
//
// Frame math: 30fps, 45s -> frames 0..1349. Beat ranges are the SCRIPT.md
// second ranges scaled by 30, endFrame inclusive.

export const BEATS = Object.freeze([
  // 1: 0-3s drift down unlit corridor; 2: 3-6s orb stops at first door
  Object.freeze({ id: 1, startFrame: 0, endFrame: 89, kind: '3d' }),
  Object.freeze({ id: 2, startFrame: 90, endFrame: 179, kind: '3d' }),
  // 3: 6-9s hard flash to paper, giant 0
  Object.freeze({ id: 3, startFrame: 180, endFrame: 269, kind: 'paper' }),
  // 4: 9-12s restart; 5: 12-15s refuses/reads; 6: 15-19s patch/opens
  Object.freeze({ id: 4, startFrame: 270, endFrame: 359, kind: '3d' }),
  Object.freeze({ id: 5, startFrame: 360, endFrame: 449, kind: '3d' }),
  Object.freeze({ id: 6, startFrame: 450, endFrame: 569, kind: '3d' }),
  // 7: 19-23s opening wave; 8: 23-27s time-lapse, 32 of 42
  Object.freeze({ id: 7, startFrame: 570, endFrame: 689, kind: '3d' }),
  Object.freeze({ id: 8, startFrame: 690, endFrame: 809, kind: '3d' }),
  // 9: 27-31s camera pulls back, doors resolve into 32/42
  Object.freeze({ id: 9, startFrame: 810, endFrame: 929, kind: '3d' }),
  // 10: 31-35s external grid; 11: 35-38s paper card; 12: 38-41s paper card;
  // 13: 41-45s ink wordmark card
  Object.freeze({ id: 10, startFrame: 930, endFrame: 1049, kind: 'paper' }),
  Object.freeze({ id: 11, startFrame: 1050, endFrame: 1139, kind: 'paper' }),
  Object.freeze({ id: 12, startFrame: 1140, endFrame: 1229, kind: 'paper' }),
  Object.freeze({ id: 13, startFrame: 1230, endFrame: 1349, kind: 'paper' }),
]);

// Catmull-Rom control points for the camera position. Index = spline
// parameter u at integer values. P3 is both the end of beat 2 and the
// restart point of beat 4, so the camera re-enters from the exact pose it
// left before the beat-3 paper cut (no jump across the cut).
const POSITION_POINTS = [
  [0, 1.9, 30], // P0 far back (beat 1 start)
  [0.6, 1.7, 20], // P1
  [-0.5, 1.6, 12], // P2
  [0, 1.6, 7], // P3 at the first door: stop / restart
  [0.4, 1.6, 2], // P4
  [-0.4, 1.7, -5], // P5 past the refuse/read beats
  [0.5, 1.6, -11], // P6
  [-0.3, 1.8, -17], // P7 opening wave
  [0.4, 2.0, -23], // P8 time-lapse
  [0, 2.2, -29], // P9 far end of the corridor (beat 8 end)
  [0, 3.2, -18], // P10 pullback: backing out and rising
  [0, 4.2, -6], // P11
  [0, 5.0, 6], // P12 wide final framing (beat 9 end)
];

// Look-at targets, one per position point: ahead of the camera down the
// corridor while pushing in, settling on the door wall while pulling back.
const LOOKAT_POINTS = [
  [0, 1.5, 10],
  [0, 1.5, 2],
  [0, 1.5, -4],
  [0, 1.5, -6],
  [0, 1.5, -10],
  [0, 1.5, -16],
  [0, 1.6, -21],
  [0, 1.6, -27],
  [0, 1.7, -31],
  [0, 1.8, -33],
  [0, 1.8, -32],
  [0, 2.0, -28],
  [0, 2.2, -24],
];

// Vertical FOV per control point: slight push-in while travelling forward,
// widening on the pullback to take in the whole wall.
const FOV_POINTS = [58, 56, 54, 52, 52, 54, 56, 58, 60, 62, 66, 70, 72];

// Spline parameter u reached at each 3D beat boundary. Beat 5 (pause/read)
// advances u only a little; beat 9 (pullback) traverses the last three
// points. Between boundaries u follows a smoothstep in local beat progress,
// so u-velocity is zero at every beat boundary and finite everywhere: the
// camera settles at each beat change instead of jerking.
const U_AT_BEAT_START = new Map([
  [1, 0],
  [2, 1.2],
  [4, 3.0],
  [5, 4.0],
  [6, 4.7],
  [7, 5.8],
  [8, 7.4],
  [9, 9.0],
]);
const U_AT_BEAT_END = new Map([
  [1, 1.2],
  [2, 3.0],
  [4, 4.0],
  [5, 4.7],
  [6, 5.8],
  [7, 7.4],
  [8, 9.0],
  [9, 12.0],
]);

function smoothstep(t) {
  return t * t * (3 - 2 * t);
}

function beatAt(frame) {
  for (const beat of BEATS) {
    if (frame >= beat.startFrame && frame <= beat.endFrame) return beat;
  }
  return null;
}

// Uniform Catmull-Rom interpolation over an array of [x,y,z] points.
// Endpoints are duplicated so the curve passes through the first/last point.
function catmullRom(points, u) {
  const last = points.length - 1;
  const clamped = Math.min(Math.max(u, 0), last);
  const i = Math.min(Math.floor(clamped), last - 1);
  const t = clamped - i;
  const p0 = points[Math.max(i - 1, 0)];
  const p1 = points[i];
  const p2 = points[i + 1];
  const p3 = points[Math.min(i + 2, last)];
  const t2 = t * t;
  const t3 = t2 * t;
  const out = [0, 0, 0];
  for (let c = 0; c < 3; c++) {
    out[c] =
      0.5 *
      (2 * p1[c] +
        (-p0[c] + p2[c]) * t +
        (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2 +
        (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3);
  }
  return out;
}

function fovAt(u) {
  const last = FOV_POINTS.length - 1;
  const clamped = Math.min(Math.max(u, 0), last);
  const i = Math.min(Math.floor(clamped), last - 1);
  const t = smoothstep(clamped - i);
  return FOV_POINTS[i] + (FOV_POINTS[i + 1] - FOV_POINTS[i]) * t;
}

export function cameraAt(frame) {
  if (!Number.isFinite(frame)) return null;
  const beat = beatAt(frame);
  if (beat === null || beat.kind === 'paper') return null;

  const span = beat.endFrame - beat.startFrame + 1;
  const local = (frame - beat.startFrame + 0.5) / span; // centre of the frame's exposure
  const uStart = U_AT_BEAT_START.get(beat.id);
  const uEnd = U_AT_BEAT_END.get(beat.id);
  const u = uStart + (uEnd - uStart) * smoothstep(local);

  return {
    position: catmullRom(POSITION_POINTS, u),
    lookAt: catmullRom(LOOKAT_POINTS, u),
    fov: fovAt(u),
  };
}
