#!/usr/bin/env python3
"""Film v2: 'passed. and proved nothing.'

A richer cut than gen_film.py: 3D perspective reveals, glass panels, atmosphere fields,
kinetic type, an orbiting loop diagram and two scoreboards. Each beat has its own world,
per the orchestrator-film skill, and every hidden node is revealed by a tween.

    python3 film/gen_film_v2.py && cd film && node render.mjs
"""
import json

INK, TERM, BAR = "#0B0B0C", "#121317", "#292A2E"
DEEP = "#0E1016"
PAPER, INKP, MUTEDP, RULE = "#F4F2ED", "#1F2328", "#59636E", "#D8D6D1"
WHITE, GRAY = "#F2F2F2", "#AEB6C4"
PINK, OK, AMBER, ACCENT = "#F0648C", "#46D39A", "#F0A020", "#FF7A45"
PANEL = "#14161B"
X = 96
GLASS = {"background": "rgba(255,255,255,0.045)", "border": "1px solid rgba(255,255,255,0.12)",
         "backdropFilter": "blur(18px)", "boxShadow": "0 30px 80px rgba(0,0,0,0.55)"}
SCAN = {"background": "repeating-linear-gradient(0deg, rgba(255,255,255,0.035) 0 1px, transparent 1px 4px)"}
VIGNETTE = {"background": "radial-gradient(ellipse at center, transparent 45%, rgba(0,0,0,0.55))"}


def T(i, text, x, y, w, size, color, on, font="sans", weight=400, h=None, lh=None,
      align="left", init=None, zi=0, ls=0, style=None, bleed=False):
    n = {"id": i, "k": "text", "x": x, "y": y, "w": w, "h": h or int(size * 1.5),
         "text": text, "size": size, "color": color, "on": on, "font": font,
         "weight": weight, "lh": lh or int(size * 1.4), "align": align, "ls": ls,
         "zi": zi, "init": init if init is not None else {"opacity": 0, "y": 16}}
    if style:
        n["style"] = style
    if bleed:
        n["bleed"] = True
    return n


def B(i, x, y, w, h, fill, r=0, stroke=None, init=None, zi=0, style=None, bleed=True):
    n = {"id": i, "k": "box", "x": x, "y": y, "w": w, "h": h, "fill": fill, "r": r,
         "zi": zi, "init": init if init is not None else {"opacity": 0}}
    if stroke:
        n["stroke"] = stroke
    if style:
        n["style"] = style
    if bleed:
        n["bleed"] = True
    return n


def SV(i, x, y, w, h, svg, init=None, zi=0):
    return {"id": i, "k": "svg", "x": x, "y": y, "w": w, "h": h, "svg": svg, "zi": zi,
            "bleed": True, "init": init if init is not None else {"opacity": 0}}


def glow(i, x, y, w, h, color, blur=180, alpha=0.35, init=None):
    """An atmosphere field: one soft blob. Never carries text.

    Kept deliberately faint: it sits behind type, and a bright blob is what makes
    coloured text unreadable.
    """
    a = float(alpha) * 0.55
    return B(i, x, y, w, h, color, 999, init=init or {"opacity": 0},
             style={"filter": f"blur({blur}px)", "opacity": f"{a:.2f}", "mixBlendMode": "screen"})


def rise(i, at, dur=0.45, ease="power3.out"):
    return {"id": i, "at": at, "dur": dur, "ease": ease, "to": {"opacity": 1, "y": 0}}


def show(i, at, dur=0.25, ease="power2.out"):
    return {"id": i, "at": at, "dur": dur, "ease": ease, "to": {"opacity": 1}}


def pop3d(i, at, dur=0.7, ease="expo.out"):
    """A 3D entrance: come up out of the floor of the frame."""
    return {"id": i, "at": at, "dur": dur, "ease": ease,
            "to": {"opacity": 1, "rotationX": 0, "rotationY": 0, "z": 0, "y": 0, "scale": 1}}


def typeon(i, at, dur):
    return {"id": i, "at": at, "dur": dur, "type": True}


def drift(dur, k=1.04):
    return {"id": "cam", "at": 0, "dur": dur, "ease": "none", "to": {"scale": k}}


def tilt(rx=0, ry=0, z=0):
    return {"opacity": 0, "rotationX": rx, "rotationY": ry, "z": z,
            "transformPerspective": 1400, "scale": 1.04, "y": 30}


SCENES = []

# 01 - the claim, with a living field behind it
SCENES.append({"id": "b01", "dur": 4.0, "bg": INK, "checkAt": 3.5,
               "expect": ["fallback test", "proved nothing"],
               "nodes": [
                   glow("g1", -260, 120, 1300, 900, ACCENT, 200, "0.30"),
                   glow("g2", 1100, 500, 1100, 700, "#3B5BFF", 220, "0.22"),
                   T("lab", "01 / the claim", X, 110, 800, 22, GRAY, INK, font="mono", ls=0.18),
                   T("t1", "my fallback test", X, 330, 1600, 116, WHITE, INK, weight=700, ls=-0.03,
                     init=tilt(46), h=170, lh=150),
                   T("t2", "passed.", X, 480, 1600, 116, OK, INK, weight=700, ls=-0.03,
                     init=tilt(46), h=170, lh=150),
                   T("an", "and proved nothing.", X, 700, 1600, 78, ACCENT, INK, font="hand"),
                   B("rule", X, 800, 720, 2, "#2A2E36", 1, init={"opacity": 1}),
               ],
               "tweens": [show("g1", 0, 1.6), show("g2", .3, 1.6), rise("lab", .1),
                          pop3d("t1", .2, .8), pop3d("t2", .55, .8), rise("an", 1.3),
                          {"id": "g1", "at": .5, "dur": 3.5, "ease": "none", "to": {"x": 80}},
                          {"id": "g2", "at": .5, "dur": 3.5, "ease": "none", "to": {"x": -120}},
                          drift(4.0, 1.05)]})

# 02 - the polite request, a terminal floating in space
SCENES.append({"id": "b02", "dur": 4.5, "bg": DEEP, "checkAt": 4.0,
               "expect": ["mock_testing_fallbacks", "200 OK"],
               "nodes": [
                   glow("g1", 200, 60, 1500, 900, "#2B4CFF", 220, "0.18"),
                   B("win", 190, 120, 1540, 780, TERM, 20, "#2A2E36", init=tilt(-10, -16, -300),
                     style={"boxShadow": "0 60px 140px rgba(0,0,0,0.75)"}),
                   B("bar", 190, 120, 1540, 56, BAR, 20, init={"opacity": 1}),
                   B("l1", 218, 142, 12, 12, "#FF5F57", 6, init={"opacity": 1}),
                   B("l2", 250, 142, 12, 12, "#FEBC2E", 6, init={"opacity": 1}),
                   B("l3", 282, 142, 12, 12, "#28C840", 6, init={"opacity": 1}),
                   T("ttl", "acme-proxy - zsh", 730, 134, 500, 20, GRAY, BAR, font="mono",
                     align="center", init={"opacity": 1, "y": 0}),
                   T("c1", "$ curl -si :4000/v1/chat/completions", 230, 240, 1480, 34, WHITE, TERM,
                     init={"opacity": 1, "y": 0}),
                   T("c2", "    -d '{\"mock_testing_fallbacks\": true}'", 230, 296, 1480, 34, WHITE, TERM,
                     init={"opacity": 1, "y": 0}),
                   T("ok", "HTTP/1.1 200 OK", 230, 420, 1480, 38, OK, TERM),
                   T("miss", "# no x-litellm-attempted-fallbacks", 230, 486, 1480, 38, PINK, TERM),
                   B("stamp", 900, 620, 520, 120, "transparent", 10, PINK,
                     init={"opacity": 0, "scale": 1.8, "rotation": -8},
                     style={"borderWidth": "5px"}),
                   T("st", "STRIPPED", 920, 645, 480, 74, PINK, TERM, weight=700, align="center",
                     init={"opacity": 0}),
                   B("scan", 190, 120, 1540, 780, "transparent", 20, init={"opacity": 1},
                     style=SCAN),
               ],
               "tweens": [show("g1", 0, 1.5), pop3d("win", .1, .9), show("bar", .2),
                          show("l1", .2), show("l2", .2), show("l3", .2), rise("ttl", .3),
                          typeon("c1", .4, .7), typeon("c2", 1.1, .8), rise("ok", 2.1),
                          rise("miss", 2.5), {"id": "stamp", "at": 3.0, "dur": .25, "ease": "power2.out",
                                              "to": {"opacity": 1, "scale": 1, "rotation": -8}},
                          show("st", 3.05), drift(4.5, 1.05)]})

# 03 - the docs page as a floating sheet of paper
SCENES.append({"id": "b03", "dur": 4.5, "bg": INK, "checkAt": 4.0,
               "expect": ["Test Fallbacks", "no effect"],
               "nodes": [
                   glow("g1", 300, 100, 1400, 900, "#FFFFFF", 240, "0.10"),
                   B("sheet", 230, 120, 1460, 820, PAPER, 10, init=tilt(6, 12, -200),
                     style={"boxShadow": "0 50px 120px rgba(0,0,0,0.6)"}),
                   B("nav", 230, 120, 1460, 64, "#1B222C", 10, init={"opacity": 1}),
                   T("br", "docs.litellm.ai", 262, 138, 700, 26, "#FFFFFF", "#1B222C", font="mono",
                     weight=700, init={"opacity": 1, "y": 0}),
                   T("bc", "Docs  >  Proxy  >  Reliability", 262, 210, 1000, 24, MUTEDP, PAPER,
                     font="mono"),
                   T("h", "3. Test Fallbacks", 262, 250, 1200, 66, INKP, PAPER, weight=700, h=88, lh=80),
                   B("pill", 262, 360, 480, 48, "#FFF1CC", 24, "#BF8700"),
                   T("pt", "Deprecated for Proxy requests", 286, 370, 440, 24, "#7D4E00", "#FFF1CC",
                     weight=700),
                   B("card", 262, 440, 1180, 330, "#FFFFFF", 10, RULE),
                   T("q1", "Starting in LiteLLM Proxy v1.85.0,", 292, 470, 1120, 30, INKP, "#FFFFFF"),
                   T("q2", "mock_testing_fallbacks is stripped", 292, 516, 1120, 30, INKP, "#FFFFFF"),
                   T("q3", "from incoming Proxy requests", 292, 562, 1120, 30, MUTEDP, "#FFFFFF"),
                   T("q4", "and have no effect.", 292, 608, 1120, 30, MUTEDP, "#FFFFFF"),
                   B("plate", 286, 508, 560, 48, "#FFF3A3", 4, zi=1,
                     init={"opacity": 0, "scaleX": 0}, style={"transformOrigin": "left center"}),
                   T("an", "their own page says it", 262, 810, 1200, 44, INKP, PAPER, font="hand"),
               ],
               "tweens": [show("g1", 0, 1.5), pop3d("sheet", .05, .9), show("nav", .1), rise("br", .2),
                          rise("bc", .5), rise("h", .6), show("pill", .9), rise("pt", 1.0),
                          show("card", .8), rise("q1", 1.1), rise("q2", 1.3),
                          {"id": "plate", "at": 1.35, "dur": .4, "ease": "power2.out",
                           "to": {"opacity": 0.9, "scaleX": 1}},
                          rise("q3", 1.6), rise("q4", 1.8), rise("an", 2.3), drift(4.5, 1.04)]})

# 04 - the tool that refuses, glass chips
SCENES.append({"id": "b04", "dur": 4.5, "bg": INK, "checkAt": 4.0,
               "expect": ["write_file", "permission denied"],
               "nodes": [
                   glow("g1", 500, 300, 1200, 700, PINK, 220, "0.18"),
                   T("h", "so force the failure", X, 120, 1728, 60, WHITE, INK, weight=700, ls=-0.02),
                   T("lab", "02 / the tool says no", X + 1290, 132, 438, 22, GRAY, INK, font="mono",
                     align="right", ls=0.18),
               ] + [
                   B(f"chip{i}", X + i * 350, 270, 320, 84, PANEL, 14, "#2A2E36",
                     init={**GLASS, "opacity": 0, "rotationX": 40, "transformPerspective": 1200})
                   for i in range(5)
               ] + [
                   T(f"ct{i}", name, X + i * 350, 292, 320, 26, GRAY, PANEL, font="mono", align="center",
                     h=44, lh=40, init={"opacity": 0})
                   for i, name in enumerate(("list_dir", "read_file", "write_file", "search", "run_tests"))
               ] + [
                   B("obs", X, 450, 1728, 280, PANEL, 16, "#2A2E36",
                     style={"boxShadow": "0 30px 80px rgba(0,0,0,0.5)"}),
                   T("o1", "call write_file(path=x.py, content=...)", X + 32, 480, 1600, 30, WHITE, PANEL,
                     font="mono"),
                   T("o2", '{"ok": false, "error": "permission denied"}', X + 32, 536, 1600, 30, PINK,
                     PANEL, font="mono"),
                   T("an", "read it, then try again", X + 32, 610, 1600, 44, ACCENT, PANEL, font="hand"),
                   T("o3", '{"ok": true, "output": "wrote 412 bytes to x.py"}', X + 32, 760, 1600, 30, OK,
                     INK, font="mono"),
               ],
               "tweens": [show("g1", 0, 1.5), rise("h", .1), rise("lab", .2)] +
                         [pop3d(f"chip{i}", .4 + i * .1, .5) for i in range(5)] +
                         [show(f"ct{i}", .55 + i * .1) for i in range(5)] +
                         [show("obs", 1.0, .3), rise("o1", 1.1), rise("o2", 1.5),
                          {"id": "chip2", "at": 1.4, "dur": .3, "ease": "power2.out",
                           "to": {"borderColor": PINK, "scale": 1.06}},
                          rise("an", 2.0), rise("o3", 2.7), drift(4.5, 1.05)]})

# 05 - the loop, orbiting
SCENES.append({"id": "b05", "dur": 4.5, "bg": INK, "checkAt": 4.0, "expect": ["observe", "change"],
               "nodes": [
                   glow("g1", 560, 180, 900, 800, OK, 240, "0.12"),
                   T("h", "the loop is the skill", X, 120, 1728, 60, WHITE, INK, weight=700, ls=-0.02),
                   SV("ring", 660, 260, 600, 600,
                      '<svg viewBox="0 0 600 600"><circle cx="300" cy="300" r="230" fill="none" '
                      'stroke="#23262D" stroke-width="2" stroke-dasharray="6 10"/>'
                      '<circle cx="300" cy="300" r="150" fill="none" stroke="#1A1C22" stroke-width="1"/>'
                      '</svg>'),
                   B("dot", 886, 266, 26, 26, ACCENT, 13, init={"opacity": 0},
                     style={"boxShadow": "0 0 30px #FF7A45"}),
                   T("n1", "act", 820, 140, 240, 44, WHITE, INK, font="mono", align="center"),
                   T("n2", "observe", 1040, 530, 280, 44, PINK, INK, font="mono", align="center"),
                   T("n3", "change", 620, 530, 280, 44, AMBER, INK, font="mono", align="center"),
                   T("n4", "act", 540, 140, 240, 44, OK, INK, font="mono", align="center"),
                   T("an", "a failing call is information", X, 900, 1728, 46, ACCENT, INK, font="hand"),
               ],
               "tweens": [show("g1", 0, 1.5), rise("h", .1), show("ring", .3, .5),
                          rise("n1", .5), rise("n2", .6), rise("n3", .7), rise("n4", .8),
                          show("dot", .6, .2),
                          {"id": "dot", "at": .8, "dur": 1.0, "ease": "none", "to": {"x": 320, "y": 300}},
                          {"id": "dot", "at": 1.8, "dur": 1.0, "ease": "none", "to": {"x": -200, "y": 300}},
                          rise("an", 2.2), drift(4.5, 1.05)]})

# 06 - base model scoreboard
SCENES.append({"id": "b06", "dur": 4.0, "bg": INK, "checkAt": 3.5, "expect": ["base model", "0"],
               "nodes": [
                   glow("g1", 0, 200, 1200, 900, PINK, 240, "0.14"),
                   T("lab", "03 / the numbers", X, 110, 800, 22, GRAY, INK, font="mono", ls=0.18),
                   T("h", "base model", X, 170, 1200, 44, GRAY, INK, font="mono"),
                   T("big", "0", X, 240, 700, 360, PINK, INK, weight=700, h=500, lh=440, ls=-0.04,
                     init={**tilt(88, 0), "scale": 1.1}),
                   T("of", "/ 42 episodes recovered", X + 250, 520, 1200, 40, GRAY, INK, font="mono"),
               ] + [
                   B(f"t{i}", X + (i % 14) * 90, 640 + (i // 14) * 70, 60, 44, "transparent", 6,
                     "#33383F", init={"opacity": 1})
                   for i in range(42)
               ] + [
                   T("an", "it never gets back up", X, 900, 1728, 46, ACCENT, INK, font="hand"),
               ],
               "tweens": [show("g1", 0, 1.5), rise("lab", .1), rise("h", .2), pop3d("big", .3, .8),
                          rise("of", .8), rise("an", 1.8), drift(4.0, 1.05)]})

# 07 - adapter scoreboard, 32 lit
SCENES.append({"id": "b07", "dur": 4.5, "bg": INK, "checkAt": 4.0, "expect": ["adapter", "32"],
               "nodes": [
                   glow("g1", 0, 200, 1200, 900, OK, 240, "0.16"),
                   T("lab", "03 / the numbers", X, 110, 800, 22, GRAY, INK, font="mono", ls=0.18),
                   T("h", "adapter (LoRA in Halo)", X, 170, 1400, 44, GRAY, INK, font="mono"),
                   T("big", "32", X, 240, 700, 360, "#5BE0A8", INK, weight=700, h=500, lh=440, ls=-0.04,
                     init={**tilt(88, 0), "scale": 1.1}),
                   T("of", "/ 42 episodes recovered", X + 560, 520, 1200, 40, GRAY, INK, font="mono"),
                   T("p", "McNemar p < 0.001", X + 560, 580, 1200, 34, WHITE, INK, font="mono"),
               ] + [
                   B(f"t{i}", X + (i % 14) * 90, 640 + (i // 14) * 70, 60, 44,
                     OK if i < 32 else "transparent", 6, "#33383F",
                     init={"opacity": 1, "scale": 0.2} if i < 32 else {"opacity": 1})
                   for i in range(42)
               ] + [
                   T("an", "the same 42 episodes", X, 900, 1728, 46, ACCENT, INK, font="hand"),
               ],
               "tweens": [show("g1", 0, 1.5), rise("lab", .1), rise("h", .2), pop3d("big", .3, .8),
                          rise("of", .8), rise("p", 1.1)] +
                         [{"id": f"t{i}", "at": .9 + i * .03, "dur": .25, "ease": "power2.out",
                           "to": {"opacity": 1, "scale": 1}} for i in range(32)] +
                         [rise("an", 2.2), drift(4.5, 1.05)]})

# 08 - external benchmark bars
SCENES.append({"id": "b08", "dur": 4.0, "bg": INK, "checkAt": 3.5, "expect": ["QuixBugs", "base"],
               "nodes": [
                   glow("g1", 300, 300, 1300, 600, "#3B5BFF", 240, "0.12"),
                   T("h", "QuixBugs, 28 programs", X, 140, 1728, 44, GRAY, INK, font="mono"),
                   T("sub", "an external benchmark, not our tasks", X, 200, 1728, 30, GRAY, INK),
                   T("l1", "base", X, 330, 240, 40, WHITE, INK, font="mono"),
                   B("tr1", X + 240, 340, 900, 30, "#1A1C22", 4, "#2A2E36", init={"opacity": 1}),
                   B("b1", X + 240, 340, 900, 30, PINK, 4, init={"opacity": 0, "scaleX": 0.002},
                     style={"transformOrigin": "left center"}),
                   T("n1", "0 / 28", X + 1180, 326, 300, 40, PINK, INK, font="mono", weight=700),
                   T("l2", "adapter", X, 450, 300, 40, WHITE, INK, font="mono"),
                   B("tr2", X + 240, 460, 900, 30, "#1A1C22", 4, "#2A2E36", init={"opacity": 1}),
                   B("b2", X + 240, 460, 321, 30, OK, 4, init={"opacity": 0, "scaleX": 0.002},
                     style={"transformOrigin": "left center"}),
                   T("n2", "10 / 28", X + 1180, 446, 300, 40, OK, INK, font="mono", weight=700),
                   T("an", "still 18 it does not solve", X, 640, 1728, 46, ACCENT, INK, font="hand"),
               ],
               "tweens": [show("g1", 0, 1.5), rise("h", .1), rise("sub", .3), rise("l1", .6),
                          {"id": "b1", "at": .8, "dur": 1.0, "ease": "power2.out",
                           "to": {"opacity": 1, "scaleX": 0.002}},
                          rise("n1", .9), rise("l2", 1.1),
                          {"id": "b2", "at": 1.3, "dur": 1.2, "ease": "power2.out",
                           "to": {"opacity": 1, "scaleX": 1}},
                          rise("n2", 2.0), rise("an", 2.5), drift(4.0, 1.05)]})

# 09 - the honest beat
SCENES.append({"id": "b09", "dur": 3.5, "bg": PAPER, "checkAt": 3.0, "expect": ["real repo", "0/2"],
               "nodes": [
                   B("fld", 0, 0, 1920, 1080, "#EDEAE3", 0, init={"opacity": 1},
                     style={"background": "radial-gradient(ellipse at 30% 20%, #FBFAF6, #EDEAE3 70%)"}),
                   T("lab", "04 / limits", X, 150, 800, 22, MUTEDP, PAPER, font="mono", ls=0.18),
                   T("h", "on a real repo", X, 380, 1728, 44, MUTEDP, PAPER, font="mono"),
                   T("big", "0/2  vs  0/2", X, 440, 1728, 120, INKP, PAPER, weight=700, h=180,
                     lh=150, ls=-0.02),
                   B("rule", X, 700, 1728, 1, "#C9C5BC", 0, init={"opacity": 1}),
                   T("an", "a wash. reported, not hidden.", X, 740, 1728, 56, INKP, PAPER, font="hand"),
               ],
               "tweens": [show("fld", 0, .3), rise("lab", .1), rise("h", .3), rise("big", .6),
                          rise("an", 1.2)]})

# 10 - CTA with a light sweep
SCENES.append({"id": "b10", "dur": 3.5, "bg": INK, "checkAt": 3.0, "expect": ["halo-muse-gate"],
               "nodes": [
                   glow("g1", 400, 300, 1100, 500, ACCENT, 220, "0.20"),
                   T("w", "halo-muse-gate", X, 430, 1728, 120, WHITE, INK, weight=700, ls=-0.03,
                     init={**tilt(30), "opacity": 0}),
                   B("sweep", 96, 430, 240, 170, "transparent", 0,
                     init={"opacity": 0, "x": 0},
                     style={"background": "linear-gradient(90deg, transparent, rgba(255,255,255,0.35), transparent)",
                            "mixBlendMode": "overlay"}),
                   T("u", "github.com/LangerSword/halo-muse-gate", X, 590, 1728, 36, GRAY, INK,
                     font="mono"),
                   T("s", "Halo + Muse Glimmer 30B   Apache-2.0", X, 660, 1728, 30, ACCENT, INK,
                     font="mono"),
               ],
               "tweens": [show("g1", 0, 1.2), pop3d("w", .1, .9),
                          {"id": "sweep", "at": .9, "dur": .05, "ease": "none", "to": {"opacity": .9}},
                          {"id": "sweep", "at": .95, "dur": 1.0, "ease": "power1.inOut",
                           "to": {"x": 1300}},
                          {"id": "sweep", "at": 1.95, "dur": .1, "ease": "none", "to": {"opacity": 0}},
                          rise("u", 1.1), rise("s", 1.4)]})

# The 3D layer, only where it earns its place: a wireframe solid behind the hook, a
# torus behind the loop, an octahedron at the wordmark. Driven by frame number.
THREE_LAYERS = {
    "b01": {"camera": {"pos": [0, 0, 7]},
            "objects": [{"kind": "ico", "size": 1.5, "pos": [2.3, 0.4, -1], "rx": 0.25, "ry": 0.5,
                         "color": "#FF7A45", "opacity": 0.30}]},
    "b05": {"camera": {"pos": [0, 0, 6]},
            "objects": [{"kind": "torus", "r": 1.9, "tube": 0.03, "pos": [0, 0, -1], "rx": 0.6,
                         "ry": 0.4, "color": "#46D39A", "opacity": 0.45}]},
    "b10": {"camera": {"pos": [0, 0, 6], "dz": -0.2},
            "objects": [{"kind": "octa", "size": 1.2, "pos": [-2.6, 0.6, -1], "rx": 0.2, "ry": 0.6,
                         "color": "#FF7A45", "opacity": 0.35}]},
}
for s in SCENES:
    if s["id"] in THREE_LAYERS:
        s["three"] = THREE_LAYERS[s["id"]]

# the reveal guard: every node that starts hidden must be revealed by some tween
for s in SCENES:
    tweened = {t["id"] for t in s["tweens"]}
    for n in s["nodes"]:
        if n.get("init", {}).get("opacity", 1) == 0 and n["id"] not in tweened:
            raise SystemExit(f"{s['id']}: node {n['id']!r} starts hidden and is never revealed")

json.dump({"word": "recovery", "task": "recover from tool faults", "scenes": SCENES},
          open("film/scenes_v2.json", "w"), indent=1)
total = sum(s["dur"] for s in SCENES)
print(f"{len(SCENES)} beats, {total:.1f}s, {sum(round(s['dur'] * 30) for s in SCENES)} frames")
