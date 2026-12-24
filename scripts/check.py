#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["fonttools>=4.50", "numpy>=2", "uharfbuzz>=0.40"]
# ///
"""Fails when the README, the images and merged.json disagree. Run: uv run scripts/check.py"""

import datetime
import re
import xml.etree.ElementTree as ET

import build

data, rows, projects = build.load()
readme = (build.ROOT / "README.md").read_text()
problems = []


def expect(ok, message):
    if not ok:
        problems.append(message)


images = build.build()
for name, text in images.items():
    path = build.ASSETS / name
    expect(path.exists() and path.read_text() == text, f"{name} is stale: run scripts/build.py")
    ET.fromstring(text)
    expect(len(text) < 2_500_000, f"{name} is too heavy at {len(text) / 1e6:.1f} MB")
    expect("<script" not in text and "<image" not in text, f"{name} has something GitHub blocks")
    outside = [u for u in re.findall(r'(?:href="|url\()([^")]+)', text) if not u.startswith("#")]
    expect(not outside, f"{name} loads {outside}")
    ids = set(re.findall(r'\bid="([^"]+)"', text))
    missing = set(re.findall(r'href="#([^"]+)"|url\(#([^)]+)\)', text))
    expect(all((a or b) in ids for a, b in missing), f"{name} points at an id it does not define")
    if name.endswith("-still.svg"):
        expect(build.FROZEN in text and "infinite}" not in text and "<animate" not in text, f"{name} still moves")
    if name.startswith("hero"):
        said = [line for line in build.LINES.values() if line.rstrip(".").replace("×", " times") not in readme]
        expect(not said, f"the hero's alt text is missing {said}")
        beats = text.count('class="readout"')
        expect(beats == len(rows), f"{name} has {beats} beats for {len(rows)} pull requests")

used = set(re.findall(r'(?:src|srcset)="(assets/[^"]+)"', readme))
expect(used == {f"assets/{name}" for name in images}, "README and assets/ list different images")

for media in re.findall(r'<source media="([^"]+)"', readme):
    expect(not ("prefers-color-scheme" in media and "width" in media),
           f"GitHub drops the width from {media} once a reader picks a theme")

merged = {(r["repository"], r["number"]) for r in rows}
expect(len(merged) == len(rows), "merged.json repeats a pull request")
for repo, number in re.findall(r"github\.com/([\w.-]+/[\w.-]+)/pull/(\d+)", readme):
    expect((repo, int(number)) in merged, f"README links {repo}#{number}, which merged.json does not have")

day = datetime.date.fromisoformat(data["asOf"])
expect(f"the {len(rows)} pull requests merged into {projects} other" in readme, "the hero's alt text has old counts")
expect(f"as of {day:%B} {day.day}, {day.year}" in readme, "README has an old date")
expect(max(r["merged"] for r in rows) <= data["asOf"], "a merge is newer than asOf")
expect(f"{build.BEFORE:.2f} seconds" in readme and f"{build.AFTER:.2f} seconds" in readme
       and f"{build.BEFORE / build.AFTER:.0f} times" in readme, "README and the STITCH image disagree")

print("\n".join(problems) or f"ok: {len(rows)} pull requests, {projects} projects, {len(images)} images")
raise SystemExit(bool(problems))
