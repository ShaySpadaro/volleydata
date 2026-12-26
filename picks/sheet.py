"""The monthly spreadsheet post: all teams with ranking points and season stats."""
import json, math, re
from collections import defaultdict
from datetime import date, datetime, timedelta
from PIL import Image, ImageDraw
from . import cards as c, logos
from .data import D, ROOT, read_csv, write_csv

G, GRID, HEAD, GREEN = "#00FF66", "#26352E", "#15211B", "#0E3B23"
HISTORY = D / "rankings_history.csv"
NAMES = {"Northern Ky.": "Northern Kentucky", "UMES": "Md. Eastern Shore",
         "P.R.-Rio Piedras": "UPR Río Piedras"}


def full(t):
    return re.sub(r" St\.(?= |$)", " State", NAMES.get(t, c.name(t)))


def due(day, cfg):
    """True on the first date in config.json and every four weeks after it, until mid May."""
    first = date.fromisoformat(cfg["sheet_first"])
    return day >= first and (day - first).days % 28 == 0 and day <= date(first.year, 5, 15)


def records(results, day):
    """Win-loss before a day. The NCAA's own numbers where it has them, plus any later matches."""
    year = str(day.year)
    played = [r for r in results if r["date"][:4] == year and r["date"] < day.isoformat()]

    def count(rows):
        out = defaultdict(lambda: [0, 0])
        for r in rows:
            h = int(r["home_sets"]) > int(r["away_sets"])
            out[r["home"]][0 if h else 1] += 1
            out[r["away"]][1 if h else 0] += 1
        return out
    rec, notes = count(played), []
    path = D / "team_stats.json"
    off = json.loads(path.read_text())["stats"].get("Match W-L Pctg.") if path.exists() else None
    m = re.search(r"Through games \w+, (\w+ \d+, \d{4})", off["updated"]) if off else None
    through = datetime.strptime(m[1], "%B %d, %Y").date() if m else None
    if through and through.year == day.year and through < day:
        late = count([r for r in played if r["date"] > through.isoformat()])
        for r in off["rows"]:
            t = r["Team"]
            new = [int(r["W"]) + late[t][0], int(r["L"]) + late[t][1]]
            if t in rec and new != rec[t]:
                notes.append(f"{t}: NCAA {new[0]}-{new[1]}, feed {rec[t][0]}-{rec[t][1]}")
            rec[t] = new
    return rec, notes


def season_stats(day):
    tot = defaultdict(lambda: defaultdict(int))
    for r in read_csv(D / "team_box.csv"):
        if r["date"][:4] == str(day.year) and r["date"] < day.isoformat():
            for k, v in r.items():
                if k not in ("date", "gid", "team"):
                    tot[r["team"]][k] += int(v)
    return {t: dict(hit=(x["kills"] - x["errors"]) / x["attacks"], kills=x["kills"] / x["sets"],
                    aces=x["aces"] / x["sets"], blocks=(x["solos"] + x["block_assists"] / 2) / x["sets"],
                    digs=x["digs"] / x["sets"]) for t, x in tot.items() if x["sets"] and x["attacks"]}


def previous(day):
    """Rank of every team in the last sheet before this day."""
    rows = [r for r in read_csv(HISTORY) if r["date"] < day.isoformat()]
    last = max((r["date"] for r in rows), default=None)
    return {r["team"]: int(r["rank"]) for r in rows if r["date"] == last}


def remember(day, rank):
    rows = [r for r in read_csv(HISTORY) if r["date"] != day.isoformat()]
    rows += [dict(date=day.isoformat(), rank=i, team=t, rating=round(p)) for i, (t, p) in enumerate(rank, 1)]
    write_csv(HISTORY, rows, ["date", "rank", "team", "rating"])


def draw(day, rank, rec, stats, prev, unrated, cols=None, title=None, note=None, badge=None):
    """rank: [(team, rating)] best first. Returns the slides. cols, title and note replace the monthly ones.
    note: gives the lines at the bottom right for the teams on a slide.
    badge: gives a team's conference logo, drawn at the right of its name."""
    known = logos.slugs()

    def st(k):
        return lambda t, p: stats.get(t, {}).get(k)

    def wins(t, p):
        return rec[t][0] / sum(rec[t]) if t in rec and sum(rec[t]) else None
    cols = cols or [("PTS", lambda t, p: p, lambda t, v: f"{v:,.0f}"), ("+/-", None, None),
                ("W-L", wins, lambda t, v: f"{rec[t][0]}-{rec[t][1]}"),
                ("HIT %", st("hit"), lambda t, v: f"{v:.3f}".replace("0.", ".", 1)),
                ("KILLS", st("kills"), lambda t, v: f"{v:.1f}"), ("ACES", st("aces"), lambda t, v: f"{v:.2f}"),
                ("BLKS", st("blocks"), lambda t, v: f"{v:.2f}"), ("DIGS", st("digs"), lambda t, v: f"{v:.1f}")]
    vals = [sorted(v for v in (f(t, p) for t, p in rank) if v is not None) if f else [] for _, f, _ in cols]

    def shade(j, v):
        q = sum(x < v for x in vals[j]) / max(1, len(vals[j]) - 1)
        k = max(0, (q - .35) / .65) ** 1.4
        return tuple(round(a + (b - a) * k) for a, b in zip((10, 15, 13), (11, 122, 62)))

    n = max(14, math.ceil(len(rank) / 5))
    x0, x1 = 62, c.W - 62
    side = 118 if badge else 0                                                     # room for the badge
    xs = [x0, x0 + 58, x0 + 58 + 256 + side]
    w = (x1 - xs[2]) / len(cols)
    xs += [xs[2] + w * (i + 1) for i in range(len(cols))]
    chunks, out = [rank[i:i + n] for i in range(0, len(rank), n)], []
    thru = day - timedelta(days=1)
    for pi, ch in enumerate(chunks):
        im = Image.open(ROOT / "brand" / "background.png").convert("RGB")
        d = ImageDraw.Draw(im)
        k = Image.open(ROOT / "brand" / "volleydata_post.png").convert("RGBA")
        k = k.resize((520, round(k.height * 520 / k.width)), Image.LANCZOS)
        im.paste(k, ((c.W - 520) // 2, round(100 - k.height / 2)), k)
        y = 154                                                                    # formula bar
        d.rectangle((x0, y, x1, y + 48), fill=HEAD, outline=GRID, width=2)
        for x in (x0 + 58, x0 + 118):
            d.line((x, y, x, y + 48), fill=GRID, width=2)
        d.text((x0 + 29, y + 24), f"B{pi * n + 1}", font=c.font(28, "SemiBold"), fill=c.SOFT, anchor="mm")
        d.text((x0 + 88, y + 24), "fx", font=c.font(30), fill=G, anchor="mm")
        d.text((x0 + 136, y + 24), title or f"=RANK(every D1 and D2 team, through {thru:%B} {thru.day})",
               font=c.font(31, "Medium"), fill=c.INK, anchor="lm")
        y += 58                                                                    # column letters
        top = y
        d.rectangle((x0, y, x1, y + 34), fill=HEAD)
        for i in range(1, len(xs) - 1):
            d.text(((xs[i] + xs[i + 1]) / 2, y + 17), "ABCDEFGHIJ"[i - 1], font=c.font(24, "Medium"),
                   fill=G if i == 2 else c.FAINT, anchor="mm")
        y += 34
        hh = 66 if any("\n" in h for h, _, _ in cols) else 48                      # room for a two-line header
        d.rectangle((x0, y, x1, y + hh), fill=GREEN)
        d.text((xs[1] + 14, y + hh / 2), "TEAM", font=c.font(30), fill=c.INK, anchor="lm")
        for j, (h, _, _) in enumerate(cols):
            d.text(((xs[j + 2] + xs[j + 3]) / 2, y + hh / 2), h, font=c.font(26 if "\n" in h else 28), fill=c.INK,
                   anchor="mm", align="center", spacing=3)
        y0, bottom = y + hh, 1206
        rh = (bottom - y0) / n
        for i in range(n):
            yy = y0 + i * rh
            m = yy + rh / 2
            d.rectangle((xs[0], yy, xs[1], yy + rh), fill=HEAD)
            if i >= len(ch):
                continue
            t, p = ch[i]
            place = pi * n + i + 1
            d.text((xs[0] + 29, m), str(place), font=c.font(30), fill=G if place == 1 else c.SOFT, anchor="mm")
            for j, (h, f, fmt) in enumerate(cols):
                a, b = xs[j + 2], xs[j + 3]
                mid = (a + b) / 2
                if f is None:                                                      # spots moved
                    if t not in prev:
                        d.text((mid, m), "new", font=c.font(28, "SemiBold"), fill=c.MUTE, anchor="mm")
                        continue
                    move = prev[t] - place
                    if not move:
                        d.text((mid, m), "-", font=c.font(30, "Medium"), fill=c.FAINT, anchor="mm")
                        continue
                    col, s = (G, 1) if move > 0 else ("#FF6B4A", -1)
                    d.polygon([(mid - 24, m + 6 * s), (mid - 8, m + 6 * s), (mid - 16, m - 7 * s)], fill=col)
                    d.text((mid + 1, m), str(abs(move)), font=c.font(31), fill=col, anchor="lm")
                    continue
                v = f(t, p)
                if v is not None:
                    d.rectangle((a, yy, b, yy + rh), fill=shade(j, v))
                d.text((mid, m), "-" if v is None else fmt(t, v), font=c.font(32, "Bold" if j == 0 else "SemiBold"),
                       fill=c.FAINT if v is None else c.INK, anchor="mm")
            c._logo(im, t, known, xs[1] + 8, m, 40)
            d.text((xs[1] + 56, m), full(t), font=c.fit(d, full(t), 34, xs[2] - side - xs[1] - 64, "SemiBold"),
                   fill=c.INK, anchor="lm")
            if badge and badge(t):
                g = badge(t)
                im.paste(g, (round(xs[2] - side / 2 - g.width / 2), round(m - g.height / 2)), g)
        for i in range(n + 1):
            d.line((x0, y0 + i * rh, x1, y0 + i * rh), fill=GRID, width=2)
        for x in xs:
            d.line((x, top, x, bottom), fill=GRID, width=2)
        d.line((x0, top, x1, top), fill=GRID, width=2)
        d.rectangle((xs[2], y0, xs[3], y0 + rh), outline=G, width=5)
        d.rectangle((xs[3] - 7, y0 + rh - 7, xs[3] + 5, y0 + rh + 5), fill=G)
        if len(ch) < n:
            e = y0 + len(ch) * rh
            d.rectangle((xs[1] + 2, e + 2, x1 - 2, bottom - 2), fill=c.BG)
            if unrated:
                text = "Not enough matches to rate yet: " + ", ".join(full(t) for t in unrated)
                if len(unrated) > 4:
                    text = f"{len(unrated)} teams have not played enough to rate yet"
                d.text(((xs[1] + x1) / 2, (e + bottom) / 2), text, font=c.fit(d, text, 32, x1 - xs[1] - 30, "Medium"),
                       fill=c.MUTE, anchor="mm")
        tx = x0                                                                    # sheet tabs
        for q, other in enumerate(chunks):
            a, on = q * n + 1, q == pi
            d.rectangle((tx, 1214, tx + 106, 1256), fill=GREEN if on else HEAD, outline=GRID, width=2)
            if on:
                d.rectangle((tx, 1251, tx + 106, 1256), fill=G)
            d.text((tx + 53, 1234), f"{a}-{a + len(other) - 1}", font=c.font(26, "Bold" if on else "Medium"),
                   fill=c.INK if on else c.FAINT, anchor="mm")
            tx += 112
        lines = note([t for t, _ in ch]) if note else [f"{day.year} stats, per set"]
        for q, line in enumerate(lines):
            d.text((x1, 1235 + 25 * (q - (len(lines) - 1) / 2)), line, fill=c.MUTE, anchor="rm",
                   font=c.fit(d, line, 27 if len(lines) == 1 else 25, x1 - tx - 8, "Medium"))
        d.text((c.W / 2, 1281), "@volleydata", font=c.font(30, "SemiBold"), fill=c.MUTE, anchor="mm")
        out.append(im)
    return out


def make(day, m, results, folder, tags, prev=None):
    """Draw and save the post. Returns notes about anything that did not match."""
    listed = {r["team"] for r in read_csv(D / f"teams_{day.year}.csv")}
    rank = sorted(((t, m.r[t]) for t in m.r if t in m.known and (not listed or t in listed)), key=lambda x: -x[1])
    rec, notes = records(results, day)
    prev = previous(day) if prev is None else prev
    rated = {t for t, _ in rank}
    unrated = sorted(t for t in listed - rated if sum(rec.get(t, [0, 0])) > 0)
    c.save(draw(day, rank, rec, season_stats(day), prev, unrated), folder, "rankings")
    thru = day - timedelta(days=1)
    moved = sorted(((prev[t] - i, t) for i, (t, _) in enumerate(rank, 1) if t in prev), key=lambda x: x[0])
    text = f"Every D1 and D2 men's volleyball team, ranked by my algorithm. Through {thru:%B} {thru.day}.\n\n"
    if moved and moved[-1][0] > 0:
        text += f"Biggest jump: {full(moved[-1][1])}, up {moved[-1][0]}.\n"
    if moved and moved[0][0] < 0:
        text += f"Biggest drop: {full(moved[0][1])}, down {-moved[0][0]}.\n"
    text += f"\nGreener = better. Find your team. What did it get wrong?\n\n{tags}"
    (folder / "rankings_caption.txt").write_text(text, encoding="utf-8")
    remember(day, rank)
    return notes
