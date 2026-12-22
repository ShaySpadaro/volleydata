"""Player of the week: one slide every Monday for the Monday to Sunday before it."""
from collections import defaultdict
from datetime import timedelta
from PIL import Image, ImageDraw, ImageFilter, ImageOps
from . import cards as c, headshots, logos, players
from .data import D, ROOT, read_csv, write_csv
from .sheet import full

G = "#00FF66"
POSITIONS = {"OH": "Outside hitter", "OPP": "Opposite", "MB": "Middle blocker", "MH": "Middle blocker", "S": "Setter",
             "L": "Libero", "DS": "Defensive specialist", "RS": "Opposite", "L/DS": "Libero"}


def due(day):
    return day.weekday() == 0 and day.month <= 5 and (day.month < 5 or day.day <= 15)


def match_score(r, strength, won):
    """One match: attacking, serving, blocking, setting and defense, worth more against better teams and in a win."""
    base = (r["kills"] - r["errors"] + r["aces"] - .5 * r["serve_errors"] + r["solos"] + .5 * r["block_assists"]
            + .25 * r["assists"] + .5 * r["digs"])
    return base * strength * (1.25 if won else 1)


def pick(day, rows, results, m, listed):
    """Players ranked by their two best matches of the week, so extra matches are not an advantage."""
    lo, hi = (day - timedelta(days=7)).isoformat(), day.isoformat()
    games = {r["gid"]: r for r in results if lo <= r["date"] < hi and r.get("gid")}
    who = defaultdict(list)
    for r in rows:
        g = games.get(r["gid"])
        if not g or not r["player"].strip() or (listed and r["team"] not in listed) or r["team"] not in (g["home"], g["away"]):
            continue
        r = {k: (float(v or 0) if k in players.PLAYER_NUMS else v) for k, v in r.items()}
        home = r["team"] == g["home"]
        opp = g["away"] if home else g["home"]
        us, them = (int(g["home_sets"]), int(g["away_sets"]))[::1 if home else -1]
        strength = min(1.3, max(.5, 1 + (m.r.get(opp, 1000) - 1450) / 1200))
        who[r["team"], players.key(r["player"])].append(
            dict(r, opp=opp, home=home, us=us, them=them, score=match_score(r, strength, us > them)))
    out = []
    for (team, _), ms in who.items():
        ms.sort(key=lambda x: x["date"])
        tot = {k: sum(x[k] for x in ms) for k in players.PLAYER_NUMS}
        out.append(dict(team=team, player=ms[0]["player"], pos=next((x["pos"] for x in ms if x["pos"]), ""), matches=ms, **tot,
                        score=sum(sorted((x["score"] for x in ms), reverse=True)[:2])))
    return sorted(out, key=lambda p: -p["score"])


def ten(ranked):
    """The ten names Shay chooses from. The best setter and best libero always get a spot."""
    out = ranked[:10]
    for test in (lambda p: _kind(p)[0], lambda p: _kind(p)[1]):
        if not any(test(p) for p in out):
            best = next((p for p in ranked if test(p)), None)
            if best:
                keep = [p for p in out if not any(_kind(p))]
                out.remove(keep[-1])
                out.append(best)
    return sorted(out, key=lambda p: -p["score"])


def _hit(p):
    if not p["attacks"]:
        return ".000"
    v = (p["kills"] - p["errors"]) / p["attacks"]
    return f"{v:.3f}".replace("0.", ".", 1)


def _blocks(p):
    return p["solos"] + p["block_assists"]


def _line(p, setter, libero):
    if setter:
        return f"{p['assists']:.0f} assists, {p['digs']:.0f} digs"
    if libero:
        return f"{p['digs']:.0f} digs"
    return f"{p['kills']:.0f} kills, {_hit(p)}"


def _kind(p):
    setter = p["assists"] > 2 * p["kills"] and p["assists"] > p["digs"]
    return setter, not setter and p["digs"] > p["kills"] and p["pos"].upper() not in ("OH", "OPP", "RS", "MB", "MH", "S")


def _photo(im, p, known, photo, x, y, w, h):
    """His roster headshot with rounded corners, and the team logo leaning in over the top right corner."""
    s = 4
    shot = ImageOps.fit(Image.open(photo).convert("RGB"), (w, h), Image.LANCZOS, centering=(.5, .15))
    mask = Image.new("L", (w * s, h * s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * s - 1, h * s - 1), radius=22 * s, fill=255)
    im.paste(shot, (x, y), mask.resize((w, h), Image.LANCZOS))
    ring = Image.new("L", (w * s, h * s), 0)
    ImageDraw.Draw(ring).rounded_rectangle((0, 0, w * s - 1, h * s - 1), radius=22 * s, outline=255, width=4 * s)
    im.paste(Image.new("RGB", (w, h), G), (x, y), ring.resize((w, h), Image.LANCZOS))
    f = logos.path(p["team"], known, dark=True)
    if not f:
        return
    g = Image.open(f).convert("RGBA")
    k = min(150 / g.width, 130 / g.height)
    g = g.resize((round(g.width * k * 2), round(g.height * k * 2)), Image.LANCZOS)
    pad = Image.new("RGBA", (g.width + 60, g.height + 60))
    pad.paste(g, (30, 30))
    pad = pad.rotate(12, Image.BICUBIC, expand=True)
    edge = pad.getchannel("A").filter(ImageFilter.MaxFilter(17))    # dark outline, so it reads on any photo
    both = Image.new("RGBA", pad.size, c.BG)
    both.putalpha(edge)
    both.alpha_composite(pad)
    both = both.resize((both.width // 2, both.height // 2), Image.LANCZOS)
    im.paste(both, (round(x + w - 10 - both.width / 2), round(y + 34 - both.height / 2)), both)


def _top_with_photo(im, d, p, known, photo):
    """Headshot on the left, name, school and position on the right."""
    w, h, y = 290, 340, 262
    _photo(im, p, known, photo, c.M, y, w, h)
    x = c.M + w + 92
    room = c.W - c.M - x
    first, _, last = p["player"].partition(" ")
    lines = [t for t in (first, last) if t]
    size = min(c.fit(d, t, 112, room, "ExtraBold").size for t in lines)
    top = y + h / 2 + 10 - (len(lines) * size * .92 + 104) / 2
    for i, t in enumerate(lines):
        d.text((x, top + (i + .5) * size * .92), t, font=c.font(size, "ExtraBold"), fill=G, anchor="lm")
    yy = top + len(lines) * size * .92 + 34
    for t, col in ((full(p["team"]), c.INK), (POSITIONS.get(p["pos"].upper(), ""), c.SOFT)):
        if t:
            d.text((x, yy), t, font=c.fit(d, t, 44, room, "SemiBold"), fill=col, anchor="lm")
            yy += 48


def draw(day, ranked, photo=None):
    known, p = logos.slugs(), ranked[0]
    a, b = day - timedelta(days=7), day - timedelta(days=1)
    span = f"{a:%B} {a.day} to " + (f"{b.day}" if a.month == b.month else f"{b:%B} {b.day}")
    im = Image.open(ROOT / "brand" / "background.png").convert("RGB")
    d = ImageDraw.Draw(im)
    k = Image.open(ROOT / "brand" / "volleydata_post.png").convert("RGBA")
    k = k.resize((600, round(k.height * 600 / k.width)), Image.LANCZOS)
    im.paste(k, ((c.W - 600) // 2, round(112 - k.height / 2)), k)
    mid = c.W / 2
    d.text((mid, 184), f"Player of the week, {span}", font=c.font(44, "SemiBold"), fill=c.INK, anchor="mm")

    def rule(y):
        d.line((c.M, y, c.W - c.M, y), fill=c.LINE, width=3)
    rule(222)
    if photo:
        _top_with_photo(im, d, p, known, photo)
    else:                                              # no headshot: the logo takes its place
        c._logo(im, p["team"], known, round(mid - 95), 338, 190)
        d.text((mid, 498), p["player"], font=c.fit(d, p["player"], 104, c.W - 2 * c.M - 20, "ExtraBold"), fill=G, anchor="mm")
        pos = POSITIONS.get(p["pos"].upper(), "")
        d.text((mid, 578), full(p["team"]) + (f", {pos.lower()}" if pos else ""), font=c.font(44, "SemiBold"), fill=c.SOFT, anchor="mm")
    setter, libero = _kind(p)
    stat = dict(Kills=f"{p['kills']:.0f}", Hitting=_hit(p), Aces=f"{p['aces']:.0f}", Blocks=f"{_blocks(p):.0f}",
                Digs=f"{p['digs']:.0f}", Assists=f"{p['assists']:.0f}")
    names = (["Assists", "Digs", "Blocks", "Aces", "Kills"] if setter else ["Digs", "Assists", "Aces"] if libero
             else ["Kills", "Hitting", "Aces", "Blocks", "Digs"])
    col = (c.W - 2 * c.M) / len(names)
    for i, n in enumerate(names):
        x = c.M + col * (i + .5)
        d.text((x, 676), stat[n], font=c.font(84, "ExtraBold"), fill=c.INK, anchor="mm")
        d.text((x, 736), n, font=c.font(34, "Medium"), fill=c.MUTE, anchor="mm")
    rule(780)
    ms = p["matches"][-4:]
    y = 826
    for x in ms:
        won = x["us"] > x["them"]
        d.text((c.M, y), "W" if won else "L", font=c.font(40, "ExtraBold"), fill=G if won else c.MUTE, anchor="lm")
        d.text((c.M + 48, y), f"{x['us']}-{x['them']} {'vs' if x['home'] else 'at'} {full(x['opp'])}", font=c.font(40, "SemiBold"),
               fill=c.INK, anchor="lm")
        d.text((c.W - c.M, y), _line(x, setter, libero), font=c.font(40, "Medium"), fill=c.SOFT, anchor="rm")
        y += 52
    top = max(y + 4, 972)
    rule(top)
    d.text((c.M, top + 36), "Also had a big week", font=c.font(34, "Medium"), fill=c.MUTE, anchor="lm")
    others = ranked[1:4]
    step = (1246 - top - 66) / max(2, len(others))
    for i, q in enumerate(others):
        yy = top + 66 + step * (i + .5) - 4
        c._logo(im, q["team"], known, c.M, yy, 46)
        t = _line(q, *_kind(q))
        room = c.W - 2 * c.M - 64 - d.textlength(t, font=c.font(38, "Medium")) - 24
        who = f"{q['player']}, {full(q['team'])}"
        d.text((c.M + 64, yy), who, font=c.fit(d, who, 38, room, "SemiBold"), fill=c.INK, anchor="lm")
        d.text((c.W - c.M, yy), t, font=c.font(38, "Medium"), fill=c.SOFT, anchor="rm")
    d.text((mid, 1274), "@volleydata", font=c.font(36, "SemiBold"), fill=c.MUTE, anchor="mm")
    return im


EXTRA = 50          # headshots saved for this many players, since Shay can pick someone outside the ten
COLS = ["player", "team", "position", "record", "kills", "hitting", "aces", "blocks", "digs", "assists", "matches"]


def _ranked(day, m, results, rows):
    listed = {r["team"] for r in read_csv(D / f"teams_{day.year}.csv")}
    return pick(day, rows or read_csv(D / "player_box.csv"), results, m, listed)


def candidates(day, m, results, folder, rows=None):
    """Saves the ten candidates for the week. The slide is made later, from the names Shay picks."""
    ranked = _ranked(day, m, results, rows)
    if len(ranked) < 10:
        return []
    headshots.save_all(day.year, list(dict.fromkeys((p["team"], p["player"]) for p in ten(ranked) + ranked[:EXTRA])))
    out = []
    for p in ten(ranked):
        w = sum(x["us"] > x["them"] for x in p["matches"])
        out.append(dict(player=p["player"], team=full(p["team"]), position=POSITIONS.get(p["pos"].upper(), p["pos"]),
                        record=f"{w}-{len(p['matches']) - w}", kills=int(p["kills"]), hitting=_hit(p), aces=int(p["aces"]),
                        blocks=int(_blocks(p)), digs=int(p["digs"]), assists=int(p["assists"]),
                        matches="; ".join(f"{'W' if x['us'] > x['them'] else 'L'} {x['us']}-{x['them']} "
                                          f"{'vs' if x['home'] else 'at'} {full(x['opp'])}" for x in p["matches"])))
    folder.mkdir(parents=True, exist_ok=True)
    write_csv(folder / "player_candidates.csv", out, COLS)
    return out


def final(day, m, results, folder, tags, names, rows=None):
    """The slide, from the names Shay picked: the winner first, then the others."""
    ranked, chosen = _ranked(day, m, results, rows), []
    for n in names:
        who, _, team = (x.strip().lower() for x in n.partition("/"))
        hits = [p for p in ranked if who in p["player"].lower() and team in full(p["team"]).lower()]
        if len(hits) != 1:
            raise SystemExit(f"{n!r} matches {len(hits)} players: " + ", ".join(f"{p['player']}/{full(p['team'])}" for p in hits[:8]))
        chosen += hits
    p = chosen[0]
    photo = headshots.path(day.year, p["team"], p["player"])
    if not photo.exists():
        photo = None
        print(f"NO HEADSHOT for {p['player']}: the slide shows the team logo instead. Tell Shay, he can send a photo to use.")
    else:
        print(f"HEADSHOT from the school's {day.year} roster page. Check on the slide that it is {p['player']} and is cropped well.")
    c.save([draw(day, chosen, photo)], folder, "player")
    extra = " and ".join(f"{q['player']} ({full(q['team'])})" for q in chosen[1:])
    n = len(p["matches"])
    (folder / "player_caption.txt").write_text(
        f"Player of the week: {p['player']}, {full(p['team'])}.\n\n{_line(p, *_kind(p))} in {n} match{'es' if n > 1 else ''}.\n\n"
        + (f"Also had a big week: {extra}.\n\n" if extra else "")
        + (f"Photo: {full(p['team'])} Athletics\n\n" if photo else "") + f"Who would you have picked?\n\n{tags}", encoding="utf-8")
    return chosen
