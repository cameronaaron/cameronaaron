#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["fonttools>=4.50", "numpy>=2", "uharfbuzz>=0.40"]
# ///
"""Draws every image in assets/ from merged.json. Run: uv run scripts/build.py"""

import datetime
import io
import json
import math
import pathlib
import re
import urllib.request

import numpy as np
import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

import sculpture

ROOT = pathlib.Path(__file__).resolve().parent.parent
FONTS = ROOT / ".fonts"
ASSETS = ROOT / "assets"
UPSTREAM = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
SOURCES = {
    "Newsreader.ttf": "newsreader/Newsreader%5Bopsz,wght%5D.ttf",
    "Newsreader-Italic.ttf": "newsreader/Newsreader-Italic%5Bopsz,wght%5D.ttf",
    "AtkinsonHyperlegibleNext.ttf": "atkinsonhyperlegiblenext/AtkinsonHyperlegibleNext%5Bwght%5D.ttf",
}

PAPER, SURFACE, INK, SLATE = "#f4f5f7", "#ffffff", "#0f1b33", "#4e5a72"
BLUE, HIVIS, GREEN, MIST = "#2147d9", "#d8f24b", "#0b7a52", "#c3cbdb"
MONITOR = "#0a1224"

SKY = "#8ea4ff"
FLAME = "#e2401b"


class Face:
    def __init__(self, file, **axes):
        path = FONTS / file
        if not path.exists():
            FONTS.mkdir(exist_ok=True)
            urllib.request.urlretrieve(UPSTREAM + SOURCES[file], path)
        font = TTFont(path)
        pinned = {a.axisTag: axes.get(a.axisTag, a.defaultValue) for a in font["fvar"].axes}
        self.font = instancer.instantiateVariableFont(font, pinned)
        blob = io.BytesIO()
        self.font.save(blob)
        self.shaper = hb.Font(hb.Face(blob.getvalue()))
        self.glyphs = self.font.getGlyphSet()
        self.order = self.font.getGlyphOrder()
        self.em = self.font["head"].unitsPerEm

    def shape(self, text, size, tracking=0.0):
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(self.shaper, buffer, {"kern": True, "liga": tracking == 0})
        scale, x, placed = size / self.em, 0.0, []
        for info, pos in zip(buffer.glyph_infos, buffer.glyph_positions):
            placed.append((self.order[info.codepoint], x + pos.x_offset * scale))
            x += pos.x_advance * scale + tracking * size
        return placed, x - tracking * size if placed else 0.0

    def width(self, text, size, tracking=0.0):
        return self.shape(text, size, tracking)[1]

    def draw(self, text, x, y, size, fill, tracking=0.0, anchor="start"):
        placed, width = self.shape(text, size, tracking)
        x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
        scale = size / self.em
        pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.1f}".removesuffix(".0"))
        for name, offset in placed:
            self.glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x + offset, y)))
        return f'<path fill="{fill}" d="{pen.getCommands()}"/>'

    def stamp(self, text, x, y, size, fill, shared):
        """Like draw, but each glyph outline is stored once in shared and reused."""
        placed, _ = self.shape(text, size)
        uses = ""
        for name, offset in placed:
            if (self, name) not in shared:
                pen = SVGPathPen(self.glyphs, ntos=lambda v: str(round(v)))
                self.glyphs[name].draw(pen)
                shared[self, name] = (f"g{len(shared)}", pen.getCommands())
            key, outline = shared[self, name]
            if outline:
                uses += f'<use href="#{key}" x="{round(offset * self.em / size)}"/>'
        scale = f"{size / self.em:.5f}"
        return f'<g fill="{fill}" transform="translate({n(x)} {n(y)}) scale({scale} -{scale})">{uses}</g>'


SERIF = Face("Newsreader.ttf", wght=400)
ITALIC = Face("Newsreader-Italic.ttf", wght=400)
SANS = Face("AtkinsonHyperlegibleNext.ttf", wght=450)
SEMI = Face("AtkinsonHyperlegibleNext.ttf", wght=600)
BOLD = Face("AtkinsonHyperlegibleNext.ttf", wght=700)

STILL = ("<style>.still{display:none}.sway{animation:sway 7s ease-in-out infinite}"
         "@keyframes sway{50%{transform:rotate(var(--to))}}"
         "@media (prefers-reduced-motion:reduce){.moving{display:none}.still{display:inline}.sway{animation:none}}</style>")

FROZEN = "<style>.moving{display:none}</style>"


def n(value):
    return f"{value:.2f}".rstrip("0").rstrip(".")


def svg(width, height, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" '
            f'height="{height}" role="img"><title>{title}</title>{STILL}{body}</svg>\n')


def rect(x, y, w, h, fill, r=0, extra=""):
    return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{n(r)}" fill="{fill}"{extra}/>'


def load():
    data = json.loads((ROOT / "scripts" / "merged.json").read_text())
    rows = data["pullRequests"]
    return data, rows, len({r["project"] for r in rows})


def beat(x, width, base, height):
    at = lambda f, dy: (x + width * f, base + dy)
    return [at(0, 0), at(.12, 0), at(.2, -5), at(.28, 0), at(.38, 0), at(.42, height * .1), at(.5, -height),
            at(.58, height * .26), at(.64, 0), at(.72, 0), at(.79, -8), at(.86, -8), at(.93, 0), at(1, 0)]


def monitor(rows, x, width, base, tallest, panel, readout_y, readout_size):
    """The trace: one beat per merged pull request, one second per beat, height by log of lines changed."""
    step, loop = width / len(rows), len(rows)
    most = max(r["additions"] + r["deletions"] for r in rows)
    points = []
    for i, row in enumerate(rows):
        lines = row["additions"] + row["deletions"]
        height = 20 + (tallest - 20) * math.log1p(lines) / math.log1p(most)
        points += beat(x + i * step, step, base, height)
    trace = "M" + "L".join(f"{n(px)} {n(py)}" for px, py in points)
    top, tall = base - tallest - 14, tallest * 1.26 + 40
    times = ";".join(f"{(px - x) / width:.5f}" for px, _ in points)
    xs = ";".join(n(px) for px, _ in points)
    ys = ";".join(n(py) for _, py in points)
    clock = f'dur="{loop}s" repeatCount="indefinite"'
    tail, gap = 330 / (2 * width), 46 / (2 * width)
    out = [
        f'<defs><clipPath id="screen"><rect x="{n(x - 4)}" y="{n(top)}" width="{n(width + 8)}" height="{n(tall)}"/></clipPath>'
        f'<linearGradient id="fade"><stop offset="0" stop-color="{panel}" stop-opacity=".62"/>'
        f'<stop offset="{.5 - tail:.4f}" stop-color="{panel}" stop-opacity=".62"/>'
        f'<stop offset=".5" stop-color="{panel}" stop-opacity="0"/>'
        f'<stop offset=".5" stop-color="{panel}"/><stop offset="{.5 + gap * .6:.4f}" stop-color="{panel}"/>'
        f'<stop offset="{.5 + gap * 1.6:.4f}" stop-color="{panel}" stop-opacity=".62"/>'
        f'<stop offset="1" stop-color="{panel}" stop-opacity=".62"/></linearGradient></defs>',
        f'<g clip-path="url(#screen)"><path d="{trace}" fill="none" stroke="{HIVIS}" stroke-width="3" '
        f'stroke-linejoin="round" stroke-linecap="round"/>',
        f'<g class="moving"><rect x="{n(x - width)}" y="{n(top)}" width="{n(2 * width)}" height="{n(tall)}" fill="url(#fade)">'
        f'<animateTransform attributeName="transform" type="translate" from="0 0" to="{n(width)} 0" {clock}/></rect></g></g>',
        f'<g class="moving"><g fill="{HIVIS}">'
        + "".join(f'<circle cx="{n(points[-1][0])}" cy="{n(base)}" r="{r}" opacity="{o}">'
                  f'<animate attributeName="cx" values="{xs}" keyTimes="{times}" {clock}/>'
                  f'<animate attributeName="cy" values="{ys}" keyTimes="{times}" {clock}/></circle>'
                  for r, o in ((13, .22), (6, 1)))
        + "</g></g>",
    ]
    shared, readouts, latest = {}, [], ""
    for i, row in enumerate(rows):
        day = datetime.date.fromisoformat(row["merged"])
        name = f'{row["repository"].split("/")[1]} #{row["number"]}'
        size = readout_size
        while SEMI.width(name, size) > width * .52:
            size -= 1
        cursor = x + SEMI.width(name, size) + size
        line = SEMI.stamp(name, x, readout_y, size, PAPER, shared)
        for text, fill in ((f'+{row["additions"]:,}', HIVIS), (f'−{row["deletions"]:,}', "#ff9c94"),
                           (f"{day:%b} {day.day}, {day.year}", MIST)):
            line += SANS.stamp(text, cursor, readout_y, size, fill, shared)
            cursor += SANS.width(text, size) + size * .7
        start, end = i / loop, (i + 1) / loop
        last = i == len(rows) - 1
        values, keys = (("0;1", f"0;{start:.5f}") if last else
                        ("1;0", f"0;{end:.5f}") if i == 0 else ("0;1;0", f"0;{start:.5f};{end:.5f}"))
        readouts.append(f'<g class="readout" opacity="{int(last)}">{line}<animate attributeName="opacity" '
                        f'calcMode="discrete" values="{values}" keyTimes="{keys}" {clock}/></g>')
        latest = line
    outlines = "".join(f'<path id="{key}" d="{d}"/>' for key, d in shared.values() if d)
    out.append(f'<defs>{outlines}</defs><g class="moving">{"".join(readouts)}</g><g class="still">{latest}</g>')
    return "".join(out)


LINES = {"heart": "is trained to restart hearts.", "helix": "made a genome tool 92× faster.",
         "brain": "studied how minds wander.", "rocket": "did space medicine at SpaceX.",
         "lock": "locks down browsers and phones."}
CAPTION = "Every heartbeat is a pull request merged into someone else’s project."


def night(w, h, x, y, reach, r):
    return (f'<defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="#101d3a"/><stop offset="1" stop-color="#070d1b"/></linearGradient>'
            f'<radialGradient id="aura" gradientUnits="userSpaceOnUse" cx="{x}" cy="{y}" r="{reach}"><stop stop-color="{BLUE}" stop-opacity=".62"/>'
            f'<stop offset=".5" stop-color="{BLUE}" stop-opacity=".2"/><stop offset="1" stop-color="{BLUE}" stop-opacity="0"/></radialGradient></defs>'
            + rect(0, 0, w, h, "url(#sky)", r) + rect(0, 0, w, h, "url(#aura)", r))


def lights(count, x, y, radius, loop):
    """The sculpture: three colours of light, each one path whose points move between keyframes."""
    times, frames, _ = sculpture.flight(count, loop)
    keys = ";".join(f"{t:.4f}".rstrip("0").rstrip(".") for t in times)
    out = ""
    for k, (color, width) in enumerate(((HIVIS, 4.3), (PAPER, 3.5), (SKY, 3.9))):
        spots = [np.rint(f[k::3] * radius).astype(int) for f in frames]
        shapes = ["".join(f"M{a} {b}h.1" for a, b in f) for f in spots]
        look = f'fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round"'
        out += (f'<path class="moving" {look} d="{shapes[0]}"><animate attributeName="d" dur="{loop}s" repeatCount="indefinite" '
                f'keyTimes="{keys}" values="{";".join(shapes)}"/></path><path class="still" {look} d="{shapes[0]}"/>')
    return (f'<g transform="translate({x} {y})"><g>{out}<animateTransform attributeName="transform" type="scale" dur="1s" '
            'repeatCount="indefinite" values="1;1;1.045;1;1" keyTimes="0;.44;.54;.8;1"/></g></g>')


def sentences(x, y, size, loop):
    scene, out = loop / len(LINES), []
    for i, (name, text) in enumerate(LINES.items()):
        start, end = i * scene, (i + 1) * scene
        away, back = sculpture.FLOW * .72, sculpture.FLOW * .42
        marks = [(0, 1), (end - away, 1), (end - away + .35, 0), (loop - back, 0), (loop, 1)] if i == 0 else \
                [(0, 0), (start - back, 0), (start, 1), (end - away, 1), (end - away + .35, 0), (loop, 0)]
        values, keys = ";".join(str(v) for _, v in marks), ";".join(f"{t / loop:.5f}" for t, _ in marks)
        out.append(f'<g opacity="{int(i == 0)}">{SERIF.draw(text, x, y, size, HIVIS, -.02)}<animate attributeName="opacity" '
                   f'values="{values}" keyTimes="{keys}" dur="{loop}s" repeatCount="indefinite"/></g>')
    return f'<g class="moving">{"".join(out)}</g><g class="still">{SERIF.draw(LINES["heart"], x, y, size, HIVIS, -.02)}</g>'


def status(x, y, size):
    spot = f'cx="{x + 7}" cy="{n(y - size * .33)}"'
    return (f'<circle {spot} r="6" fill="{HIVIS}"/><g class="moving"><circle {spot} r="6" fill="none" stroke="{HIVIS}" stroke-width="2">'
            '<animate attributeName="r" values="6;17" dur="2s" repeatCount="indefinite"/>'
            '<animate attributeName="opacity" values=".8;0" dur="2s" repeatCount="indefinite"/></circle></g>'
            + SANS.draw("Open to work in Los Angeles", x + 28, y, size, MIST))


def vital(x, y, figure, caption, size):
    return SERIF.draw(figure, x, y, size, PAPER, -.03) + SANS.draw(caption, x, y + 30, 20, MIST)


def hero_wide(rows, projects):
    w, h, size, tight = 1280, 830, 178, -.035
    return svg(w, h, "Cameron Aaron", "".join([
        night(w, h, 968, 300, 470, 32), lights(1140, 968, 296, 222, len(rows)), status(60, 84, 22),
        SERIF.draw("Cameron", 50, 270, size, PAPER, tight), SERIF.draw("Aaron", 50, 424, size, PAPER, tight),
        sentences(58, 508, 50, len(rows)),
        rect(28, 566, w - 56, 236, "#050a16", 22, ' fill-opacity=".72"'), SANS.draw(CAPTION, 60, 610, 22, MIST),
        monitor(rows, 60, 948, 724, 84, "#080e1c", 782, 22), rect(1040, 594, 1.5, 180, "#33415f"),
        vital(1072, 646, str(len(rows)), "merged", 62), vital(1072, 748, str(projects), "projects", 62)]))


def hero_tall(rows, projects):
    w, h, size, tight = 640, 1180, 160, -.035
    return svg(w, h, "Cameron Aaron", "".join([
        night(w, h, 320, 660, 420, 28), status(40, 72, 26),
        SERIF.draw("Cameron", 32, 220, size, PAPER, tight), SERIF.draw("Aaron", 32, 358, size, PAPER, tight),
        sentences(40, 432, 45, len(rows)), lights(840, 320, 676, 196, len(rows)),
        rect(20, 906, w - 40, 254, "#050a16", 20, ' fill-opacity=".72"'),
        SANS.draw("Every heartbeat is a pull request", 44, 948, 25, MIST), SANS.draw("merged into someone else’s project.", 44, 980, 25, MIST),
        monitor(rows, 44, 552, 1084, 74, "#080e1c", 1138, 23)]))


BEFORE, AFTER = 31.966, 0.347


def race(wide, still=False):
    w, h = (1280, 420) if wide else (640, 560)
    pad, big, small = (56, 62, 23) if wide else (40, 48, 25)
    span = w - 2 * pad
    hold, loop = 1.0, 36.0
    at = lambda s: f"{(hold + s) / loop:.5f}"
    spin = f'dur="{n(loop)}s" repeatCount="indefinite"'
    note = "The bars are drawn to scale." if still else "The bars run in real time."
    factor = f"{BEFORE / AFTER:.0f}×"
    length = SERIF.width(factor, big * 1.5, -.03)

    def lane(y, name, seconds, fill, tall):
        full = span * seconds / BEFORE
        label = f"{seconds:.2f} s"
        return (SEMI.draw(name, pad, y - 14, small, PAPER) + SANS.draw(label, w - pad, y - 14, small, MIST, anchor="end")
                + rect(pad, y, span, tall, "#1b2946", 5)
                + rect(pad, y, full, tall, fill, 5, ' class="still"')
                + f'<rect class="moving" x="{pad}" y="{y}" width="{n(full)}" height="{tall}" rx="5" fill="{fill}">'
                f'<animate attributeName="width" values="0;0;{n(full)};{n(full)}" '
                f'keyTimes="0;{at(0)};{at(seconds)};1" {spin}/></rect>')

    body = [rect(0, 0, w, h, INK, 28)]
    if wide:
        body += [SERIF.draw("The same file, read twice.", pad, 96, big, PAPER, -.03),
                 SANS.draw(f"STITCH reading an 80,000-site reference panel. {note}", pad, 142, small, MIST),
                 rect(w - pad - length - 40, 44, length + 40, 106, HIVIS, 14),
                 SERIF.draw(factor, w - pad - 20 - length, 126, big * 1.5, INK, -.03)]
        lanes = (218, 324)
    else:
        body += [SERIF.draw("The same file,", pad, 82, big, PAPER, -.03), SERIF.draw("read twice.", pad, 132, big, PAPER, -.03),
                 rect(w - pad - length - 28, 48, length + 28, 88, HIVIS, 12),
                 SERIF.draw(factor, w - pad - 14 - length, 116, big * 1.5, INK, -.03),
                 SANS.draw("STITCH reading an 80,000-site reference", pad, 188, small, MIST),
                 SANS.draw(f"panel. {note}", pad, 222, small, MIST)]
        lanes = (320, 450)
    body += [lane(lanes[0], "Before my pull request", BEFORE, "#7f8cab", 44), lane(lanes[1], "After", AFTER, HIVIS, 44)]
    return svg(w, h, "STITCH before and after", "".join(body))


def arrow(x, y, color):
    return (f'<circle cx="{x}" cy="{y}" r="27" fill="none" stroke="{color}" stroke-width="1.5"/>'
            f'<path d="M{x - 8} {y + 8}L{x + 8} {y - 8}M{x - 5} {y - 8}H{x + 8}V{y + 5}" fill="none" stroke="{color}" stroke-width="2.4"/>')


def card(ground, text, eyebrow_fill, rule, top, art, eyebrow, title, action):
    w, h = 640, 560
    stage = f'<g transform="translate(320 244) scale(.8) translate(-320 -285)">{art}</g>'
    return svg(w, h, title, "".join([
        rect(0, 0, w, h, ground, 32), stage, SEMI.draw(top, 40, 62, 23, text), arrow(575, 56, text),
        SEMI.draw(eyebrow, 40, 430, 23, eyebrow_fill), SERIF.draw(title, 40, 480, 50, text, -.03),
        rect(40, 502, 560, 1.5, rule), SEMI.draw(action, 40, 537, 23, text)]))


def tilt(rest, to, inner):
    return f'<g transform="rotate({rest})"><g class="sway" style="--to:{to - rest}deg">{inner}</g></g>'


def film_card():
    paper = lambda fill: f'<rect x="-140" y="-165" width="280" height="330" rx="9" fill="{fill}"/>'
    sheet = lambda dx, fill, rest, to: f'<g transform="translate({dx} 0)">{tilt(rest, to, paper(fill))}</g>'
    words = (BOLD.draw("SEE THE", 0, -42, 58, INK, -.04, "middle") + ITALIC.draw("whole", 0, 20, 72, INK, -.03, "middle")
             + BOLD.draw("PERSON.", 0, 84, 58, INK, -.04, "middle"))
    art = ('<g transform="translate(320 285) scale(.96)">' + sheet(-54, BLUE, -16, -23) + sheet(54, HIVIS, 13, 21)
           + tilt(-4, 0, paper(PAPER) + words) + "</g>")
    return card(INK, PAPER, HIVIS, "#46516a", "Education and storytelling", art,
                "A five-part educational video series", "Bridging Transitions", "Explore the capstone")


def play_card():
    loop = lambda rx, ry: f"M{rx} 0A{rx} {ry} 0 1 1 {-rx} 0A{rx} {ry} 0 1 1 {rx} 0Z"
    ring = lambda rx, ry, dash: f'<path d="{loop(rx, ry)}" fill="none" stroke="{INK}" stroke-opacity=".6" stroke-width="2"{dash}/>'
    dot = lambda rx, ry, r, fill, seconds: (
        f'<circle class="still" cx="{rx}" r="{r}" fill="{fill}"/><circle class="moving" r="{r}" fill="{fill}">'
        f'<animateMotion path="{loop(rx, ry)}" dur="{seconds}s" repeatCount="indefinite"/></circle>')
    art = ('<g transform="translate(320 285)">'
           + tilt(-28, -8, ring(238, 112, "") + dot(238, 112, 12, INK, 9))
           + tilt(24, 46, ring(220, 120, ' stroke-dasharray="7 7"') + dot(220, 120, 9, BLUE, 13))
           + SERIF.draw("what", 0, -4, 124, INK, -.05, "middle") + ITALIC.draw("if?", 0, 88, 124, INK, -.05, "middle") + "</g>")
    return card(HIVIS, INK, INK, "#8fa03a", "Research you can touch", art,
                "Interactive companions to the research", "Follow your curiosity.", "Enter the playground")


def helix():
    """A double helix seen side on: each rung's ends swing on a cosine, nearer ends drawn larger."""
    rungs, reach, frames, clock = 13, 74, 24, 'dur="9s" repeatCount="indefinite"'
    still, moving = [], []
    for i in range(rungs):
        y = -168 + i * 28
        turn = [2 * math.pi * f / frames + i * .52 for f in range(frames + 1)]
        ends = [([reach * math.cos(a + side) for a in turn], [7.5 + 3.5 * math.sin(a + side) for a in turn], fill)
                for side, fill in ((0, HIVIS), (math.pi, PAPER))]
        track = lambda name, seen: f'<animate attributeName="{name}" values="{";".join(n(v) for v in seen)}" {clock}/>'
        for out, live in ((still, False), (moving, True)):
            (a, _, _), (b, _, _) = ends
            out.append(f'<line x1="{n(a[0])}" x2="{n(b[0])}" y1="{y}" y2="{y}" stroke="{MIST}" stroke-opacity=".55" stroke-width="3">'
                       + (track("x1", a) + track("x2", b) if live else "") + "</line>")
            for xs, radii, fill in ends:
                out.append(f'<circle cx="{n(xs[0])}" cy="{y}" r="{n(radii[0])}" fill="{fill}">'
                           + (track("cx", xs) + track("r", radii) if live else "") + "</circle>")
    return f'<g class="moving">{"".join(moving)}</g><g class="still">{"".join(still)}</g>'


def mirror_card():
    art = ('<defs><clipPath id="glass"><ellipse rx="128" ry="176"/></clipPath></defs><g transform="translate(320 288) scale(.92)">'
           f'<ellipse rx="146" ry="194" fill="none" stroke="{PAPER}" stroke-width="3"/><ellipse rx="128" ry="176" fill="#16309c"/>'
           f'<g clip-path="url(#glass)"><g transform="rotate(14)">{helix()}</g>'
           f'<path d="M-150 -40L-20 -190H30L-150 20Z" fill="{PAPER}" opacity=".1"/></g></g>')
    return card(BLUE, PAPER, HIVIS, "#6d86e8", "Your genome, not your face", art,
                "2021 Bridget Baird Award", "Genetic Reflexions", "Look into the mirror")


def eyes(gap, wide, tall, delay):
    clock = f'dur="6s" begin="-{delay}s" repeatCount="indefinite"'
    lens = f'M{-wide} 0Q0 {-tall * 2} {wide} 0Q0 {tall * 2} {-wide} 0Z'

    def pair(live):
        blink = (f'<animateTransform attributeName="transform" type="scale" values="1 1;1 1;1 .06;1 1;1 1" '
                 f'keyTimes="0;.44;.46;.485;1" {clock}/>') if live else ""
        look = (f'<animateTransform attributeName="transform" type="translate" values="0 0;0 0;{n(wide * .32)} 0;{n(wide * .32)} 0;{n(-wide * .32)} 0;'
                f'{n(-wide * .32)} 0;0 0" keyTimes="0;.12;.15;.4;.52;.8;1" {clock}/>') if live else ""
        return "".join(f'<g transform="translate({x} 0)"><g><path d="{lens}" fill="{HIVIS}"/>'
                       f'<g><ellipse rx="{n(wide * .2)}" ry="{n(tall * .86)}" fill="{INK}"/>{look}</g>{blink}</g></g>' for x in (-gap, gap))
    return f'<g class="moving">{pair(True)}</g><g class="still">{pair(False)}</g>'


def cat_card():
    head = "M-128 -60L-116 -168Q-112 -182 -99 -173L-46 -128Q0 -140 46 -128L99 -173Q112 -182 116 -168L128 -60Q150 100 0 108Q-150 100 -128 -60Z"
    whiskers = "".join(f'<path d="M{side * 70} {44 + i * 14}L{side * 168} {34 + i * 24}" stroke="{SLATE}" stroke-width="2.5"/>'
                       for side in (-1, 1) for i in range(2))
    art = ('<g transform="translate(236 316)">'
           f'<path d="{head}" fill="{PAPER}"/><path d="M-98 -142L-92 -92L-64 -114ZM98 -142L92 -92L64 -114Z" fill="#f2b8b5"/>'
           f'{whiskers}<g transform="translate(0 -14)">{eyes(56, 36, 24, 0)}</g>'
           f'<path d="M-11 38H11L0 50Z" fill="#e58f8a"/><path d="M0 50V60M0 60Q-14 76 -28 64M0 60Q14 76 28 64" fill="none" stroke="{INK}" stroke-width="3" stroke-linecap="round"/></g>'
           '<g transform="translate(486 214)"><path transform="scale(.62)" d="' + head + f'" fill="#0a1224"/><g transform="translate(0 -8)">{eyes(35, 23, 15, 2.6)}</g></g>')
    return card(INK, PAPER, HIVIS, "#46516a", "You’re a cat, home alone", art,
                "A multiplayer 3D physics game", "It Was The Dog", "Blame the dog")


def ticks(name, marks, seconds, begin=0):
    values, keys = ";".join(str(v) for _, v in marks), ";".join(n4(t) for t, _ in marks)
    return f'<animate attributeName="{name}" values="{values}" keyTimes="{keys}" dur="{seconds}s" begin="{begin}s" repeatCount="indefinite"/>'


def n4(value):
    return f"{value:.4f}".rstrip("0").rstrip(".")


def both(moving, still):
    return f'<g class="moving">{moving}</g><g class="still">{still}</g>'


def shield_card():
    window = (f'<rect x="-205" y="-150" width="410" height="300" rx="20" fill="#16309c" stroke="{PAPER}" stroke-width="3"/>'
              f'<path d="M-205 -98H205" stroke="{PAPER}" stroke-width="3"/>'
              + "".join(f'<circle cx="{x}" cy="-124" r="7" fill="{PAPER}"/>' for x in (-178, -154, -130)))
    shield = "M0 -84C26 -64 54 -56 82 -54C84 22 56 72 0 104C-56 72 -84 22 -82 -54C-54 -56 -26 -64 0 -84Z"
    sparks, rest = "", ""
    for i in range(14):
        a = i * 2.399
        away, hit, off = [(rad * math.cos(turn) * 1.22, 4 + rad * math.sin(turn) * .74) for rad, turn in ((300, a), (112, a), (190, a + .55))]
        start = (i * .37) % 1
        path = lambda k: ((0, n(away[k])), (.45, n(hit[k])), (.8, n(off[k])), (1, n(off[k])))
        sparks += (f'<circle r="7" fill="{PAPER}" cx="{n(hit[0])}" cy="{n(hit[1])}">' + ticks("cx", path(0), 3.6, -start * 3.6) + ticks("cy", path(1), 3.6, -start * 3.6)
                   + ticks("opacity", ((0, 0), (.12, 1), (.45, 1), (.8, 0), (1, 0)), 3.6, -start * 3.6)
                   + f'</circle><circle cx="{n(hit[0])}" cy="{n(hit[1])}" r="4" fill="none" stroke="{HIVIS}" stroke-width="3" opacity="0">'
                   + ticks("r", ((0, 4), (.45, 4), (.62, 26), (1, 26)), 3.6, -start * 3.6)
                   + ticks("opacity", ((0, 0), (.449, 0), (.45, 1), (.62, 0), (1, 0)), 3.6, -start * 3.6) + "</circle>")
        rest += f'<circle r="7" fill="{PAPER}" cx="{n(off[0])}" cy="{n(off[1])}"/>'
    art = (f'<g transform="translate(320 285)">{window}<path d="{shield}" fill="{HIVIS}"/>'
           f'<path d="M-30 12L-8 36L34 -18" fill="none" stroke="{INK}" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>{both(sparks, rest)}</g>')
    return card(BLUE, PAPER, HIVIS, "#6d86e8", "Early test build", art, "A hardened Chromium browser for macOS", "Tantalum", "See how it’s built")


def steps_card():
    count, out, rest = 17, "", ""
    for i in range(count):
        t = i / (count - 1)
        x, y = -275 + 550 * t, 78 * math.sin(t * 5.6 + .5) - 10
        lean = math.degrees(math.atan2(78 * 5.6 * math.cos(t * 5.6 + .5), 550)) + 90
        side = 17 if i % 2 else -17
        foot = (f'<g transform="translate({n(x)} {n(y)}) rotate({n(lean)}) translate({side} 0)"><ellipse cy="-9" rx="10.5" ry="17" fill="{HIVIS}"/>'
                f'<ellipse cy="19" rx="7.5" ry="9" fill="{HIVIS}"/></g>')
        at = .02 + t * .5
        out += (f'<g opacity="{n(.15 + .85 * t)}">{foot}' + ticks("opacity", ((0, .07), (at, .07), (at + .012, 1), (min(at + .42, .985), .07), (1, .07)), 9) + "</g>")
        rest += f'<g opacity="{n(.15 + .85 * t)}">{foot}</g>'
    room = "".join(f'<path d="M{x} -165L{x * 1.75:.0f} 185" stroke="{SKY}" stroke-opacity=".22" stroke-width="2"/>' for x in range(-180, 181, 60)) + \
           "".join(f'<path d="M{-180 - k * 45 * (k + 1) / 5:.0f} {y}H{180 + k * 45 * (k + 1) / 5:.0f}" stroke="{SKY}" stroke-opacity=".22" stroke-width="2"/>'
                   for k, y in enumerate((-165, -115, -40, 60, 185))) 
    return card(INK, PAPER, HIVIS, "#46516a", "It never keeps a camera frame", f'<g transform="translate(320 285)">{room}{both(out, rest)}</g>',
                "An offline gallery installation", "The Room Remembers You", "Walk in")


def cipher_card():
    rng, word, pitch, size = np.random.default_rng(3), "hello", 104, 150
    noise = "0123456789abcdef#%&@$?"
    shared, field = {}, ""
    for row in range(7):
        line = " ".join("".join(rng.choice(list("0123456789abcdef"), 2)) for _ in range(12))
        text = SANS.stamp(line, -270, -158 + row * 56, 33, SKY, shared)
        field += f'<g opacity=".26">{text}<g class="moving">{ticks("opacity", ((0, .26), (.5, .1), (1, .26)), 3 + row % 3, -row)}</g></g>'
    moving, still = "", ""
    for i, letter in enumerate(word):
        x = (i - 2) * pitch
        place = lambda ch, fill: BOLD.draw(ch, x, 52, size, fill, 0, "middle") if ch != letter else SERIF.draw(ch, x, 52, size * 1.12, fill, 0, "middle")
        done, loop, hops = 1.6 + i * .45, 8.0, 9
        for k in range(hops):
            a, b = done * k / hops / loop, done * (k + 1) / hops / loop
            marks = ((0, 1), (b, 0), (1, 0)) if k == 0 else ((0, 0), (a, 1), (b, 0), (1, 0))
            moving += f'<g opacity="0">{place(str(rng.choice(list(noise))), HIVIS)}{ticks("opacity", marks, loop).replace("<animate ", chr(60) + "animate calcMode=" + chr(34) + "discrete" + chr(34) + " ")}</g>'
        moving += f'<g>{place(letter, PAPER)}{ticks("opacity", ((0, 0), (done / loop, 1), (.97, 1), (1, 0)), loop).replace("<animate ", chr(60) + "animate calcMode=" + chr(34) + "discrete" + chr(34) + " ")}</g>'
        still += place(letter, PAPER)
    glyphs = "".join(f'<path id="{key}" d="{d}"/>' for key, d in shared.values() if d)
    veil = rect(-300, -92, 600, 178, INK, 26, ' fill-opacity=".94"')
    return card(INK, PAPER, HIVIS, "#46516a", "Unaudited research code", f'<defs>{glyphs}</defs><g transform="translate(320 285)">{field}{veil}{both(moving, still)}</g>',
                "Post-quantum messaging in Rust", "novachannel", "Read the cryptography")


def fire_card():
    ridges = ""
    for k in range(6):
        size, points = 62 + k * 34, []
        for d in range(0, 360, 12):
            a = math.radians(d)
            wobble = 1 + .13 * math.sin(3 * a + k * .35) + .07 * math.sin(5 * a - k * .5)
            points.append((size * wobble * math.cos(a) * 1.3 - 70, size * wobble * math.sin(a) * .62 + 6))
        ridges += '<path d="M' + "L".join(f"{x:.0f} {y:.0f}" for x, y in points) + f'Z" fill="none" stroke="{INK}" stroke-opacity=".28" stroke-width="2.4" stroke-linejoin="round"/>'
    house = (f'<g transform="translate(-70 22)"><circle r="42" fill="{INK}"/><path d="M-21 0L0 -20L21 0M-14 -5V17H14V-5" fill="none" stroke="{HIVIS}" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"/></g>')
    rings = "".join(f'<circle cx="-70" cy="22" r="42" fill="none" stroke="{INK}" stroke-width="4" opacity="0">' + ticks("r", ((0, 42), (1, 250)), 4, -i * 1.33)
                    + ticks("opacity", ((0, .7), (1, 0)), 4, -i * 1.33) + "</circle>" for i in range(3))
    flame = "M0 -46C10 -24 34 -14 30 14C28 36 12 44 0 44C-14 44 -30 34 -30 12C-30 -4 -18 -8 -14 -22C-8 -14 -4 -16 0 -46Z"
    core = "M0 -4C6 8 15 12 13 26C12 36 6 40 0 40C-7 40 -13 36 -13 25C-13 16 -4 12 0 -4Z"
    fire = lambda live: (f'<g><g><path d="{flame}" fill="{FLAME}"/><path d="{core}" fill="#ffc83d"/>'
                         + ('<animateTransform attributeName="transform" type="scale" values="1 1;1.08 .93;.95 1.09;1 1" dur=".7s" repeatCount="indefinite"/>' if live else "") + "</g>"
                         + ('<animateTransform attributeName="transform" type="translate" values="238 -128;96 -52;96 -52;238 -128" keyTimes="0;.6;.94;1" dur="9s" repeatCount="indefinite"/>' if live else "") + "</g>")
    def sign(text, fill, ink):
        wide = SEMI.width(text, 32) + 44
        return rect(-70 - wide / 2, 88, wide, 56, fill, 28) + SEMI.draw(text, -70, 127, 32, ink, 0, "middle")
    calm, go = sign("SAFE", INK, HIVIS), sign("EVACUATE", FLAME, "#ffffff")
    flip = lambda body, marks: f'<g>{body}{ticks("opacity", marks, 9)}</g>'
    moving = rings + fire(True) + flip(calm, ((0, 1), (.42, 1), (.44, 0), (.95, 0), (1, 1))) + flip(go, ((0, 0), (.42, 0), (.44, 1), (.95, 1), (1, 0)))
    still = f'<g transform="translate(200 -108)">{fire(False)}</g>{calm}'
    return card(HIVIS, INK, INK, "#8fa03a", "CAL FIRE and NASA satellites", f'<g transform="translate(320 285)">{ridges}{house}{both(moving, still)}</g>',
                "Wildfire alerts for places you care about", "Firewatch", "See how it works")


CARDS = {"tantalum": shield_card, "room": steps_card, "novachannel": cipher_card, "firewatch": fire_card,
         "mirror": mirror_card, "cat": cat_card, "capstone": film_card, "playground": play_card}


def freeze(text):
    text = re.sub(r'<path class="moving".*?</path>', "", text.replace(STILL, FROZEN))
    return re.sub(r"<animate\w*[^>]*/>", "", text)


def build():
    _, rows, projects = load()
    images = {"hero": hero_wide(rows, projects), "hero-phone": hero_tall(rows, projects),
              "stitch": race(True), "stitch-phone": race(False)}
    images |= {f"card-{name}": make() for name, make in CARDS.items()}
    calm = images | {"stitch": race(True, still=True), "stitch-phone": race(False, still=True)}
    return ({f"{name}.svg": text for name, text in images.items()}
            | {f"{name}-still.svg": freeze(text) for name, text in calm.items()})


if __name__ == "__main__":
    ASSETS.mkdir(exist_ok=True)
    for file, text in build().items():
        (ASSETS / file).write_text(text)
        print(f"{file:28} {len(text) / 1024:6.0f} KB")
