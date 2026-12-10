#!/usr/bin/env python3
"""Write the next walk's details into index.html.

Usage: python3 tools/update_walk.py <walk-json-file>

Only the three marked blocks in index.html change (details, after, directions).
walk.json records what was last applied, so a hand edit to index.html survives
until somebody saves something new in the walk editor.

Prints UPDATED or NO_CHANGE, then the applied walk as JSON. Invalid input
prints ERROR to stderr, exits 1, and writes nothing.
"""
import datetime
import html
import json
import pathlib
import re
import sys
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIMITS = {"trail": 60, "address": 120, "meet": 120, "directions": 500,
          "afterName": 80, "afterAddress": 120}
REQUIRED = ("trail", "address")
MAP_LINK = re.compile(
    r"https://(maps\.google\.(com|ca)/|(www\.)?google\.(com|ca)/maps[/?@]"
    r"|maps\.app\.goo\.gl/|goo\.gl/maps/|maps\.apple\.com/)[^\s\"'<>\\]*")


def clean(raw):
    if not isinstance(raw, dict):
        raise ValueError("walk must be a JSON object")
    walk = {}
    date, time = raw.get("date"), raw.get("time")
    if not isinstance(date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise ValueError("date must be YYYY-MM-DD")
    datetime.date.fromisoformat(date)
    if not isinstance(time, str) or not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", time):
        raise ValueError("time must be 24 hour HH:MM")
    walk["date"], walk["time"] = date, time
    for key, limit in LIMITS.items():
        value = raw.get(key) or ""
        if not isinstance(value, str):
            raise ValueError(key + " must be text")
        value = " ".join(value.split())
        if len(value) > limit:
            raise ValueError("%s is longer than %d characters" % (key, limit))
        if key in REQUIRED and not value:
            raise ValueError(key + " is required")
        walk[key] = value
    if walk["directions"] and not MAP_LINK.fullmatch(walk["directions"]):
        raise ValueError("directions must be a Google or Apple Maps https link")
    if walk["afterAddress"] and not walk["afterName"]:
        raise ValueError("afterName is required when afterAddress is set")
    return walk


def render(walk):
    esc = html.escape
    d = datetime.date.fromisoformat(walk["date"])
    suffix = "th" if 10 <= d.day % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(d.day % 10, "th")
    hour, minute = map(int, walk["time"].split(":"))
    clock = "%d:%02d %s" % (hour % 12 or 12, minute, "PM" if hour >= 12 else "AM")
    trail = re.sub(r" (Trail|Trailway)$", r"<br />\1", esc(walk["trail"]))
    where = esc(walk["address"]) + ("<br />" + esc(walk["meet"]) if walk["meet"] else "")
    details = f'''
          <div class="walk-detail">
            <span class="walk-detail-label">Date</span>
            <span class="walk-detail-value">{d:%A}<br />{d:%B} {d.day}{suffix}, {d.year}</span>
          </div>
          <div class="walk-detail">
            <span class="walk-detail-label">Time</span>
            <span class="walk-detail-value">{clock}</span>
            <span class="walk-detail-sub">Arrive a few minutes early</span>
          </div>
          <div class="walk-detail">
            <span class="walk-detail-label">Location</span>
            <span class="walk-detail-value">{trail}</span>
            <span class="walk-detail-sub">{where}</span>
          </div>
          '''
    after = "\n        "
    if walk["afterName"]:
        place = "<br />\n            " + esc(walk["afterAddress"]) if walk["afterAddress"] else ""
        after = f'''
        <div class="walk-after">
          <span class="walk-after-label">After the Walk</span>
          <span class="walk-after-value">
            Join us at <strong>{esc(walk["afterName"])}</strong>{place}
          </span>
        </div>
        '''
    link = walk["directions"] or "https://maps.google.com/?" + urllib.parse.urlencode(
        {"q": walk["trail"] + " " + walk["address"]})
    directions = (f'\n          <a href="{esc(link)}" class="btn-secondary" '
                  'target="_blank" rel="noopener">Get Directions</a>\n          ')
    return {"details": details, "after": after, "directions": directions}


def apply(page, walk):
    for name, body in render(walk).items():
        pattern = re.compile(r"(<!-- walk:%s:start -->).*?(<!-- walk:%s:end -->)" % (name, name), re.S)
        page, count = pattern.subn(lambda m: m.group(1) + body + m.group(2), page)
        if count != 1:
            raise ValueError("expected one walk:%s block in index.html, found %d" % (name, count))
    return page


def main(path, root=ROOT):
    walk = clean(json.loads(pathlib.Path(path).read_text(encoding="utf-8")))
    state, index = root / "walk.json", root / "index.html"
    changed = not state.exists() or json.loads(state.read_text(encoding="utf-8")) != walk
    if changed:
        page = apply(index.read_text(encoding="utf-8"), walk)
        index.write_text(page, encoding="utf-8")
        state.write_text(json.dumps(walk, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("UPDATED" if changed else "NO_CHANGE")
    print(json.dumps(walk, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        main(sys.argv[1])
    except (ValueError, OSError) as err:
        print("ERROR: %s" % err, file=sys.stderr)
        sys.exit(1)
