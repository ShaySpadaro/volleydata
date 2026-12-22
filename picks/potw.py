"""Player of the week: one slide every Monday for the Monday to Sunday before it."""
from collections import defaultdict
from datetime import timedelta
from PIL import Image, ImageDraw
from . import cards as c, logos, players
from .data import D, ROOT, read_csv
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
    # the winner needs at least one win; players without one can still make the "big week" list
    out.sort(key=lambda p: -p["score"])
    first = next((p for p in out if any(x["us"] > x["them"] for x in p["matches"])), None)
    return [first] + [p for p in out if p is not first] if first else []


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
    return setter, not setter and p["digs"] > p["kills"]


def draw(day, ranked):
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
    step = (1246 - top - 66) / 3
    for i, q in enumerate(ranked[1:4]):
        yy = top + 66 + step * (i + .5) - 4
        c._logo(im, q["team"], known, c.M, yy, 46)
        t = _line(q, *_kind(q))
        room = c.W - 2 * c.M - 64 - d.textlength(t, font=c.font(38, "Medium")) - 24
        who = f"{q['player']}, {full(q['team'])}"
        d.text((c.M + 64, yy), who, font=c.fit(d, who, 38, room, "SemiBold"), fill=c.INK, anchor="lm")
        d.text((c.W - c.M, yy), t, font=c.font(38, "Medium"), fill=c.SOFT, anchor="rm")
    d.text((mid, 1274), "@volleydata", font=c.font(36, "SemiBold"), fill=c.MUTE, anchor="mm")
    return im


def make(day, m, results, folder, tags, rows=None):
    listed = {r["team"] for r in read_csv(D / f"teams_{day.year}.csv")}
    ranked = pick(day, rows or read_csv(D / "player_box.csv"), results, m, listed)
    if len(ranked) < 4:
        return None
    p = ranked[0]
    c.save([draw(day, ranked)], folder, "player")
    extra = ", ".join(f"{q['player']} ({full(q['team'])})" for q in ranked[1:4])
    (folder / "player_caption.txt").write_text(
        f"Player of the week: {p['player']}, {full(p['team'])}.\n\n{_line(p, *_kind(p))} in {len(p['matches'])} "
        f"match{'es' if len(p['matches']) > 1 else ''}.\n\nAlso had a big week: {extra}.\n\nWho did the algorithm miss?\n\n{tags}",
        encoding="utf-8")
    return ranked[:6]
