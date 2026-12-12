# Production script: "42 doors"

A 45-second 3D film with music. Every section names the subagent lane that builds it, so
the work splits into waves of three (more than that has OOM-killed this machine before).

## Concept

A dark corridor of 42 glowing door frames. A small orb (the agent) travels forward. At
the first fault the orb stops and the corridor dims: that is the base model, which gives
up. The film restarts, and this time each refused door flickers red, the orb reads it,
turns, and continues, lighting door after door. By the end 32 of 42 doors are lit behind
it. Then the camera pulls back, the wall of doors becomes the number 32/42, and the
honest card and the wordmark close it.

Music drives it: a heartbeat pulse that flatlines at the fault, then a kick pattern that
builds as the doors light.

## Format

- 1920x1080, 30fps, 45s. A 9:16 cut for X.
- Three.js world, bloom + vignette + grain, DOM type overlay (crisp text, always).
- Deterministic: every transform is a function of the frame number, never a clock.
- Palette: ink `#0B0B0C`, fog `#101318`, accent `#FF7A45`, success `#46D39A`,
  warning `#F0A020`, error `#F0648C`, paper `#F4F2ED` for the honest beat.

## Beat sheet

| # | Time | What happens | Copy | Music | Lane |
|---|---|---|---|---|---|
| 1 | 0-3s | Camera drifts down an unlit corridor, fog, the orb small in the middle distance | `42 episodes` | low drone, one heartbeat thump | B |
| 2 | 3-6s | First door: the orb reaches it, it stays shut, the orb dims and stops | `it stopped at the first one` | heartbeat flatlines | A |
| 3 | 6-9s | Hard flash to paper: the giant `0` | `0 recovered` | silence, one reverse swell | C |
| 4 | 9-12s | Restart: the same corridor, brighter, the orb moves again | `so I taught it to read the error` | kick enters, 100 BPM | B |
| 5 | 12-15s | A door refuses (red pulse), the orb pauses, reads (a ring of glyphs), turns | `refused` | a woodblock tick per refuse | A |
| 6 | 15-19s | The orb writes a patch (a bright thread to the door), the door opens | `read it, changed it, retried` | thread shimmer | A |
| 7 | 19-23s | Doors begin opening in a wave as the orb passes | `one by one` | arpeggio in 8ths | A |
| 8 | 23-27s | Time-lapse: the corridor fills with light, the orb is a streak | `32 of 42` | drums double, hats 8ths | A |
| 9 | 27-31s | Camera pulls back: the doors resolve into a giant `32/42` | `McNemar p < 0.001` | full groove, then a stop | C |
| 10 | 31-35s | Cut to an external grid: 28 squares, 10 turn green | `QuixBugs: 10/28` | sparse pluck, one per square | C |
| 11 | 35-38s | Paper card, plain, small type | `on a real repo: a wash (0/2 vs 0/2)` | music drops to the drone | C |
| 12 | 38-41s | Paper card continues | `reported, not hidden` | drone | C |
| 13 | 41-45s | Ink again: wordmark, light sweep | `halo-muse-gate` + `github.com/LangerSword/halo-muse-gate` | final chord, resolve | C |

## Lane briefs

### Lane A: the world (`film/world.mjs`, new file only)

Build the Three.js world as a function `buildWorld(THREE, spec)` returning
`{scene, camera, update(frame)}`:

- 42 door frames: `InstancedMesh` where possible, each a thin box frame plus an emissive
  plane. Store per-door state (open 0-1) and expose it via `update`.
- The orb: a sphere with an emissive material plus a point light that follows it.
- Volumetric shafts: cone geometry, additive, low opacity, one per 7 doors.
- Fog, a floor plane with a radial gradient texture drawn on a canvas, and a vignette.
- `update(frame)` must be a pure function of the frame. No `Date.now`, no rAF.

Contract: it may import nothing but `three`. It prints nothing. It never touches the DOM.

### Lane B: the camera and choreography (`film/choreo.mjs`, new file only)

Given `buildWorld`'s output, own the camera:
`cameraAt(frame) -> {position, lookAt, fov}` on a Catmull-Rom curve, plus the beat timing
table as data (`BEATS`, exported). It may call `world.update(frame)` but must not create
objects. It must handle the beat-3 paper cut by returning `null` (no 3D).

### Lane C: type and HUD (`film/type.mjs`, new file only)

Own every DOM overlay: a function `overlayFor(beat) -> [node specs]` in the same node
vocabulary as `gen_scale.py` (id, k, x, y, w, size, colour, text). Include the paper beats
3, 9-13 and their exact copy. Keep every string inside its box: the audit checks overflow.

### Lane D: the score (`film/score.py`, new file only)

Synthesize the bed with numpy and write `film/out/score.wav`:

- 100 BPM, A minor. Sections keyed to the beat table, not a loop.
- Drone (two detuned sines plus filtered noise), heartbeat (a 60 Hz sine thump with a fast
  decay), kick (sine sweep 120->45 Hz), hat (short high-passed noise), pluck (decaying
  triangle), shimmer (a slow noise sweep).
- Dynamics per act: quiet at 0-9s, kick from 9s, arpeggio from 19s, full from 23s, stop at
  31s, drone only 35-41s, final chord at 41s.
- Print the per-section RMS, and prove the spread is >= 5 dB (the skill's check).

### Lane E: render and verification (`film/render3d.mjs`, new file only)

Wire A-D into the existing frame loop: one page per scene, `window.seek(frame)` that calls
the world, the camera and the GSAP overlay, screenshot, ffmpeg. Then run the gates:
audit, OCR per beat, luminance floor, motion, cadence, and an audio check that the score's
RMS rises where the beat table says it should.

## Waves

- Wave 1 (3 lanes): A, B, D. These are the parts with no shared files.
- Integrate, then Wave 2 (2 lanes): C, E.

Every lane owns exactly one new file. Nothing in `agentenv/`, `jobs/` or the existing
film scripts is touched by a lane; I do the integration.

## Verification (the gates a lane's work must pass)

1. `node render.mjs` audit: every beat ok, no OVERFLOW / BOUNDS / CONTRAST.
2. OCR of each beat's anchor line.
3. Luminance floor: no beat under 40 mean with more than 60% below L20.
4. Motion: mean abs diff >= 0.8 per beat.
5. Score: per-section RMS spread >= 5 dB, and the peaks land on the beat table's times.
