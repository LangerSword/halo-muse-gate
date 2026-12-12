#!/usr/bin/env python3
"""The "scale that always says 5kg" film, following film/DIRECTION.md.

Cream paper ground, ink, one red accent and one green. Physical objects only: a
bathroom scale with a needle, weights, paper cards, a dial, tick marks. No terminal.

    python3 film/gen_scale.py && cp film/scenes_scale.json film/scenes.json
"""
import json

PAPER, INK, MUTED, RULE = "#F4F2ED", "#1F2328", "#59636E", "#D8D6D1"
CAP_INK = "#1F2328"
BODY, PLATE, GLASS = "#EDEAE3", "#FFFFFF", "#E3DFD6"
RED, GREEN = "#D9432F", "#2E8B57"
X = 96


def T(i, text, x, y, w, size, color, on, font="sans", weight=400, h=None, lh=None,
      align="left", init=None, zi=0, ls=0, style=None):
    n = {"id": i, "k": "text", "x": x, "y": y, "w": w, "h": h or int(size * 1.5),
         "text": text, "size": size, "color": color, "on": on, "font": font,
         "weight": weight, "lh": lh or int(size * 1.4), "align": align, "ls": ls,
         "zi": zi, "init": init if init is not None else {"opacity": 0, "y": 14}}
    if style:
        n["style"] = style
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


def rise(i, at, dur=0.45, ease="power3.out"):
    return {"id": i, "at": at, "dur": dur, "ease": ease, "to": {"opacity": 1, "y": 0}}


def show(i, at, dur=0.25, ease="power2.out"):
    return {"id": i, "at": at, "dur": dur, "ease": ease, "to": {"opacity": 1}}


def drop(i, at, dur=0.5, ease="power2.in", y=0):
    """A physical drop: the object falls into place."""
    return {"id": i, "at": at, "dur": dur, "ease": ease, "to": {"opacity": 1, "y": y}}


def slam(i, at, dur=0.35, deg=0):
    """Needle slam with an overshoot, then settle."""
    return {"id": i, "at": at, "dur": dur, "ease": "power4.out", "to": {"rotation": deg}}


def drift(dur, k=1.03):
    return {"id": "cam", "at": 0, "dur": dur, "ease": "none", "to": {"scale": k}}


def scale_body(prefix="sc", cx=960, cy=760, w=720, h=330):
    """A bathroom scale seen from the front: body, platform, dial window, needle."""
    left, top = cx - w // 2, cy - h // 2
    return [
        B(f"{prefix}_body", left, top, w, h, BODY, 28, "#CFCABF", init={"opacity": 1},
          style={"boxShadow": "0 40px 70px rgba(31,35,40,0.28)"}),
        B(f"{prefix}_plat", left + 40, top + 34, w - 80, h - 68, PLATE, 20, "#E2DED5",
          init={"opacity": 1}),
        B(f"{prefix}_win", cx - 170, top + 96, 340, 140, GLASS, 16, "#CFCABF", init={"opacity": 1}),
        T(f"{prefix}_num", "5.0", cx - 170, top + 108, 340, 92, INK, GLASS, weight=700,
          align="center", h=120, lh=112, init={"opacity": 1, "y": 0}),
        T(f"{prefix}_kg", "kg", cx + 96, top + 196, 60, 30, MUTED, GLASS, font="mono",
          init={"opacity": 1, "y": 0}),
        B(f"{prefix}_needle", cx - 2, top + 150, 4, 66, RED, 2,
          init={"opacity": 1, "rotation": -40, "transformOrigin": "50% 100%"}),
        B(f"{prefix}_pivot", cx - 10, top + 210, 20, 20, INK, 10, init={"opacity": 1}),
    ]


SCENES = []

# 01 - a feather on a scale that says 5kg
SCENES.append({"id": "b01", "dur": 3.0, "bg": PAPER, "checkAt": 2.6, "expect": ["my test passed"],
               "nodes": scale_body() + [
                   SV("feather", 900, 470, 120, 60,
                      '<svg viewBox="0 0 120 60"><path d="M10 50 Q60 5 110 20 Q70 55 10 50Z" '
                      'fill="#59636E" opacity=".85"/><path d="M14 48 Q60 24 104 22" stroke="#F4F2ED" '
                      'stroke-width="2" fill="none"/></svg>', init={"opacity": 0, "y": -140}),
                   T("cap", "my test passed", X, 150, 1728, 64, CAP_INK, PAPER, weight=700,
                     align="center", ls=-0.01),
               ],
               "tweens": [drop("feather", .3, .7, "power2.in"), rise("cap", 1.1), drift(3.0)]})

# 02 - a dumbbell, same number
SCENES.append({"id": "b02", "dur": 3.0, "bg": PAPER, "checkAt": 2.6, "expect": ["every time"],
               "nodes": scale_body() + [
                   B("bb_bar", 830, 500, 260, 16, "#4A4F57", 8, init={"opacity": 0, "y": -140}),
                   B("bb_l", 790, 450, 60, 116, "#2A2E36", 14, init={"opacity": 0, "y": -140}),
                   B("bb_r", 1070, 450, 60, 116, "#2A2E36", 14, init={"opacity": 0, "y": -140}),
                   T("cap", "every time", X, 150, 1728, 64, CAP_INK, PAPER, weight=700,
                     align="center", ls=-0.01),
               ],
               "tweens": [drop("bb_bar", .2, .6), drop("bb_l", .2, .6), drop("bb_r", .2, .6),
                          rise("cap", 1.0), drift(3.0)]})

# 03 - the cat
SCENES.append({"id": "b03", "dur": 3.0, "bg": PAPER, "checkAt": 2.6, "expect": ["always said"],
               "nodes": scale_body() + [
                   SV("cat", 850, 430, 220, 170,
                      '<svg viewBox="0 0 220 170"><g fill="#2A2E36"><path d="M40 150 Q30 70 90 60 '
                      'Q150 50 170 110 Q185 150 160 155 Z"/><path d="M80 60 L70 20 L100 45Z"/>'
                      '<path d="M120 50 L130 12 L150 42Z"/><circle cx="170" cy="120" r="26"/>'
                      '<circle cx="196" cy="108" r="8"/></g><g fill="#F4F2ED">'
                      '<circle cx="170" cy="116" r="3"/><circle cx="182" cy="116" r="3"/></g></svg>',
                      init={"opacity": 0, "y": -120}),
                   T("cap", "it always said the same thing", X, 150, 1728, 64, CAP_INK, PAPER,
                     weight=700, align="center", ls=-0.01),
               ],
               "tweens": [drop("cat", .3, .7), rise("cap", 1.2), drift(3.0)]})

# 04 - the needle is a sticker
SCENES.append({"id": "b04", "dur": 3.5, "bg": PAPER, "checkAt": 3.1, "expect": ["measured nothing"],
               "nodes": [
                   B("win", 660, 300, 600, 460, GLASS, 24, "#CFCABF", init={"opacity": 1},
                     style={"boxShadow": "0 30px 60px rgba(31,35,40,0.25)"}),
                   B("needle", 956, 360, 8, 300, RED, 4,
                     init={"opacity": 1, "rotation": -24, "transformOrigin": "50% 100%"}),
                   B("pivot", 944, 650, 32, 32, INK, 16, init={"opacity": 1}),
                   B("sticker", 900, 470, 120, 70, "#FFF3A3", 6, "#BF8700",
                     init={"opacity": 1, "rotation": -24, "transformOrigin": "50% 100%"}),
                   T("st", "5.0", 900, 486, 120, 34, INK, "#FFF3A3", weight=700, align="center",
                     init={"opacity": 1, "y": 0}),
                   T("cap", "it measured nothing", X, 850, 1728, 64, RED, PAPER, weight=700,
                     align="center"),
                   T("sub", "the needle was a sticker", X, 940, 1728, 34, MUTED, PAPER,
                     align="center"),
               ],
               "tweens": [{"id": "sticker", "at": 1.0, "dur": .6, "ease": "power2.in",
                           "to": {"rotationY": 90, "opacity": 0}},
                          {"id": "st", "at": 1.0, "dur": .6, "ease": "power2.in",
                           "to": {"rotationY": 90, "opacity": 0}},
                          rise("cap", .3), rise("sub", 1.5), drift(3.5)]})

# 05 - the black frame, one line
SCENES.append({"id": "b05", "dur": 3.0, "bg": "#111214", "checkAt": 2.6, "expect": ["cannot fail"],
               "nodes": [
                   T("l1", "a test that", X, 420, 1728, 96, "#F4F2ED", "#111214", font="serif",
                     align="center", h=150, lh=130),
                   T("l2", "cannot fail", X, 540, 1728, 96, "#F4F2ED", "#111214", font="serif",
                     align="center", h=150, lh=130),
               ],
               "tweens": [rise("l1", .2, .6), rise("l2", .8, .6)]})

# 06 - the calibration weight
SCENES.append({"id": "b06", "dur": 3.5, "bg": PAPER, "checkAt": 3.1, "expect": ["forced the failure"],
               "nodes": scale_body() + [
                   B("wt", 860, 400, 200, 120, "#2A2E36", 10, init={"opacity": 0, "y": -420},
                     style={"boxShadow": "0 20px 40px rgba(31,35,40,0.35)"}),
                   T("wtl", "20 kg", 860, 440, 200, 30, "#F4F2ED", "#2A2E36", font="mono",
                     align="center", init={"opacity": 0, "y": -420}),
                   T("cap", "so I forced the failure", X, 150, 1728, 64, CAP_INK, PAPER,
                     weight=700, align="center"),
               ],
               "tweens": [drop("wt", .3, .45, "power2.in", 0), drop("wtl", .3, .45, "power2.in", 0),
                          slam("sc_needle", .75, .3, 62),
                          {"id": "sc_num", "at": .8, "dur": .2, "ease": "power2.out",
                           "to": {"opacity": 1, "scale": 1.12}},
                          rise("cap", 1.3), drift(3.5, 1.02)]})

# 07 - five cards, one jams, it flips
SCENES.append({"id": "b07", "dur": 4.0, "bg": PAPER, "checkAt": 3.6,
               "expect": ["permission denied", "retry"],
               "nodes": [
                   T("lab", "the recovery loop", X, 120, 1728, 30, MUTED, PAPER, font="mono", ls=0.14),
               ] + [
                   B(f"c{i}", X + i * 350, 320, 320, 200, "#FFFFFF", 14, RULE,
                     init={"opacity": 0, "y": 30, "rotationY": 0})
                   for i in range(5)
               ] + [
                   T(f"ct{i}", name, X + i * 350, 350, 320, 26, INK, "#FFFFFF", font="mono",
                     align="center", h=40, lh=36)
                   for i, name in enumerate(("act", "observe", "error", "change", "retry"))
               ] + [
                   T("obs", '{"ok": false, "error": "permission denied"}', X + 700, 560, 760, 28, RED,
                     "#FFFFFF", font="mono"),
                   T("an", "refused write: read it, then retry", X, 700, 1728, 48, INK, PAPER, font="hand"),
                   T("cap", "refused write -> read the error -> retry", X, 850, 1728, 40, MUTED,
                     PAPER, font="mono"),
               ],
               "tweens": [rise("lab", .1)] +
                         [rise(f"c{i}", .3 + i * .15, .4) for i in range(5)] +
                         [show(f"ct{i}", .45 + i * .15) for i in range(5)] +
                         [{"id": "c2", "at": 1.4, "dur": .35, "ease": "power2.out",
                           "to": {"borderColor": RED, "rotationY": 180}},
                          rise("obs", 1.5),
                          {"id": "c2", "at": 2.0, "dur": .01, "ease": "none", "to": {"opacity": .25}},
                          {"id": "c4", "at": 2.1, "dur": .4, "ease": "power2.out",
                           "to": {"opacity": 1, "y": 0, "scale": 1.06}},
                          rise("an", 2.5), rise("cap", 3.0), drift(4.0)]})

# 08 - the dial: 0/42 then 32/42
SCENES.append({"id": "b08", "dur": 4.0, "bg": PAPER, "checkAt": 3.6,               "expect": ["32/42"],
               "nodes": [
                   T("lab", "held-out episodes", X, 110, 1728, 30, MUTED, PAPER, font="mono", ls=0.14),
                   B("dial", 480, 200, 960, 560, PLATE, 280, RULE, init={"opacity": 1},
                     style={"boxShadow": "0 30px 60px rgba(31,35,40,0.18)"}),
                   SV("ticks", 520, 240, 880, 480,
                      '<svg viewBox="0 0 880 480">' +
                      "".join(f'<line x1="{440 + 200 * __import__("math").cos(a):.1f}" '
                              f'y1="{240 + 200 * __import__("math").sin(a):.1f}" '
                              f'x2="{440 + 176 * __import__("math").cos(a):.1f}" '
                              f'y2="{240 + 176 * __import__("math").sin(a):.1f}" '
                              f'stroke="#CFCABF" stroke-width="4" stroke-linecap="round"/>'
                              for a in [3.14159 + 3.14159 * i / 41 for i in range(42)]) +
                      "</svg>"),
                   T("n0", "0/42", 480, 620, 960, 96, INK, PLATE, weight=700, align="center",
                     h=130, lh=120),
                   B("needle", 956, 300, 8, 240, INK, 4,
                     init={"opacity": 1, "rotation": -90, "transformOrigin": "50% 100%"}),
                   B("pivot2", 946, 520, 28, 28, INK, 14, init={"opacity": 1}),
               ] + [
                   B(f"d{i}", 530 + (i % 21) * 40, 800 + (i // 21) * 60, 28, 28, GREEN, 6,
                     init={"opacity": 0, "scale": 0.2})
                   for i in range(32)
               ],
               "tweens": [rise("lab", .1), show("dial", .2, .4), show("ticks", .4, .5),
                          rise("n0", .5), show("needle", .6), show("pivot2", .6),
                          slam("needle", 1.2, 1.0, 130),
                          {"id": "n0", "at": 1.2, "dur": 1.0, "ease": "power2.out",
                           "to": {"opacity": 0}},
                          {"id": "n32", "at": 2.1, "dur": .3, "ease": "power2.out",
                           "to": {"opacity": 1, "y": 0}}] +
                        [{"id": f"d{i}", "at": 1.5 + i * .03, "dur": .25, "ease": "power2.out",
                          "to": {"opacity": 1, "scale": 1}} for i in range(32)],
               "extra_nodes": True})

# 09 - 28 squares, 10 lit
SCENES.append({"id": "b09", "dur": 3.5, "bg": PAPER, "checkAt": 3.1, "expect": ["QuixBugs", "10"],
               "nodes": [
                   T("lab", "QuixBugs, an external benchmark", X, 120, 1728, 30, MUTED, PAPER,
                     font="mono", ls=0.1),
               ] + [
                   B(f"q{i}", X + (i % 14) * 122, 300 + (i // 14) * 122, 96, 96,
                     GREEN if i < 10 else PLATE, 10, RULE, init={"opacity": 0, "scale": 0.8})
                   for i in range(28)
               ] + [
                   T("n", "10 / 28", X, 600, 1728, 88, INK, PAPER, weight=700, h=120, lh=110),
                   T("an", "on programs I did not write", X, 730, 1728, 46, INK, PAPER, font="hand"),
               ],
               "tweens": [rise("lab", .1)] +
                         [{"id": f"q{i}", "at": .3 + i * .035, "dur": .25, "ease": "power2.out",
                           "to": {"opacity": 1, "scale": 1}} for i in range(28)] +
                         [rise("n", 1.3), rise("an", 1.8)]})

# 10 - honest card, then the wordmark
SCENES.append({"id": "b10", "dur": 3.5, "bg": PAPER, "checkAt": 3.1, "expect": ["halo-muse-gate"],
               "nodes": [
                   B("card", 660, 260, 600, 220, PLATE, 16, RULE, init={"opacity": 1},
                     style={"boxShadow": "0 20px 50px rgba(31,35,40,0.18)"}),
                   T("c1", "on a real repo", 700, 300, 520, 30, MUTED, PLATE, font="mono"),
                   T("c2", "a wash: 0/2 vs 0/2", 700, 350, 520, 44, INK, PLATE, weight=700, h=60, lh=56),
                   T("c3", "reported, not hidden", 700, 420, 520, 26, MUTED, PLATE, font="mono"),
                   T("w", "halo-muse-gate", X, 640, 1728, 104, INK, PAPER, weight=700, align="center",
                     ls=-0.03),
                   T("u", "github.com/LangerSword/halo-muse-gate", X, 780, 1728, 30, MUTED, PAPER,
                     font="mono", align="center"),
               ],
               "tweens": [rise("card", .1, .5), rise("c1", .3), rise("c2", .5), rise("c3", .9),
                          rise("w", 1.2, .6), rise("u", 1.7)]})

# the label beats: these scenes carry their caption text through `cap`/`h2`, set here so
# every string in the table above is a real node.
CAPTIONS = {"b01": "my test passed", "b02": "every time", "b03": "it always said the same thing"}
for s in SCENES:
    if s["id"] in CAPTIONS:
        for n in s["nodes"]:
            if n["id"] == "cap":
                n["text"] = CAPTIONS[s["id"]]

# b04's sub line, b06's caption, b07's cap: keep them in step with the table too
for s in SCENES:
    for n in s["nodes"]:
        if s["id"] == "b04" and n["id"] == "sub":
            n["text"] = "the needle was a sticker"
        if s["id"] == "b06" and n["id"] == "cap":
            n["text"] = "so I forced the failure"
        if s["id"] == "b07" and n["id"] == "cap":
            n["text"] = "refused write -> read the error -> retry"

# b08 needs the final figure as a node
for s in SCENES:
    if s["id"] == "b08":
        s["nodes"].append(T("n32", "32/42", 480, 620, 960, 96, GREEN, PLATE, weight=700,
                            align="center", h=130, lh=120, init={"opacity": 0, "y": 14}))
        s.pop("extra_nodes", None)

# Continuous motion: on a mostly flat paper ground a camera zoom alone barely changes
# pixels, so every beat also gets a large, very soft shadow field that drifts. It reads
# as light moving across paper, not as an effect.
for s in SCENES:
    s["nodes"].append(B(f"breath{s['id']}", -260, -260, 2440, 1600, "transparent", 0,
                        init={"opacity": 1, "x": 0, "y": 0}, zi=-1,
                        style={"background": "radial-gradient(closest-side, rgba(31,35,40,0.10), rgba(31,35,40,0) 70%)"}))
    s["tweens"].append({"id": f"breath{s['id']}", "at": 0, "dur": s["dur"], "ease": "none",
                        "to": {"x": 220, "y": 120}})
    for t in s["tweens"]:
        if t["id"] == "cam":
            t["to"]["scale"] = 1.08
    if not any(t["id"] == "cam" for t in s["tweens"]):
        s["tweens"].append(drift(s["dur"], 1.08))

# the reveal guard
for s in SCENES:
    tweened = {t["id"] for t in s["tweens"]}
    for n in s["nodes"]:
        if n.get("init", {}).get("opacity", 1) == 0 and n["id"] not in tweened:
            raise SystemExit(f"{s['id']}: node {n['id']!r} starts hidden and is never revealed")

json.dump({"word": "recovery", "task": "recover from tool faults", "scenes": SCENES},
          open("film/scenes_scale.json", "w"), indent=1)
total = sum(s["dur"] for s in SCENES)
print(f"{len(SCENES)} beats, {total:.1f}s, {sum(round(s['dur'] * 30) for s in SCENES)} frames")
