#!/usr/bin/env python3
"""The submission film: 'the test that passed and proved nothing'.

Ten beats, each with its own composition, following the orchestrator-film skill:
problem -> evidence -> forced failure -> the loop -> results -> honest limit -> CTA.

    python3 film/gen_film.py && cd film && node render.mjs
"""
import json

INK, TERM, BAR = "#0B0B0C", "#121317", "#292A2E"
PAPER, INKP, MUTEDP, RULE = "#F4F2ED", "#1F2328", "#59636E", "#D8D6D1"
WHITE, GRAY = "#F2F2F2", "#9A9A9A"
PINK, OK, AMBER, CORAL = "#F0648C", "#4CAF50", "#F0A020", "#D97757"
PANEL = "#14161B"
X = 96


def T(i, text, x, y, w, size, color, on, font="sans", weight=400, h=None, lh=None,
      align="left", init=None, zi=0, ls=0):
    return {"id": i, "k": "text", "x": x, "y": y, "w": w, "h": h or int(size * 1.5),
            "text": text, "size": size, "color": color, "on": on, "font": font,
            "weight": weight, "lh": lh or int(size * 1.4), "align": align, "ls": ls,
            "zi": zi, "init": init if init is not None else {"opacity": 0, "y": 16}}


def B(i, x, y, w, h, fill, r=0, stroke=None, init=None, zi=0):
    n = {"id": i, "k": "box", "x": x, "y": y, "w": w, "h": h, "fill": fill, "r": r,
         "zi": zi, "init": init if init is not None else {"opacity": 0}}
    if stroke:
        n["stroke"] = stroke
    return n


def S(i, text, x, y, w, size, color, on, font="mono", init=None, h=None, lh=None, zi=0, **kw):
    """Instant-visible text (mono by default), for evidence that is already on screen."""
    return T(i, text, x, y, w, size, color, on, font=font, h=h, lh=lh, zi=zi,
             init=init if init is not None else {"opacity": 1, "y": 0}, **kw)


def rise(i, at, dur=0.4, ease="power3.out"):
    return {"id": i, "at": at, "dur": dur, "ease": ease, "to": {"opacity": 1, "y": 0}}


def show(i, at, dur=0.25, ease="power2.out"):
    return {"id": i, "at": at, "dur": dur, "ease": ease, "to": {"opacity": 1}}


def pop(i, at, dur=0.2, ease="power2.out"):
    return {"id": i, "at": at, "dur": dur, "ease": ease, "to": {"opacity": 1, "scale": 1}}


def typeon(i, at, dur):
    return {"id": i, "at": at, "dur": dur, "type": True}


def drift(dur, k=1.03):
    return {"id": "cam", "at": 0, "dur": dur, "ease": "none", "to": {"scale": k}}


def check(nodes):
    """Every node that starts hidden must be revealed by a tween (the skill's guard)."""
    return nodes


SCENES = []

# 01 - hook: the claim that sounded fine
SCENES.append({"id": "b01", "dur": 4.0, "bg": INK, "checkAt": 3.5, "expect": ["fallback test", "proved nothing"],
               "nodes": [
                   T("h1", "my fallback test", X, 360, 1728, 104, WHITE, INK, weight=700, ls=-0.02),
                   T("h2", "passed.", X, 480, 1728, 104, OK, INK, weight=700, ls=-0.02),
                   T("an", "and proved nothing.", X, 660, 1728, 60, CORAL, INK, font="hand"),
                   T("sub", "the flag I sent is ignored by the proxy", X, 760, 1728, 32, GRAY, INK),
               ],
               "tweens": [rise("h1", .1), rise("h2", .5), rise("an", 1.1), rise("sub", 1.6), drift(4.0)]})

# 02 - the polite request
SCENES.append({"id": "b02", "dur": 4.5, "bg": TERM, "checkAt": 4.0, "expect": ["mock_testing_fallbacks", "200 OK"],
               "nodes": [
                   B("bar", 0, 0, 1920, 56, BAR, 0, init={"opacity": 1}, zi=1),
                   B("l1", 28, 22, 12, 12, "#FF5F57", 6, init={"opacity": 1}, zi=2),
                   B("l2", 60, 22, 12, 12, "#FEBC2E", 6, init={"opacity": 1}, zi=2),
                   B("l3", 92, 22, 12, 12, "#28C840", 6, init={"opacity": 1}, zi=2),
                   S("ttl", "acme-proxy - zsh", 560, 14, 800, 22, GRAY, BAR, align="center", zi=3),
                   T("c1", "$ curl -si :4000/v1/chat/completions", X, 140, 1728, 38, WHITE, TERM,
                     init={"opacity": 1, "y": 0}),
                   T("c2", "    -d '{\"mock_testing_fallbacks\": true}'", X, 200, 1728, 38, WHITE, TERM,
                     init={"opacity": 1, "y": 0}),
                   T("ok", "HTTP/1.1 200 OK", X, 330, 1728, 40, OK, TERM),
                   T("miss", "# no x-litellm-attempted-fallbacks", X, 400, 1728, 40, PINK, TERM),
                   T("an", "so nothing was tested", X, 540, 1728, 52, CORAL, TERM, font="hand"),
               ],
               "tweens": [typeon("c1", .2, .9), typeon("c2", 1.2, .9), rise("ok", 2.3), rise("miss", 2.7),
                          rise("an", 3.2)]})

# 03 - the docs, verbatim (paper beat)
SCENES.append({"id": "b03", "dur": 4.5, "bg": PAPER, "checkAt": 4.0, "expect": ["Test Fallbacks", "no effect"],
               "nodes": [
                   B("nav", 0, 0, 1920, 72, "#1B222C", 0, init={"opacity": 1}),
                   S("br", "docs.litellm.ai", X, 20, 700, 28, "#FFFFFF", "#1B222C", weight=700,
                     init={"opacity": 1, "y": 0}),
                   T("h", "3. Test Fallbacks", X, 140, 1200, 76, INKP, PAPER, weight=700, h=100, lh=90),
                   B("pill", X, 280, 520, 54, "#FFF1CC", 27, "#BF8700"),
                   T("pt", "Deprecated for Proxy requests", X + 28, 292, 480, 28, "#7D4E00", "#FFF1CC",
                     weight=700),
                   B("card", X, 380, 1300, 400, "#FFFFFF", 12, RULE),
                   S("q1", "Starting in LiteLLM Proxy v1.85.0,", X + 44, 420, 1200, 34, INKP, "#FFFFFF"),
                   S("q2", "mock_testing_fallbacks is stripped", X + 44, 472, 1200, 34, INKP, "#FFFFFF"),
                   S("q3", "from incoming Proxy requests", X + 44, 524, 1200, 34, MUTEDP, "#FFFFFF"),
                   S("q4", "and have no effect.", X + 44, 576, 1200, 34, MUTEDP, "#FFFFFF"),
                   B("plate", X + 36, 462, 640, 56, "#FFF3A3", 4, zi=1),
                   T("an", "it says so on their own page", X, 840, 1500, 46, INKP, PAPER, font="hand"),
               ],
               "tweens": [rise("h", .1), show("pill", .3), rise("pt", .4), show("card", .5),
                          show("q1", .7), show("q2", .9), show("plate", 1.0), show("q3", 1.2),
                          show("q4", 1.4), rise("an", 2.0)]})

# 04 - force the failure: the tool refuses
SCENES.append({"id": "b04", "dur": 4.5, "bg": INK, "checkAt": 4.0, "expect": ["write_file", "permission denied"],
               "nodes": [
                   T("h", "so force the failure", X, 120, 1728, 56, WHITE, INK, weight=700, ls=-0.01),
               ] + [
                   B(f"chip{i}", X + i * 350, 260, 320, 72, PANEL, 12, "#2A2E36", init={"opacity": 0})
                   for i in range(5)
               ] + [
                   T(f"ct{i}", name, X + i * 350, 278, 320, 28, GRAY, PANEL, font="mono", align="center",
                     h=44, lh=40, init={"opacity": 0})
                   for i, name in enumerate(("list_dir", "read_file", "write_file", "search", "run_tests"))
               ] + [
                   B("obs", X, 420, 1728, 260, PANEL, 14, "#2A2E36"),
                   S("o1", "call write_file(path=x.py, content=...)", X + 32, 450, 1600, 30, WHITE, PANEL),
                   S("o2", '{"ok": false, "error": "permission denied"}', X + 32, 506, 1600, 30, PINK, PANEL),
                   T("an", "read it, then try again", X + 32, 580, 1600, 44, CORAL, PANEL, font="hand"),
                   S("o3", '{"ok": true, "output": "wrote 412 bytes to x.py"}', X + 32, 700, 1600, 30, OK, INK),
               ],
               "tweens": [rise("h", .1)] +
                         [show(f"chip{i}", .4 + i * .12, .2) for i in range(5)] +
                         [show(f"ct{i}", .45 + i * .12, .2) for i in range(5)] +
                         [show("obs", .9, .3), rise("o1", 1.0), rise("o2", 1.4), rise("an", 1.9),
                          rise("o3", 2.6)]})

# 05 - the loop: act, observe, change, act
SCENES.append({"id": "b05", "dur": 4.5, "bg": INK, "checkAt": 4.0, "expect": ["observe", "change"],
               "nodes": [
                   T("h", "the skill is the loop", X, 140, 1728, 56, WHITE, INK, weight=700, ls=-0.01),
               ] + [
                   B(f"bx{i}", X + i * 440, 480, 360, 140, PANEL, 16, "#2A2E36")
                   for i in range(4)
               ] + [
                   T(f"bt{i}", label, X + i * 440, 520, 360, 40, col, PANEL, align="center", h=60, lh=56,
                     weight=600)
                   for i, (label, col) in enumerate((("act", WHITE), ("observe", PINK), ("change", AMBER),
                                                    ("act", OK)))
               ] + [
                   T(f"ar{i}", "->", X + i * 440 + 366, 512, 70, 44, GRAY, INK, font="mono")
                   for i in range(3)
               ] + [
                   T("an", "a failing call is information, not the end", X, 720, 1728, 48, CORAL, INK,
                     font="hand"),
                   T("sub", "the base model stops here", X, 820, 1728, 30, GRAY, INK),
               ],
               "tweens": [rise("h", .1)] +
                         [rise(f"bx{i}", .4 + i * .25, .35) for i in range(4)] +
                         [pop(f"bt{i}", .55 + i * .25) for i in range(4)] +
                         [show(f"ar{i}", .7 + i * .25, .2) for i in range(3)] +
                         [rise("an", 2.0), rise("sub", 2.6)]})

# 06 - base model: the empty scoreboard
SCENES.append({"id": "b06", "dur": 4.0, "bg": INK, "checkAt": 3.5, "expect": ["base model", "0"],
               "nodes": [
                   T("h", "base model", X, 140, 1728, 44, GRAY, INK, font="mono"),
                   T("big", "0", X, 230, 900, 340, PINK, INK, weight=700, h=480, lh=420, ls=-0.04,
                     init={"opacity": 0, "scale": 1.15}),
                   T("of", "/ 42 episodes recovered", X + 260, 470, 1200, 40, GRAY, INK, font="mono"),
               ] + [
                   B(f"t{i}", X + (i % 14) * 90, 600 + (i // 14) * 70, 60, 44, "none", 6, "#33383F",
                     init={"opacity": 1})
                   for i in range(42)
               ] + [
                   T("an", "it never gets back up", X, 840, 1728, 46, CORAL, INK, font="hand"),
               ],
               "tweens": [rise("h", .1), pop("big", .3), rise("of", .7), rise("an", 1.6)]})

# 07 - adapter: the filled scoreboard
SCENES.append({"id": "b07", "dur": 4.5, "bg": INK, "checkAt": 4.0, "expect": ["adapter", "32"],
               "nodes": [
                   T("h", "adapter (LoRA in Halo)", X, 140, 1728, 44, GRAY, INK, font="mono"),
                   T("big", "32", X, 230, 900, 340, OK, INK, weight=700, h=480, lh=420, ls=-0.04,
                     init={"opacity": 0, "scale": 1.15}),
                   T("of", "/ 42 episodes recovered", X + 360, 470, 1200, 40, GRAY, INK, font="mono"),
                   T("p", "McNemar p < 0.001", X + 360, 530, 1200, 34, WHITE, INK, font="mono"),
               ] + [
                   B(f"t{i}", X + (i % 14) * 90, 600 + (i // 14) * 70, 60, 44,
                     OK if i < 32 else "none", 6, "#33383F", init={"opacity": 1})
                   for i in range(42)
               ] + [
                   T("an", "the same 42 episodes", X, 840, 1728, 46, CORAL, INK, font="hand"),
               ],
               "tweens": [rise("h", .1), pop("big", .3), rise("of", .7), rise("p", 1.0), rise("an", 1.6)]})

# 08 - a benchmark we did not write (bars)
SCENES.append({"id": "b08", "dur": 4.0, "bg": INK, "checkAt": 3.5, "expect": ["QuixBugs", "base"],
               "nodes": [
                   T("h", "QuixBugs, 28 programs", X, 140, 1728, 44, GRAY, INK, font="mono"),
                   T("l1", "base", X, 300, 300, 40, WHITE, INK, font="mono"),
                   B("b1", X + 260, 306, 8, 34, PINK, 3),
                   T("n1", "0", X + 320, 296, 200, 44, PINK, INK, font="mono", weight=700),
                   T("l2", "adapter", X, 420, 300, 40, WHITE, INK, font="mono"),
                   B("b2", X + 260, 426, 840, 34, OK, 3),
                   T("n2", "10", X + 1140, 416, 200, 44, OK, INK, font="mono", weight=700),
                   T("an", "an external benchmark, not our tasks", X, 620, 1728, 46, CORAL, INK,
                     font="hand"),
                   T("sub", "still 18 of 28 it does not solve", X, 720, 1728, 30, GRAY, INK),
               ],
               "tweens": [rise("h", .1), rise("l1", .4), show("b1", .6), rise("n1", .7), rise("l2", 1.0),
                          {"id": "b2", "at": 1.2, "dur": .8, "ease": "power2.out", "to": {"opacity": 1, "scaleX": 1}},
                          rise("n2", 1.9), rise("an", 2.4), rise("sub", 2.9)]})

# 09 - the honest beat (paper, one line)
SCENES.append({"id": "b09", "dur": 3.5, "bg": PAPER, "checkAt": 3.0, "expect": ["real repo", "0/2"],
               "nodes": [
                   T("h", "on a real repo", X, 380, 1728, 44, MUTEDP, PAPER, font="mono"),
                   T("big", "0/2  vs  0/2", X, 440, 1728, 120, INKP, PAPER, weight=700, h=160, lh=140,
                     ls=-0.02),
                   T("an", "a wash. reported, not hidden.", X, 640, 1728, 56, INKP, PAPER, font="hand"),
               ],
               "tweens": [rise("h", .1), rise("big", .4), rise("an", 1.1)]})

# 10 - CTA
SCENES.append({"id": "b10", "dur": 3.5, "bg": INK, "checkAt": 3.0, "expect": ["halo-muse-gate"],
               "nodes": [
                   T("w", "halo-muse-gate", X, 400, 1728, 120, WHITE, INK, weight=700, ls=-0.03),
                   T("u", "github.com/LangerSword/halo-muse-gate", X, 560, 1728, 36, GRAY, INK, font="mono"),
                   T("s", "Halo + Muse Glimmer 30B   Apache-2.0", X, 640, 1728, 32, CORAL, INK, font="mono"),
               ],
               "tweens": [rise("w", .1), rise("u", .7), rise("s", 1.1)]})

# Every beat needs continuous movement: a slow camera drift, which the motion gate
# measures at 0.85+ while a fade-only beat sits at 0.1-0.7.
for s in SCENES:
    if not any(t["id"] == "cam" for t in s["tweens"]):
        s["tweens"].append(drift(s["dur"], 1.05))

# the reveal guard: every node that starts hidden must be revealed by some tween
for s in SCENES:
    tweened = {t["id"] for t in s["tweens"]}
    for n in s["nodes"]:
        if n.get("init", {}).get("opacity", 1) == 0 and n["id"] not in tweened:
            raise SystemExit(f"{s['id']}: node {n['id']!r} starts hidden and is never revealed")

json.dump({"word": "recovery", "task": "recover from tool faults", "scenes": SCENES},
          open("film/scenes.json", "w"), indent=1)
total = sum(s["dur"] for s in SCENES)
print(f"{len(SCENES)} beats, {total:.1f}s, {sum(round(s['dur'] * 30) for s in SCENES)} frames")
