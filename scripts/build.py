#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["fonttools>=4.50", "uharfbuzz>=0.40"]
# ///
"""Draws every image in assets/ from merged.json. Run: uv run scripts/build.py"""

import datetime
import io
import json
import math
import pathlib
import urllib.request

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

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

THEMES = {
    "light": dict(card=PAPER, text=INK, soft=SLATE, label=BLUE, rule="#d5dae3", live=GREEN,
                  panel=INK, mark=HIVIS, marked=INK, track="#e0e4eb", slow="#8b95a9", fast=BLUE),
    "dark": dict(card=INK, text=PAPER, soft=MIST, label=HIVIS, rule="#2c3a58", live=HIVIS,
                 panel=MONITOR, mark=BLUE, marked=PAPER, track="#1b2946", slow="#7f8cab", fast=HIVIS),
}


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


ROLES = [("Clinical care", "EMT, CNA"), ("Engineering", "Software engineer"),
         ("Security", "Security researcher"), ("NP path", "Future nurse practitioner")]


def roles(t, x, y, width, gap, size, small):
    out, cycle = [], 12
    for i, (label, role) in enumerate(ROLES):
        top, length = y + i * gap, SERIF.width(role, size, -.015) + 16
        a, b = i / 4, (i + 1) / 4
        keys = f"0;{a:.4f};{a + .05:.4f};{b - .04:.4f};{b - .0001:.4f};1"
        out.append(rect(x, top, width, 1.5, t["rule"]))
        out.append(SEMI.draw(label, x, top + 30, small, t["label"]))
        out.append(f'<g class="moving"><rect x="{n(x - 6)}" y="{n(top + 41 + size * .28)}" width="0" height="{n(size * .78)}" '
                   f'fill="{t["mark"]}"><animate attributeName="width" values="0;0;{n(length)};{n(length)};0;0" '
                   f'keyTimes="{keys}" dur="{cycle}s" repeatCount="indefinite"/></rect></g>')
        out.append(SERIF.draw(role, x, top + 41 + size * .86, size, t["text"], -.015))
    return "".join(out)


def status(t, x, y, size):
    return (f'<circle cx="{x + 7}" cy="{n(y - size * .33)}" r="6" fill="{t["live"]}"/>'
            f'<g class="moving"><circle cx="{x + 7}" cy="{n(y - size * .33)}" r="6" fill="none" stroke="{t["live"]}" stroke-width="2">'
            '<animate attributeName="r" values="6;15" dur="2s" repeatCount="indefinite"/>'
            '<animate attributeName="opacity" values=".8;0" dur="2s" repeatCount="indefinite"/></circle></g>'
            + SANS.draw("Los Angeles, CA", x + 28, y, size, t["soft"]))


def vital(x, y, figure, caption, size):
    return SERIF.draw(figure, x, y, size, PAPER, -.03) + SANS.draw(caption, x, y + 30, 20, MIST)


CAPTION = "Every heartbeat is a pull request merged into someone else’s project."


def hero_wide(t, rows, projects):
    w, h = 1280, 772
    size, tight = 184, -.035
    aaron = SERIF.width("Aaron", size, tight)
    body = [rect(0, 0, w, h, t["card"], 32), status(t, 56, 78, 21),
            SERIF.draw("Cameron", 48, 238, size, t["text"], tight), SERIF.draw("Aaron", 48, 400, size, t["text"], tight),
            SERIF.draw("M.Ed.", 48 + aaron + 24, 400, 46, t["soft"], -.01),
            roles(t, 812, 62, 412, 93, 38, 20),
            rect(28, 462, w - 56, 282, t["panel"], 22), SANS.draw(CAPTION, 60, 508, 22, MIST),
            monitor(rows, 60, 948, 654, 112, t["panel"], 720, 22),
            rect(1040, 494, 1.5, 218, "#33415f"),
            vital(1072, 562, str(len(rows)), "merged", 80), vital(1072, 680, str(projects), "projects", 80)]
    return svg(w, h, "Cameron Aaron", "".join(body))


def hero_tall(t, rows, projects):
    w, h = 640, 1090
    size, tight = 160, -.035
    aaron = SERIF.width("Aaron", size, tight)
    first, second = "Every heartbeat is a pull request", "merged into someone else’s project."
    body = [rect(0, 0, w, h, t["card"], 28), status(t, 40, 66, 25),
            SERIF.draw("Cameron", 32, 206, size, t["text"], tight), SERIF.draw("Aaron", 32, 346, size, t["text"], tight),
            SERIF.draw("M.Ed.", 32 + aaron + 18, 346, 42, t["soft"], -.01),
            roles(t, 40, 392, 560, 93, 40, 24),
            rect(20, 776, w - 40, 294, t["panel"], 20),
            SANS.draw(first, 44, 820, 25, MIST), SANS.draw(second, 44, 852, 25, MIST),
            monitor(rows, 44, 552, 984, 96, t["panel"], 1046, 23)]
    return svg(w, h, "Cameron Aaron", "".join(body))


BEFORE, AFTER = 31.966, 0.347


def race(t, wide, still=False):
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
        return (SEMI.draw(name, pad, y - 14, small, t["text"]) + SANS.draw(label, w - pad, y - 14, small, t["soft"], anchor="end")
                + rect(pad, y, span, tall, t["track"], 5)
                + rect(pad, y, full, tall, fill, 5, ' class="still"')
                + f'<rect class="moving" x="{pad}" y="{y}" width="{n(full)}" height="{tall}" rx="5" fill="{fill}">'
                f'<animate attributeName="width" values="0;0;{n(full)};{n(full)}" '
                f'keyTimes="0;{at(0)};{at(seconds)};1" {spin}/></rect>')

    body = [rect(0, 0, w, h, t["card"], 28)]
    if wide:
        body += [SERIF.draw("The same file, read twice.", pad, 96, big, t["text"], -.03),
                 SANS.draw(f"STITCH reading an 80,000-site reference panel. {note}", pad, 142, small, t["soft"]),
                 rect(w - pad - length - 40, 44, length + 40, 106, HIVIS, 14),
                 SERIF.draw(factor, w - pad - 20 - length, 126, big * 1.5, INK, -.03)]
        lanes = (218, 324)
    else:
        body += [SERIF.draw("The same file,", pad, 82, big, t["text"], -.03), SERIF.draw("read twice.", pad, 132, big, t["text"], -.03),
                 rect(w - pad - length - 28, 48, length + 28, 88, HIVIS, 12),
                 SERIF.draw(factor, w - pad - 14 - length, 116, big * 1.5, INK, -.03),
                 SANS.draw("STITCH reading an 80,000-site reference", pad, 188, small, t["soft"]),
                 SANS.draw(f"panel. {note}", pad, 222, small, t["soft"])]
        lanes = (320, 450)
    body += [lane(lanes[0], "Before my pull request", BEFORE, t["slow"], 44), lane(lanes[1], "After", AFTER, t["fast"], 44)]
    return svg(w, h, "STITCH before and after", "".join(body))


def arrow(x, y, color):
    return (f'<circle cx="{x}" cy="{y}" r="27" fill="none" stroke="{color}" stroke-width="1.5"/>'
            f'<path d="M{x - 8} {y + 8}L{x + 8} {y - 8}M{x - 5} {y - 8}H{x + 8}V{y + 5}" fill="none" stroke="{color}" stroke-width="2.4"/>')


def card(ground, text, soft, eyebrow_fill, rule, top, art, eyebrow, title, action):
    w, h = 640, 660
    return svg(w, h, title, "".join([
        rect(0, 0, w, h, ground, 32), SEMI.draw(top, 40, 68, 23, text), arrow(573, 60, text), art,
        SEMI.draw(eyebrow, 40, 508, 23, eyebrow_fill), SERIF.draw(title, 40, 562, 52, text, -.03),
        rect(40, 588, 560, 1.5, rule), SEMI.draw(action, 40, 630, 24, soft)]))


def tilt(rest, to, inner):
    return f'<g transform="rotate({rest})"><g class="sway" style="--to:{to - rest}deg">{inner}</g></g>'


def film_card():
    paper = lambda fill: f'<rect x="-140" y="-165" width="280" height="330" rx="9" fill="{fill}"/>'
    sheet = lambda dx, fill, rest, to: f'<g transform="translate({dx} 0)">{tilt(rest, to, paper(fill))}</g>'
    words = (BOLD.draw("SEE THE", 0, -42, 58, INK, -.04, "middle") + ITALIC.draw("whole", 0, 20, 72, INK, -.03, "middle")
             + BOLD.draw("PERSON.", 0, 84, 58, INK, -.04, "middle"))
    art = ('<g transform="translate(320 285) scale(.96)">' + sheet(-54, BLUE, -16, -23) + sheet(54, HIVIS, 13, 21)
           + tilt(-4, 0, paper(PAPER) + words) + "</g>")
    return card(INK, PAPER, PAPER, HIVIS, "#46516a", "Education and storytelling", art,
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
    return card(HIVIS, INK, INK, INK, "#8fa03a", "Research you can touch", art,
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
    return card(BLUE, PAPER, PAPER, HIVIS, "#6d86e8", "Your genome, not your face", art,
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
    return card(INK, PAPER, PAPER, HIVIS, "#46516a", "You’re a cat, home alone", art,
                "A multiplayer 3D physics game", "It Was The Dog", "Blame the dog")


def build():
    _, rows, projects = load()
    images = {"card-capstone.svg": film_card(), "card-playground.svg": play_card(),
              "card-mirror.svg": mirror_card(), "card-cat.svg": cat_card(),
              "hero-phone.svg": hero_tall(THEMES["dark"], rows, projects), "stitch-phone.svg": race(THEMES["dark"], False)}
    for name, theme in THEMES.items():
        images[f"hero-{name}.svg"] = hero_wide(theme, rows, projects)
        images[f"stitch-{name}.svg"] = race(theme, True)
    moving = {"hero": images["hero-dark.svg"], "hero-phone": images["hero-phone.svg"],
              "stitch": race(THEMES["dark"], True, still=True), "stitch-phone": race(THEMES["dark"], False, still=True),
              **{f"card-{name}": images[f"card-{name}.svg"] for name in ("capstone", "playground", "mirror", "cat")}}
    images |= {f"{name}-still.svg": text.replace(STILL, FROZEN) for name, text in moving.items()}
    return images


if __name__ == "__main__":
    ASSETS.mkdir(exist_ok=True)
    for file, text in build().items():
        (ASSETS / file).write_text(text)
        print(f"{file:28} {len(text) / 1024:6.0f} KB")
