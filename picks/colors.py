"""Each school's color, from NCAA box scores, with the logo as a backup."""
import json, re, time, urllib.parse
from collections import Counter
from PIL import Image
from . import data, logos
from .data import D, read_csv, write_csv
from .players import BOX_HASH

PATH = D / "team_colors.csv"
FALLBACK = "#475569"


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def light(h):
    """Brightness from 0 (black) to 1 (white), the way the eye sees it."""
    f = [v / 255 / 12.92 if v / 255 <= .03928 else ((v / 255 + .055) / 1.055) ** 2.4 for v in rgb(h)]
    return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]


def distance(a, b):
    (r1, g1, b1), (r2, g2, b2) = rgb(a), rgb(b)
    m = (r1 + r2) / 2
    return ((2 + m / 256) * (r1 - r2) ** 2 + 4 * (g1 - g2) ** 2 + (2 + (255 - m) / 256) * (b1 - b2) ** 2) ** .5


def logo_colors(team, known):
    """Main colors in a logo, biggest first, skipping white and pale gray."""
    p = logos.path(team, known)
    if not p:
        return []
    im = Image.open(p).convert("RGBA")
    im.thumbnail((120, 120))
    raw = im.tobytes()
    c = Counter()
    for i in range(0, len(raw), 4):
        if raw[i + 3] > 200:
            c[tuple(min(255, v // 24 * 24 + 12) for v in raw[i:i + 3])] += 1
    total = sum(c.values()) or 1
    out = []
    for (r, g, b), n in c.most_common(12):
        h = f"#{r:02X}{g:02X}{b:02X}"
        if n / total > .04 and light(h) < .72 and all(distance(h, o) > 90 for o in out):
            out.append(h)
    return out


def pair(away, home, table, known):
    """Bar colors for a match. If they look alike, the away team uses its second color."""
    def options(t):
        first = [table[t]] if t in table and light(table[t]) < .72 else []
        return first + logo_colors(t, known)
    a, h = options(away) or [FALLBACK], options(home) or [FALLBACK]
    for x in h[:1]:
        for y in a:
            if distance(x, y) > 100:
                return y, x
    for x in h[1:]:
        if distance(a[0], x) > 100:
            return a[0], x
    return (FALLBACK if distance(FALLBACK, h[0]) > 100 else "#94A3B8"), h[0]


def table():
    return {r["team"]: r["color"] for r in read_csv(PATH) if re.fullmatch("#[0-9A-Fa-f]{6}", r["color"])}


def _teams(gid):
    q = urllib.parse.urlencode({
        "extensions": json.dumps({"persistedQuery": {"version": 1, "sha256Hash": BOX_HASH}}),
        "variables": json.dumps({"contestId": gid, "staticTestEnv": None})})
    try:
        return data._get(f"https://sdataprod.ncaa.com/?{q}")["data"]["boxscore"]["teams"]
    except (OSError, ValueError, KeyError, TypeError):
        return data._get(f"https://ncaa-api.henrygd.me/game/{gid}/boxscore")["teams"]


def update(results):
    """Look up the color of any team we do not have yet, from its latest box score."""
    have = {r["team"]: r["color"] for r in read_csv(PATH)}
    for r in sorted(results, key=lambda r: r["date"], reverse=True):
        if r.get("gid") and (r["home"] not in have or r["away"] not in have):
            try:
                for t in _teams(r["gid"]):
                    have.setdefault(t["nameShort"], t.get("color") or "")
            except (OSError, ValueError, KeyError, TypeError):
                pass
            have.setdefault(r["home"], "")
            have.setdefault(r["away"], "")
            time.sleep(0.3)
    write_csv(PATH, [dict(team=t, color=c) for t, c in sorted(have.items())], ["team", "color"])
    print(f"colors: {sum(bool(c) for c in have.values())} of {len(have)} teams")
