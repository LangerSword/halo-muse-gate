# pyfilm: the recovery film

A 40-second, 1920x1080, 30 fps motion piece that tells the halo-muse-gate story:
a model post-trained to recover from tool failures.

Every frame is drawn procedurally with **numpy + Pillow** and piped as raw RGB
into **ffmpeg** (x264). No HTML, no JS, no Blender, no three.js. The film is
deterministic: `render_frame(n)` is a pure function of the frame number, so the
same frame number always produces the same pixels (fixed seeds throughout).

## The twelve beats (100 frames / ~3.3 s each)

| # | Beat | Type |
|---|------|------|
| 1 | 42 episodes | `42 episodes` |
| 2 | the first fault stops it | `the first fault / stops it` |
| 3 | 0 recovered | hero `0` |
| 4 | force the failure | `force the / failure` (paper) |
| 5 | refused write | `refused write` + a stamped `EACCES` card |
| 6 | read the error | a traceback that scans and locks onto the error line |
| 7 | retry | `retry` + an error card flipping to success |
| 8 | doors light one by one | a corridor whose doors light in a wave |
| 9 | 32 of 42 | a 42-tick dial filling to 32, hero `32` |
| 10 | QuixBugs 10/28 | a 28-cell grid, 10 lit |
| 11 | the honest wash | paper card, `the honest wash` |
| 12 | halo-muse-gate | wordmark with a light sweep |

## Visual system

Every beat shares the same moving ground, layered in this order:

- a radial gradient field (computed at 1/8 resolution and upscaled),
- a perspective floor grid converging on a vanishing point, scrolling with time,
- hundreds of parallax particles (per-particle depth drives speed, size, brightness),
- a breathing glow that follows the score's loudness,
- a reactive waveform scope read straight from `score.wav`,
- kinetic display type that slides behind a moving mask (never just appears),
- film grain from one pre-generated noise tile shifted per frame,
- a cached vignette.

Palette: ink `#0B0B0C`, paper `#F4F2ED`, accent `#FF7A45`, success `#46D39A`,
error `#F0648C`, muted `#8B93A1`.

## Layout

```
film/pyfilm/
  film.py              # render loop -> ffmpeg; still / measure subcommands
  framecheck.py        # numeric checks: brightness, motion, type legibility
  bench.py             # per-stage timing of a typical composite frame
  filmkit/
    palette.py         # colours, format, cached fonts
    timeline.py        # the 12 beats and their copy
    motion.py          # easing, deterministic hash noise, beat timing
    gfx.py             # compositing, gradients, masks, glow, text
    backdrop.py        # gradient / grid / particles / grain / waveform / vignette
    score.py           # score.wav -> per-frame loudness envelope
    scenes.py          # the twelve scenes
  out/recovery-pyfilm.mp4
```

## Measured results

- **Frames / duration / size:** 1200 frames, 40.000 s, 59.25 MB (11.85 Mbps).
- **Streams:** h264 1920x1080 30 fps + AAC stereo 48 kHz (the 45 s score, trimmed by `-shortest`).
- **s/frame:** 0.555 s measured over the full render (11.0 min wall). Projection from a
  24-frame sample spread across all 12 beats was 0.426 s/frame (8.5 min) before the
  final encode settings; the earlier 20-frame sample measured on beat 0 alone
  under-estimated at 0.545 s/frame because beat 1 is the most expensive scene.
- **Luminance (ffmpeg signalstats, YAVG per frame):** mean 58.0, min 26.8 (frame 500),
  max 182.5 (frame 1003), p05/p50/p95 = 30.2/35.1/179.7. No frame below L10.
- **Motion (YDIF per frame on the encode):** mean 1.80, every beat >= 1.14.
- **Renderer peak RSS:** ~708 MB.

The grain amount and encode settings were chosen by measurement, not taste
(`grain_test.py`): grain 8 at crf 18 keeps visible grain (decoded YDIF 1.02, ~10.6 Mbps)
where crf 16 ballooned to 32 Mbps for little perceptual gain, and grain 4 at crf 18
dissolved to YDIF 0.20.

## Run

```sh
cd film/pyfilm
/usr/bin/python3.14 film.py measure --frames 24   # s/frame across all beats
/usr/bin/python3.14 framecheck.py                  # type/brightness/motion checks
/usr/bin/python3.14 film.py render                 # 1200 frames + score -> mp4
```

`/usr/bin/python3.14` is the system interpreter that carries numpy and Pillow;
the repo `.venv` interpreter cannot be launched in this environment.
