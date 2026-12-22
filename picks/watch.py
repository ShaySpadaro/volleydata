"""Players to watch this weekend: one slide every Thursday, for Friday to Sunday.

Hitters are ranked by their kills a match this season, moved up for close matches (more sets, more kills) and
moved down a little against good blocking teams. On 11 weekends of 2026 the top five averaged 13.1 kills a match,
against 12.5 for the five best season averages, and did better 7 times. A small edge, and it could be luck. Box scores do not say who blocked whom, so blocking is the whole team's."""
import json
from collections import defaultdict
from datetime import date, timedelta
from PIL import Image, ImageDraw
from . import cards as c, logos, players, positions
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
    kill_place = _place(mean, lambda k: -mean[k])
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
        attacks = sum(float(x["attacks"]) for x in mine)
        tally = [x["pos"] for x in mine if x["pos"]]
        out.append(dict(
            team=t, player=names[k], pos=max(set(tally), key=tally.count) if tally else "", score=score, avg=avg, matches=len(mine),
            place=kill_place[k], games=g_out, flag=flag, record=record[t], rated=rated.get(t), teams=len(block_place),
            hitting=(sum(float(x["kills"]) - float(x["errors"]) for x in mine) / attacks) if attacks else 0,
            last=float(in_last["kills"]) if in_last and newest else 0,
            run=[float(x["kills"]) for x in mine[-3:]] if in_last and newest else []))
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


NUMBERS = {2: "two", 3: "three", 4: "four", 5: "five", 10: "ten"}


def reasons(p):
    """[(kind, sentence)] that are true for him, the most interesting first."""
    out, us, twice = [], full(p["team"]), len(p["games"]) > 1
    n_teams, two_same = p["teams"], twice and len({g["opp"] for g in p["games"]}) == 1
    main = min(p["games"], key=lambda g: g["gap"])                      # his closest match
    opp = full(main["opp"])
    w, l = p["record"]
    if w >= 5 and l == 0 and .1 < main["p"] < .8:
        out.append(("unbeaten", f"{us} is still undefeated, and {opp} can end that."))
    if main["opp_record"][0] >= 5 and main["opp_record"][1] == 0 and .1 < main["p"]:
        out.append(("unbeaten", f"{opp} is still undefeated. He can help end that."))
    hard = min(p["games"], key=lambda g: g["block_place"] or 999)
    if n_teams >= 30:
        for top in (3, 5, 10):
            if 1 < p["place"] <= top and (hard["block_place"] or 999) <= top:
                out.append(("block", f"A top {NUMBERS[top]} scorer against a top {NUMBERS[top]} blocking team."))
                break
    if p["place"] == 1:
        out.append(("leader", "Nobody averages more kills" + (", and he plays twice." if twice else ".")))
    if p["last"] >= 20:
        out.append(("last", f"He just had {p['last']:.0f} kills in a match. " +
                    (f"{opp} gets him twice." if two_same else f"{full(p['games'][0]['opp'])} gets him next.")))
    if p["rated"] and main["opp_rated"] and max(p["rated"], main["opp_rated"]) <= 10:
        out.append(("top", f"{us} and {opp} are both in my top ten."))
    soft = n_teams >= 30 and (main["block_place"] or 0) > n_teams * .75
    if .45 <= main["p"] <= .55:
        out.append(("close", f"Close to a coin flip, and {opp} doesn't block much." if soft
                    else f"{us} against {opp} is close to a coin flip."))
    if len(p["run"]) == 3 and min(p["run"]) >= 15:
        out.append(("run", f"At least {min(p['run']):.0f} kills in three straight matches."))
    if p["hitting"] >= .4 and p["matches"] >= 4:
        out.append(("hitting", f"He's hitting {p['hitting']:.3f} this season.".replace("0.", ".", 1)))
    if n_teams >= 30 and (hard["block_place"] or 999) <= 10:
        out.append(("block", f"{full(hard['opp'])} is one of the ten best blocking teams."))
    if soft:
        out.append(("soft", f"{opp} doesn't block much."))
    if main["p"] <= .3:
        out.append(("dog", f"{us} needs a big night from him to beat {opp}."))
    if 1 < p["place"] <= 10:
        out.append(("leader", "One of the top ten in the country in kills per match."))
    out.append(("average", f"He's averaging {p['avg']:.1f} kills per match."))
    return out


def give_reasons(chosen):
    """One each. No kind is used twice while there is another choice, so the slide does not repeat itself."""
    used = set()
    for p in chosen:
        if p.get("why"):
            continue
        have = reasons(p)
        kind, p["why"] = next((r for r in have if r[0] not in used), have[-1])
        used.add(kind)


def draw(week, chosen):
    im = Image.open(ROOT / "brand" / "background.png").convert("RGB")
    d, known = ImageDraw.Draw(im), logos.slugs()
    mid, wide, right = c.W / 2, c.W - 2 * c.M, c.W - c.M
    k = Image.open(ROOT / "brand" / "volleydata_post.png").convert("RGBA")
    k = k.resize((400, round(k.height * 400 / k.width)), Image.LANCZOS)
    im.paste(k, ((c.W - 400) // 2, round(98 - k.height / 2)), k)
    d.text((mid, 196), "PLAYERS TO WATCH", font=c.fit(d, "PLAYERS TO WATCH", 118, wide, "ExtraBold"), fill=c.INK, anchor="mm")
    d.text((mid, 290), "THIS WEEKEND", font=c.font(76, "ExtraBold"), fill=c.INK, anchor="mm")
    d.text((mid, 358), f"Week {week}", font=c.font(44, "SemiBold"), fill=G, anchor="mm")
    top, h, x, small = 398, 169, c.M + 154, c.font(34, "SemiBold")
    for i, p in enumerate(chosen):
        y = top + i * h
        d.line((c.M, y, right, y), fill=c.LINE, width=3)
        c._logo(im, p["team"], known, c.M, y + h / 2, 124)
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


def save(folder, week, chosen, tags):
    give_reasons(chosen)
    c.save([draw(week, chosen)], folder, "watch")
    who = ", ".join(f"{p['player']} ({full(p['team'])})" for p in chosen)
    n = {5: "Five"}.get(len(chosen), str(len(chosen)))
    (folder / "watch_caption.txt").write_text(
        f"{n} players I'm watching this weekend. Who did I miss?\n\n{who}\n\n{tags}", encoding="utf-8")


def make(day, games, m, results, folder, tags, rows=None, totals=None, look_up=True):
    """The slide, its caption, and a list with a few more names. Returns the players on the slide."""
    listed = {r["team"] for r in read_csv(D / f"teams_{day.year}.csv")}
    ranked = find(day, games, m, results, rows or read_csv(D / "player_box.csv"), totals or read_csv(D / "team_box.csv"), listed)
    if len(spread(ranked, SHOW)) < SHOW:
        return []
    kept = list({(p["team"], p["player"]): p for p in spread(ranked, LIST) + ranked[:SAVED]}.values())
    if look_up:
        try:
            positions.update(day.year, [(p["team"], p["player"]) for p in kept], day)
        except Exception as e:                          # the NCAA's positions still work
            print(f"  roster positions problem, carrying on: {e!r}")
    known = positions.table(day.year)
    for p in kept:
        p["pos"] = known.get((p["team"], players.key(p["player"])), p["pos"])
    folder.mkdir(parents=True, exist_ok=True)
    week = week_number(day, results)
    (folder / "watch_players.json").write_text(json.dumps(dict(week=week, players=kept), indent=1))
    chosen, more = spread(ranked, SHOW), spread(ranked, LIST)[SHOW:]
    save(folder, week, chosen, tags)
    write_csv(folder / "watch_candidates.csv", [
        dict(on_slide="yes" if p in chosen else "", player=p["player"], team=full(p["team"]),
             position=positions.code(p["pos"]) or p["pos"], kills_a_match=f"{p['avg']:.1f}", matches=p["matches"],
             games="; ".join(f"{date.fromisoformat(g['date']):%a} {g['where']} {full(g['opp'])}" for g in p["games"]),
             flag=p["flag"], reason=p.get("why") or reasons(p)[0][1]) for p in chosen + more], COLS)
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
    save(folder, saved["week"], chosen, tags)
    return chosen
