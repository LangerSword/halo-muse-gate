# Direction: "the scale that always says 5kg"

A 36-second vertical film for X. No terminal, no code window, no talking head. One
physical metaphor carried to the end, then the real numbers.

## The idea

My fallback test was a bathroom scale whose needle never moves. Put a feather on it: 5kg.
Put a dumbbell on it: 5kg. Put a cat on it: 5kg. It "passed" every weighing because it
measured nothing. The fix was not a better scale, it was putting a real weight on it and
watching the needle slam.

That is exactly the bug: a test that cannot fail is not a test. The metaphor is a scale,
so the film never needs a terminal to explain it.

## Format

- 9:16, 1080x1920, 30fps, 36s. A 16:9 cut for the Space embed.
- Paper and ink, not dark UI. A warm cream ground, one red accent, one green.
- No voiceover. Captions carry the copy, like a creator's own captions: short, lower
  third, 3-6 words per card.
- Music: a metronome tick that stays constant, then a bass hit when the weight lands.

## Beats

| Time | On screen | Caption |
|---|---|---|
| 0:00-0:03 | A cream bathroom scale, needle dead centre. A feather floats down onto it. | `my test passed` |
| 0:03-0:06 | A dumbbell drops. The scale barely flexes. The needle does not move. | `every time` |
| 0:06-0:09 | A cat walks on. Needle: same. Slight comic beat. | `it always said the same thing` |
| 0:09-0:12 | Zoom into the needle: it is printed on a sticker. Peel it: nothing behind. | `it measured nothing` (red) |
| 0:12-0:15 | Hard cut to black. One line, huge serif: `a test that cannot fail`. | none |
| 0:15-0:19 | The calibration weight drops from the top of frame. The needle SLAMS to the real value. Bass hit. | `so I forced the failure` |
| 0:19-0:26 | Five paper cards in a row (the tools), one jams red, the card flips, a green card slides in, the row keeps moving. No text window. | `refused write -> read the error -> retry` |
| 0:26-0:31 | A giant dial: needle at 0. Forty-two tick marks, all empty. Then the adapter: needle swings to 32, ticks fill in a wave. | `0/42  ->  32/42` |
| 0:31-0:34 | Twenty-eight small squares. Ten light green, the rest stay grey. | `10/28 on a benchmark I didn't write` |
| 0:34-0:36 | Cream ground. One small card: `real repo: a wash`. Then the wordmark. | `halo-muse-gate` |

## Why it works as a post

- The hook is a visual joke anyone gets in one second, before any jargon.
- The turn at 0:12 is the pattern interrupt: black frame, one line, no music.
- The payoff is physical (a needle slamming) instead of a number appearing.
- The last two beats are honest, which is the part that makes the rest believable.

## How to build it

The scale, the weight, the cards, the dial and the ticks are plain shapes: rounded
rectangles, a needle line, an arc, a grid of small squares. That is exactly what the film
renderer draws, with GSAP for the drop, the slam (a fast easing overshoot, then settle),
the card flip (rotationY) and the tick wave (stagger). No terminal text is needed at all,
which is the point.

Suggested beats: 10, about 36s, one scene per row above, camera drift in every beat.
