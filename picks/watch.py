"""Players to watch this weekend: one slide every Thursday, for Friday to Sunday.

Hitters are ranked by their kills a match this season, moved up for close matches (more sets, more kills) and
moved down a little against good blocking teams. On 11 weekends of 2026 the top five averaged 13.1 kills a match,
against 12.5 for the five best season averages, and did better 7 times. A small edge, and it could be luck. Box scores do not say who blocked whom, so blocking is the whole team's."""
import json
from collections import defaultdict
from datetime import date, timedelta
from itertools import product
from PIL import Image, ImageDraw
from . import cards as c, headshots, logos, players, positions
from .data import D, ROOT, read_csv, write_csv
from .sheet import full

G = "#00FF66"
SHOW, LIST, SAVED = 5, 10, 25           # on the slide, in the list Shay sees, and kept in case Shay picks someone else
MIN_MATCHES, MIN_KILLS = 3, 5
BASE, GAP, BLOCK = 1.138, -.0571, -.103     # share of his average: per 100 rating points between the teams, per block a set
COLS = ["on_slide", "player", "team", "position", "kills_a_match", "matches", "games", "flag", "reason"]


def due(day, cfg):
    first = date.fromisoformat(cfg["watch_first"])
    return day >= first and day.weekday() == 3 and day <= date(first.year, 5, 10)


def weekend(day):
    return [day + timedelta(days=i) for i in (1, 2, 3)]


def week_number(day, results):
    """Week 1 is the Monday to Sunday of the season's first match."""
    first = min((r["date"] for r in results if r["date"][:4] == str(day.year)), default=day.isoformat())
    monday = lambda d: d - timedelta(days=d.weekday())
    return (monday(day) - monday(date.fromisoformat(first))).days // 7 + 1


def _place(rows, key):
    """{thing: its place}, best first."""
    return {k: i for i, k in enumerate(sorted(rows, key=key), 1)}


def season(lines, listed, everyone):
    """{player: {stat: (place in the country, number)}} from this season's box scores, per set like the NCAA's own lists."""
    num = lambda v, *cols: sum(float(x[c]) for x in v for c in cols)
    played = {k: num(v, "sets") for k, v in lines.items()}
    most = defaultdict(float)
    for (t, _), n in played.items():
        most[t] = max(most[t], n)
    ours = {k: v for k, v in lines.items() if k[0] in listed}
    regular = [k for k, v in ours.items() if len(v) >= MIN_MATCHES and played[k] >= most[k[0]] * 2 / 3]
    kills = {k: num(lines[k], "kills") / played[k] for k in regular}
    swings = {k: num(lines[k], "attacks") for k in regular}
    table = dict(
        kills=kills, aces={k: num(lines[k], "aces") / played[k] for k in regular},
        blocks={k: (num(lines[k], "solos", "block_assists")) / played[k] for k in regular},
        hitting={k: (num(lines[k], "kills") - num(lines[k], "errors")) / swings[k] for k in regular if kills[k] >= 3 and swings[k]},
        both={k: sum(float(x["kills"]) >= 10 and float(x["digs"]) >= 10 for x in v) for k, v in ours.items()},
        total={k: num(v, "kills") for k, v in ours.items()},
        average={k: num(v, "kills") / len(v) for k, v in ours.items() if len(v) >= MIN_MATCHES},
        high={k: max(float(x["kills"]) for x in v) for k, v in ours.items()})
    out = defaultdict(dict)
    for stat, got in table.items():
        ordered = sorted((everyone if stat == "high" else got.values()), reverse=True)      # ties share the better place
        for k, v in got.items():
            out[k][stat] = ordered.index(v) + 1, v
    return out


def streak(mine, order, floor):
    """His matches in a row, up to the last one, with this many kills. A match without his name in it ends the count."""
    his, n = {x["gid"]: float(x["kills"]) for x in mine}, 0
    for gid in reversed(order):
        if his.get(gid, 0) < floor:
            break
        n += 1
    return n


def find(day, games, m, results, rows, totals, listed):
    """Every regular hitter with a match this weekend, best first, with the facts the reasons are made from."""
    year, today = str(day.year), day.isoformat()
    before = lambda r: r["date"][:4] == year and r["date"] < today
    past = {r["gid"]: r for r in results if r.get("gid") and before(r)}
    record = defaultdict(lambda: [0, 0])
    for r in results:
        if before(r):
            won = int(r["home_sets"]) > int(r["away_sets"])
            record[r["home"]][not won] += 1
            record[r["away"]][won] += 1
    lines, named, names = defaultdict(list), defaultdict(set), {}
    for r in rows:                      # the NCAA sends some box scores without names: those say nothing about who played
        if r["gid"] in past and r["player"].strip() and r["team"] in (past[r["gid"]]["home"], past[r["gid"]]["away"]):
            k = r["team"], players.key(r["player"])
            lines[k].append(r)
            named[r["team"]].add((r["date"], r["gid"]))
            names[k] = r["player"]
    blocks = defaultdict(list)
    for r in totals:
        if r["gid"] in past and float(r["sets"]) > 0:
            blocks[r["team"]].append((float(r["solos"]) + .5 * float(r["block_assists"]), float(r["sets"])))
    rate = lambda v: sum(b for b, _ in v) / sum(s for _, s in v)                        # blocks a set
    usual = rate([x for v in blocks.values() for x in v]) if blocks else 0
    block = lambda t: (rate(blocks[t]) - usual) * len(blocks[t]) / (len(blocks[t]) + 4) if blocks.get(t) else 0
    block_place = _place([t for t in blocks if t in listed and len(blocks[t]) >= MIN_MATCHES],
                         lambda t: -rate(blocks[t]))
    rated = _place([t for t in m.r if t in listed], lambda t: -m.r[t])
    mean = {k: sum(float(x["kills"]) for x in v) / len(v) for k, v in lines.items() if len(v) >= MIN_MATCHES and k[0] in listed}
    facts = season(lines, listed, [float(r["kills"]) for r in rows if r["gid"] in past])
    order = defaultdict(list)                           # each team's matches in order, with or without names
    for r in sorted(past.values(), key=lambda r: (r["date"], r["gid"])):
        order[r["home"]].append(r["gid"])
        order[r["away"]].append(r["gid"])
    last = {t: sorted(v)[-3:] for t, v in named.items()}
    out = []
    for k, avg in mean.items():
        t, mine = k[0], sorted(lines[k], key=lambda x: (x["date"], x["gid"]))
        his = [g for g in games if t in (g["home"], g["away"])]
        recent = {x["gid"]: x for x in mine}
        if avg < MIN_KILLS or not his or sum(gid in recent for _, gid in last[t]) < min(2, len(last[t])):
            continue
        g_out = []
        for g in sorted(his, key=lambda g: g["date"]):
            home = g["home"] == t
            opp, neutral = g["away"] if home else g["home"], int(g["neutral"]) == 1
            p = m.predict(g["home"], g["away"], neutral)
            g_out.append(dict(date=g["date"], opp=opp, where="vs" if home or neutral else "at", p=p if home else 1 - p,
                              gap=abs(m.diff(g["home"], g["away"], neutral)), block=block(opp),
                              block_place=block_place.get(opp), opp_record=record[opp], opp_rated=rated.get(opp)))
        n = len(g_out)
        score = avg * (BASE + GAP * sum(x["gap"] for x in g_out) / n / 100 + BLOCK * sum(x["block"] for x in g_out) / n)
        end = past[last[t][-1][1]]
        sets = int(end["home_sets"]) + int(end["away_sets"])
        in_last = recent.get(end["gid"])
        newest = max(r["date"] for r in results if before(r) and t in (r["home"], r["away"])) == end["date"]
        flag = ("the NCAA has no player names for his team's last match" if not newest else
                "missed his team's last match" if not in_last else
                "sat out part of his team's last match" if float(in_last["sets"]) < sets else "")
        tally = [x["pos"] for x in mine if x["pos"]]
        out.append(dict(
            team=t, player=names[k], pos=max(set(tally), key=tally.count) if tally else "", score=score, avg=avg, matches=len(mine),
            facts=facts[k], games=g_out, flag=flag, teams=len(blocks),
            last={c: float(in_last[c]) for c in ("kills", "errors", "attacks", "aces")} if in_last and newest else None,
            every=len(mine) if len(mine) == len(order[t]) and min(float(x["kills"]) for x in mine) >= 10 else 0,
            runs={str(n): streak(mine, order[t], n) for n in (20, 15)}))
    return sorted(out, key=lambda p: -p["score"])


def spread(ranked, n):
    """The best n with no two from the same match, so one match does not fill the slide."""
    out, used = [], set()
    for p in ranked:
        teams = {p["team"], *(g["opp"] for g in p["games"])}
        if not teams & used:
            out.append(p)
            used |= teams
        if len(out) == n:
            break
    return out


def _th(n):
    return f"{n}{'th' if 10 < n % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _pct(x):
    return f"{x:.3f}".replace("0.", ".", 1)


def _two(x):
    return f"{x:.2f}" if x >= 1 else f"{x:.2f}"[1:]


def reasons(p):
    """[(how good, kind, sentence)] that are true for him, the most impressive first (lowest number).

    Only about him: never his team, the other team or how close the match looks (Shay, 2026-12-30)."""
    out, f, last, country = [], p["facts"], p["last"], p["teams"] >= 30
    top = lambda stat, most: country and stat in f and f[stat][0] <= most
    if top("high", 5) and f["high"][1] >= 20:
        n, v = f["high"]
        out.append((n, "match", f"{v:.0f} kills in one match, {'the' if n == 1 else _th(n)} most by anyone this season."))
    elif "high" in f and f["high"][1] >= 20:
        out.append((9, "match", f"Had {f['high'][1]:.0f} kills in one match this season."))
    if top("average", 10):
        n, v = f["average"]
        out.append((n + .5, "average", f"Averaging {v:.1f} kills per match, " + ("the" if n == 1 else _th(n)) + " most in the country."))
    if top("total", 10):
        n, v = f["total"]
        out.append((n + 1, "total", f"{v:.0f} kills this season, " + ("the" if n == 1 else _th(n)) + " most in the country."))
    if p["every"] >= 5:
        out.append((6, "every", f"10+ kills in all {p['every']} of his matches."))
    for stat, words, extra in (("kills", "kills per set", 0), ("aces", "aces per set", .5), ("blocks", "blocks per set", .5)):
        if top(stat, 10):
            n, v = f[stat]
            out.append((n + extra, stat, f"Leads the country in {words}, with {_two(v)}." if n == 1
                        else f"{_th(n)} in the country in {words}, with {_two(v)}."))
    if top("hitting", 10):
        n, v = f["hitting"]
        out.append((n + 1, "hitting", f"Hitting {_pct(v)}, {'the' if n == 1 else _th(n)} best of anyone with 3+ kills per set."))
    if top("both", 5) and f["both"][1] >= 3:
        n, v = f["both"]
        out.append((n + 1, "both", f"10+ kills and 10+ digs in {v:.0f} matches" + (". Nobody has done it more." if n == 1 else " this season.")))
    if p["runs"]["20"] >= 2:
        out.append((4 - p["runs"]["20"], "run", f"20+ kills in {p['runs']['20']} straight matches."))
    elif p["runs"]["15"] >= 3:
        out.append((6 - p["runs"]["15"], "run", f"15+ kills in {p['runs']['15']} straight matches."))
    if last and last["attacks"]:
        hit = (last["kills"] - last["errors"]) / last["attacks"]
        if last["kills"] >= 20 or last["kills"] >= 14 and hit >= .5:
            out.append((3.5 if last["kills"] >= 25 or hit >= .5 else 5, "last", f"{last['kills']:.0f} kills" + (
                f" on {_pct(hit)} hitting" if hit >= .35 else "") + " in his last match."))
        if last["aces"] >= 5:
            out.append((4, "ace match", f"{last['aces']:.0f} aces in his last match."))
    out.append((20, "plain", f"Averaging {p['avg']:.1f} kills per match."))
    return sorted(out)


def give_reasons(chosen):
    """One each: the strongest set in which no two players share a kind, so the slide does not repeat itself."""
    empty = [p for p in chosen if not p.get("why")]
    best = min(product(*(reasons(p)[:7] for p in empty)),
               key=lambda pick: sum(r[0] for r in pick) + 6 * (len(pick) - len({r[1] for r in pick})))
    for p, r in zip(empty, best):
        p["why"] = r[2]


def photo(p, season):
    f = headshots.path(season, p["team"], p["player"])
    return f if f.exists() else None


def _picture(im, p, season, known, x, cy, size):
    """His headshot in a circle with the team logo on its top right, or the logo in the circle if there is no headshot."""
    shot = photo(p, season)
    r = headshots.circle(shot, size) if shot else headshots.logo_circle(p["team"], known, size)
    im.paste(r, (round(x), round(cy - size / 2)), r)
    g = headshots.sticker(p["team"], known, round(size * .5)) if shot else None
    if g:
        im.paste(g, (round(x + size * .87 - g.width / 2), round(cy - size * .34 - g.height / 2)), g)


def draw(week, chosen, season):
    im = Image.open(ROOT / "brand" / "background.png").convert("RGB")
    d, known = ImageDraw.Draw(im), logos.slugs()
    mid, wide, right = c.W / 2, c.W - 2 * c.M, c.W - c.M
    k = Image.open(ROOT / "brand" / "volleydata_post.png").convert("RGBA")
    k = k.resize((400, round(k.height * 400 / k.width)), Image.LANCZOS)
    im.paste(k, ((c.W - 400) // 2, round(98 - k.height / 2)), k)
    d.text((mid, 196), "PLAYERS TO WATCH", font=c.fit(d, "PLAYERS TO WATCH", 118, wide, "ExtraBold"), fill=c.INK, anchor="mm")
    d.text((mid, 290), "THIS WEEKEND", font=c.font(76, "ExtraBold"), fill=c.INK, anchor="mm")
    d.text((mid, 358), f"Week {week}", font=c.font(44, "SemiBold"), fill=G, anchor="mm")
    top, h, x, small = 398, 169, c.M + 166, c.font(34, "SemiBold")
    for i, p in enumerate(chosen):
        y = top + i * h
        d.line((c.M, y, right, y), fill=c.LINE, width=3)
        _picture(im, p, season, known, c.M, y + h / 2 + 2, 132)
        games, pos = p["games"][:2], positions.code(p["pos"]) or ""
        text = [f"{g['where']} {full(g['opp'])}" for g in games]
        f = c.font(min(c.fit(d, t, 36, 330, "SemiBold").size for t in text), "SemiBold")
        room = right - x - max(d.textlength(t, font=f) for t in text) - 62 - d.textlength(pos, font=small) - 40
        name = c.fit(d, p["player"], 62, room, "ExtraBold")
        d.text((x, y + 76), p["player"], font=name, fill=G, anchor="ls")
        d.text((x + d.textlength(p["player"], font=name) + 14, y + 76), pos, font=small, fill=c.MUTE, anchor="ls")
        for j, (g, t) in enumerate(zip(games, text)):               # the opponent, then the day in its own column
            gy = y + (76 if len(games) == 1 else 50 + 42 * j)
            d.text((right - 62, gy), t, font=f, fill=c.SOFT, anchor="rs")
            d.text((right, gy), f"{date.fromisoformat(g['date']):%a}", font=small, fill=c.MUTE, anchor="rs")
        d.text((x, y + 126), p["why"], font=c.fit(d, p["why"], 26, right - x, "Medium"), fill=c.SOFT, anchor="ls")
    d.text((mid, 1274), "@volleydata", font=c.font(32, "SemiBold"), fill=c.MUTE, anchor="mm")
    return im


def save(folder, week, chosen, tags, season):
    give_reasons(chosen)
    for p in chosen:
        if not photo(p, season):
            print(f"NO HEADSHOT for {p['player']} ({full(p['team'])}): his team logo is in the circle. To use a photo, save it as "
                  f"{headshots.path(season, p['team'], p['player']).relative_to(ROOT)}")
    c.save([draw(week, chosen, season)], folder, "watch")
    who = ", ".join(f"{p['player']} ({full(p['team'])})" for p in chosen)
    n = {5: "Five"}.get(len(chosen), str(len(chosen)))
    credit = ", ".join(dict.fromkeys(full(p["team"]) for p in chosen if photo(p, season)))
    credit = f"Photos: {credit} Athletics\n\n" if credit else ""
    (folder / "watch_caption.txt").write_text(
        f"{n} players I'm watching this weekend. Who did I miss?\n\n{who}\n\n{credit}{tags}", encoding="utf-8")


def make(day, games, m, results, folder, tags, rows=None, totals=None, look_up=True):
    """The slide, its caption, and a list with a few more names. Returns the players on the slide."""
    listed = {r["team"] for r in read_csv(D / f"teams_{day.year}.csv")}
    ranked = find(day, games, m, results, players.fill_names(rows or read_csv(D / "player_box.csv")), totals or read_csv(D / "team_box.csv"), listed)
    if len(spread(ranked, SHOW)) < SHOW:
        return []
    kept = list({(p["team"], p["player"]): p for p in spread(ranked, LIST) + ranked[:SAVED]}.values())
    if look_up:
        try:
            positions.update(day.year, [(p["team"], p["player"]) for p in kept], day)
        except Exception as e:                          # the NCAA's positions still work
            print(f"  roster positions problem, carrying on: {e!r}")
        headshots.save_all(day.year, [(p["team"], p["player"]) for p in kept])
    known = positions.table(day.year)
    for p in kept:
        p["pos"] = known.get((p["team"], players.key(p["player"])), p["pos"])
    folder.mkdir(parents=True, exist_ok=True)
    week = week_number(day, results)
    (folder / "watch_players.json").write_text(json.dumps(dict(season=day.year, week=week, players=kept), indent=1))
    chosen, more = spread(ranked, SHOW), spread(ranked, LIST)[SHOW:]
    save(folder, week, chosen, tags, day.year)
    write_csv(folder / "watch_candidates.csv", [
        dict(on_slide="yes" if p in chosen else "", player=p["player"], team=full(p["team"]),
             position=positions.code(p["pos"]) or p["pos"], kills_a_match=f"{p['avg']:.1f}", matches=p["matches"],
             games="; ".join(f"{date.fromisoformat(g['date']):%a} {g['where']} {full(g['opp'])}" for g in p["games"]),
             flag=p["flag"], reason=p.get("why") or reasons(p)[0][2]) for p in chosen + more], COLS)
    return chosen


def final(folder, tags, names):
    """The slide again, with the names Shay wants, in that order. "Name=reason" uses his own words for the reason."""
    saved = json.loads((folder / "watch_players.json").read_text())
    chosen = []
    for n in names:
        n, _, why = n.partition("=")
        who, _, team = (x.strip().lower() for x in n.partition("/"))
        hits = [p for p in saved["players"] if who in p["player"].lower() and team in full(p["team"]).lower()]
        if len(hits) != 1:
            raise SystemExit(f"{n!r} matches {len(hits)} of the saved players: " +
                             ", ".join(f"{p['player']}/{full(p['team'])}" for p in hits or saved["players"]))
        chosen.append(dict(hits[0], why=why.strip()))
    if not 1 <= len(chosen) <= SHOW:
        raise SystemExit(f"the slide fits 1 to {SHOW} players")
    save(folder, saved["week"], chosen, tags, saved["season"])
    return chosen
