"""Builds the VolleyData website from the files the daily bot already saves.

    python site/build.py [OUT]            default OUT is site/dist
    python site/build.py --public [OUT]   the version for volleydata.app, with what Google and link previews need

It only reads data/. It never changes the bot's files. To add a blog post, put a .md file in site/posts/
(copy the first lines of an existing one; "time" is when it went live, in US Eastern) and build again."""
import base64, html, io, json, re, shutil, sys
from datetime import date, timedelta
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
SHOW_AVCA = True       # AVCA coaches poll ranks on volleydata.app. Set to False to take them all off (say, if the AVCA objects)
sys.path.insert(0, str(HERE.parent))
from picks import cards, colors, data, logos, model, players, sheet          # noqa: E402
from picks.data import D, read_csv                           # noqa: E402

SEASON = 2027
URL = "https://volleydata.app"
SHOWN = 10                                                   # blog entries open on the homepage
SHORT_SCHEDULE = {"Barry"}                                   # shown with a *, like on the posted slides


_logo = logos.path                                           # site/logos has the ones the bot hasn't saved yet
def logo_path(team, known, dark=False):
    p = HERE / "logos" / (team.lower() + ".png")
    return _logo(team, known, dark) or (p if p.exists() else None)
logos.path = logo_path


def small(src, box):
    """A logo as text, so all of them load in one file."""
    im, buf = Image.open(src).convert("RGBA"), io.BytesIO()
    im.thumbnail(box, Image.LANCZOS)
    im.save(buf, "WEBP", quality=88)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()


def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    return re.sub(r"\[(.+?)\]\(((?:https?://|#)[^)\s\"]+)\)", r'<a href="\2">\1</a>', t)


def markdown(text):
    """Paragraphs, ## headings, - lists, **bold**, [links](url), ![what it shows](chart.svg)
    and "~ " for a faint grey line, like photo credits at the end."""
    out = []
    for b in re.split(r"\n\s*\n", text.strip()):
        if b.startswith("## "):
            out.append(f"<h2>{inline(b[3:])}</h2>")
        elif b.startswith("- "):
            out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in re.split(r"\n- ", b[2:])) + "</ul>")
        elif m := re.fullmatch(r"!\[(.+?)\]\(([\w-]+\.svg)\)", b):       # a chart from site/charts
            out.append(f'<figure aria-label="{html.escape(m[1])}">{(HERE / "charts" / m[2]).read_text(encoding="utf-8").strip()}</figure>')
        elif b.startswith("~ "):
            out.append(f'<p class="faint">{inline(b[2:])}</p>')
        else:
            out.append(f"<p>{inline(b)}</p>")
    return "".join(out)


def posts():
    out = []
    for p in (HERE / "posts").glob("*.md"):
        head, body = p.read_text(encoding="utf-8").split("\n\n", 1)
        meta = dict(line.split(": ", 1) for line in head.splitlines())
        out.append(dict(id=p.stem, **meta, body=markdown(body)))
    return sorted(out, key=lambda p: p["date"], reverse=True)


def exhibitions():
    """{(date, both teams)} of the matches that are left out everywhere on the site. site/exhibitions.py finds them on the schools'
    schedule pages, and rows can be typed in. Only that exact date, so the same teams can play for real the next day."""
    return {(r["date"], frozenset((r["team"], r["opponent"]))) for r in read_csv(HERE / "exhibitions.csv")}


def official(rows, a="away", b="home"):
    skip = exhibitions()
    return [r for r in rows if (r["date"], frozenset((r[a], r[b]))) not in skip]


def avca():
    """(date, {team: rank}) of the newest AVCA coaches poll in site/avca_poll.csv, typed in by hand. National Collegiate Men, D1 and D2."""
    rows = read_csv(HERE / "avca_poll.csv")
    last = max((r["date"] for r in rows), default=None)
    return last, {r["team"]: int(r["rank"]) for r in rows if r["date"] == last}


def rankings(results):
    """The preseason ranking as posted on Dec 28, until matches are played. Then the bot's live ratings."""
    pre = json.loads((HERE / "preseason_2027.json").read_text())
    conf = {r["team"]: r["conference"] for r in read_csv(D / f"conferences_{SEASON}.csv")}
    div = {r["team"]: r["division"] for r in read_csv(D / f"teams_{SEASON}.csv")}
    rows = {r["team"]: dict(team=r["team"], rank=i, pre=i, pts=r["pts"], proj=[r["w"], r["l"]] if r["w"] is not None else None,
                            star=r["team"] in SHORT_SCHEDULE, sos=r["sos"], back=r["back"], rec=None)
            for i, r in enumerate(pre, 1)}
    now = read_csv(D / "rankings.csv")
    live = any(int(r["matches_this_season"]) for r in now)
    if live:
        raw = {cards.name(t): t for t in div}
        rec, _ = sheet.records(results, data.now_et().date() + timedelta(days=1))
        blank = dict(pre=None, proj=None, star=False, sos=None, back=None)
        rows = {t: {**blank, **rows.get(t, {}), "team": t, "rank": int(r["rank"]), "pts": int(r["rating"]),
                    "rec": list(rec.get(t, (0, 0)))}
                for r in now for t in [raw.get(r["team"], r["team"])]}
    return live, [{**r, "conf": conf.get(t, ""), "div": div.get(t, "")} for t, r in rows.items()]


def picks():
    known, palette, out = logos.slugs(), colors.table(), []
    for r in official(read_csv(D / "picks.csv")):
        a, h = colors.pair(r["away"], r["home"], palette, known)
        out.append(dict(date=r["date"], time=r["time"], away=r["away"], home=r["home"], neutral=int(r["neutral"]),
                        p=float(r["p_home"]), at=r["made_at"], gid=r["gid"], ca=a, ch=h, hit=None if r["hit"] == "" else r["hit"] == "True",
                        sets=[int(r["away_sets"]), int(r["home_sets"])] if r["home_sets"] else None))
    return out


# Where the schools' schedules have the place wrong or disagree. (date, teams): home team, or None for a neutral court.
# Checked against the schools' pages on 2027-01-01. Northern Ky.'s opponents were all saved as neutral: four of them (CSUN, Ohio St.,
# Loyola Chicago, Lewis) list it in their own gym, and Northern Ky. lists the others as away matches too.
SITES = {(d, frozenset((a, b))): home for d, a, b, home in (
    ("2027-01-08", "CUI", "CSUN", None), ("2027-01-09", "CUI", "UC Irvine", None),
    ("2027-01-08", "NJIT", "UC Santa Barbara", "UC Santa Barbara"), ("2027-01-09", "Pacific", "UC Santa Barbara", "UC Santa Barbara"),
    ("2027-01-16", "Ohio St.", "Southern California", None), ("2027-01-17", "Ohio St.", "Stanford", None),              # Anaheim
    ("2027-01-22", "Long Beach St.", "Fort Valley St.", None),                                                          # at Penn State
    ("2027-03-18", "Ohio St.", "Lindenwood", None),                                                                     # Edwardsville, Ill.
    ("2027-03-26", "North Greenville", "NJIT", None),                                                                   # Fairfax, Va.
    ("2027-01-15", "Northern Ky.", "CSUN", "CSUN"), ("2027-01-17", "Northern Ky.", "UC San Diego", "UC San Diego"),
    ("2027-02-11", "Northern Ky.", "Ball St.", "Ball St."), ("2027-02-12", "Northern Ky.", "Purdue Fort Wayne", "Purdue Fort Wayne"),
    ("2027-02-26", "Northern Ky.", "Queens (NC)", "Queens (NC)"), ("2027-02-27", "Northern Ky.", "Queens (NC)", "Queens (NC)"),
    ("2027-04-01", "Northern Ky.", "Ohio St.", "Ohio St."), ("2027-04-08", "Northern Ky.", "Loyola Chicago", "Loyola Chicago"),
    ("2027-04-09", "Northern Ky.", "Lewis", "Lewis"))}
# Listed by one school only, and the other schools' pages show it isn't so. (date, team that lists it, opponent)
DROP = {("2027-01-21", "Penn St.", "Merrimack"),             # Fort Valley St. took this spot: its page and Long Beach St.'s say so, Merrimack doesn't list it
        ("2027-02-12", "UC Merced", "Manhattan")}            # it's Feb 19: Manhattan's schedule, and it plays at Stanford the day before
ADD = [("2027-01-21", "Fort Valley St.", "away", "Penn St."), ("2027-03-13", "Penn St.", "neutral", "Fort Valley St.")]
# Left off until the schools agree. A match the bot has a pick or result for shows anyway. Take a line out once it's confirmed.
UNSURE = {(d, frozenset((a, b))) for d, a, b in (
    ("2027-01-21", "Penn St.", "Fort Valley St."),           # Penn St.'s page says Merrimack
    ("2027-02-04", "Barry", "American Int'l"), ("2027-02-04", "Barry", "Merrimack"),                                   # two places, one day
    ("2027-02-12", "Kentucky St.", "Quincy"), ("2027-02-12", "Kentucky St.", "Barry"), ("2027-02-13", "Kentucky St.", "Missouri S&T"),   # in Quincy, or
    ("2027-02-12", "Kentucky St.", "King (TN)"), ("2027-02-13", "Kentucky St.", "King (TN)"), ("2027-02-13", "Kentucky St.", "Brescia"),  # at home
    ("2027-02-15", "D'Youville", "Roberts Wesleyan"),        # not on Roberts Wesleyan's page
    ("2027-02-25", "Vanguard", "UMES"), ("2027-02-26", "Vanguard", "UMES"))}                                          # UMES doesn't list them
# One school, two spellings
NAMES = {"Monroe University": "Monroe", "Spartanburg Methodist College": "Spartanburg Methodist", "Eureka College": "Eureka",
         "Johnson University - Tennesee": "Johnson University"}


def scheduled(teams):
    """Every 2027 match once, from the schools' schedules. Both schools usually list it, now and then a day or two apart."""
    rows = {}
    for r in official(read_csv(D / f"schedule_{SEASON}.csv"), "team", "opponent"):
        if (r["date"], r["team"], r["opponent"]) not in DROP:
            rows[r["date"], r["team"], NAMES.get(r["opponent"], r["opponent"])] = r["site"]
    for d, t, site, o in ADD:
        if (d, t, o) not in rows and (d, o, t) not in rows:  # until a new schedule file has it
            rows[d, t, o] = site
    used, out = set(), []
    for (d, t, o), site in sorted(rows.items(), key=lambda x: (x[0][0], x[1] != "home", x[0][1])):
        if (d, t, o) in used:
            continue
        used.add((d, t, o))
        other = (d, o, t) if (d, o, t) in rows else None
        if not other and o in teams:                          # the same match under a slightly different date
            near = [(x, o, t) for x in (str(date.fromisoformat(d) + timedelta(days=i)) for i in (1, -1, 2, -2, 3))
                    if (x, o, t) in rows and (x, o, t) not in used and (x, t, o) not in rows]
            other = near[0] if near else None
        theirs = rows[other] if other else None
        if other:
            used.add(other)
            if theirs == "home":
                d = other[0]                                  # the home school's date wins
        if site == "neutral" or theirs == "neutral" or site == theirs:
            home = None
        else:
            home = t if site == "home" else o
        home = SITES.get((d, frozenset((t, o))), home)
        h = home or max(t, o)
        if (d, frozenset((t, o))) not in UNSURE:
            out.append(dict(date=d, away=o if h == t else t, home=h, neutral=int(home is None)))
    return sorted(out, key=lambda g: g["date"])


def season(made, results, teams):
    """The schedule, with the bot's picks and the results put in place of the listed matches."""
    left, out = scheduled(teams), []
    def take(day, pair):
        for g in left:
            if {g["away"], g["home"]} == pair and abs((date.fromisoformat(g["date"]) - date.fromisoformat(day)).days) <= 1:
                left.remove(g)
                return
    for i, p in enumerate(made):
        take(p["date"], {p["away"], p["home"]})
        out.append(dict(date=p["date"], away=p["away"], home=p["home"], neutral=p["neutral"], pick=i, gid=p["gid"]))
    have = {(p["date"], frozenset((p["away"], p["home"]))) for p in made}
    for r in results:
        if r["date"][:4] == str(SEASON) and (r["date"], frozenset((r["away"], r["home"]))) not in have and {r["away"], r["home"]} & teams:
            take(r["date"], {r["away"], r["home"]})
            out.append(dict(date=r["date"], away=r["away"], home=r["home"], neutral=int(r["neutral"] or 0),
                            sets=[int(r["away_sets"]), int(r["home_sets"])], gid=r.get("gid")))
    return sorted(out + left, key=lambda g: g["date"])


def box_scores(games, spots):
    """{date: {"away|home|n": match}} for every match with set scores or a box score. n counts same-day rematches from 0.
    sets: [[away, home] points]. totals and players: [away, home]. spots: {(team, name key): position} from the rosters."""
    lines, totals = {}, {}
    for r in players.fill_names(read_csv(D / "player_box.csv")):
        if r["date"][:4] == str(SEASON):
            lines.setdefault(r["gid"], {}).setdefault(r["team"], []).append(r)
    for r in read_csv(D / "team_box.csv"):
        if r["date"][:4] == str(SEASON):
            totals.setdefault(r["gid"], {})[r["team"]] = r
    points = {r["gid"]: r for r in read_csv(D / "set_scores.csv") if r["date"][:4] == str(SEASON)}
    hit = lambda k, e, a: round((k - e) / a, 3) if a else None

    def total(r):
        v = {k: int(r[k] or 0) for k in r if k not in ("date", "gid", "team")}
        return [v["kills"], v["errors"], v["attacks"], hit(v["kills"], v["errors"], v["attacks"]), v["assists"], v["aces"],
                v["serve_errors"], v["digs"], v["solos"] + v["block_assists"] / 2, v["rec_errors"]]

    def player(r):
        v = {k: int(r[k] or 0) for k in players.PLAYER_NUMS}
        who = called(r).strip()
        return [r["number"], who or f"No. {r['number']}" if r["number"] else who or "No name", position(spots.get((r["team"], players.key(who))) or r["pos"]),
                v["sets"], v["kills"], v["errors"], v["attacks"], hit(v["kills"], v["errors"], v["attacks"]), v["assists"], v["digs"],
                v["solos"] + v["block_assists"], v["aces"], v["serve_errors"]]

    out, count = {}, {}
    for g in games:
        k = (g["date"], g["away"], g["home"])
        n = count[k] = count.get(k, -1) + 1
        gid, pair = g.get("gid"), (g["away"], g["home"])
        if not gid:
            continue
        m, p = {}, points.get(gid)
        if p and {p["home"], p["away"]} == set(pair):
            s = [[int(x) for x in v.split("-")] for v in p["sets"].split()]      # saved with the home team first
            m["sets"] = s if p["home"] == g["away"] else [[a, h] for h, a in s]
        if all(t in totals.get(gid, {}) for t in pair):
            m["totals"] = [total(totals[gid][t]) for t in pair]
        if all(t in lines.get(gid, {}) for t in pair):
            m["players"] = [[player(r) for r in sorted(lines[gid][t], key=lambda r: int(r["number"] or 999)) if int(r["sets"] or 0)] for t in pair]
        if m:
            g["box"] = 1
            out.setdefault(g["date"], {})[f"{g['away']}|{g['home']}|{n}"] = m
    return out


def leaders(games, squads, made, show=5):
    """Each team's leaders this season, for matches still to come. {team: dict(
    box=matches with a box score, played=matches played, last=[[date, opponent, 1 if away]] the last few with a box score,
    top=[the leaders in kills, assists, digs, blocks, aces])}. More than one leader means a tie.
    Everything is for the whole season except the match by match part, which is only the last few.
    Leader: [name, number, matches, sets, total, hitting, [total in each of the last matches, None if he didn't play]]."""
    by = {g["gid"]: g for g in games if g.get("gid")}
    rows, played = {}, {}
    for r in players.fill_names(read_csv(D / "player_box.csv")):
        if r["gid"] in by and r["date"][:4] == str(SEASON):
            who = called(r).strip()
            name = squads.get(r["team"], {}).get("who", {}).get(players.key(who), who) or f"No. {r['number']}"
            n = {k: int(r[k] or 0) for k in players.PLAYER_NUMS}
            n["number"], n["all"] = r["number"], [n["kills"], n["assists"], n["digs"], n["solos"] + n["block_assists"], n["aces"]]
            rows.setdefault(r["team"], {}).setdefault(name, {})[r["gid"]] = n
    for g in games:
        if g.get("sets") or g.get("pick") is not None and made[g["pick"]]["sets"]:
            for t in (g["away"], g["home"]):
                played[t] = played.get(t, 0) + 1
    out = {}
    for t, squad in rows.items():
        gids = sorted({x for v in squad.values() for x in v}, key=lambda x: (by[x]["date"], x))
        last, listed = gids[-show:], {p[1]: p[0] for p in squads.get(t, {}).get("rows", [])}
        top = []
        for i in range(5):
            sums = {name: sum(n["all"][i] for n in v.values()) for name, v in squad.items()}
            best = []
            for name in sorted(k for k, v in sums.items() if v and v == max(sums.values())):
                v = squad[name]
                a = sum(n["attacks"] for n in v.values())
                hit = round(sum(n["kills"] - n["errors"] for n in v.values()) / a, 3) if i == 0 and a else None
                best.append([name, listed.get(name) or list(v.values())[-1]["number"], sum(n["sets"] > 0 for n in v.values()),
                             sum(n["sets"] for n in v.values()), sums[name], hit, [v[x]["all"][i] if x in v and v[x]["sets"] else None for x in last]])
            top.append(best)
        out[t] = dict(box=len(gids), played=played.get(t, 0), top=top,
                      last=[[by[x]["date"], *((by[x]["home"], 1 - by[x]["neutral"]) if by[x]["away"] == t else (by[x]["away"], 0))] for x in last])
    return out


def team_stats(games):
    """{team: [matches, hitting, opponents' hitting, then per set: kills, assists, aces, blocks, digs, serve errors, reception errors]}"""
    gids, box, out = {g["gid"] for g in games if g.get("gid")}, {}, {}
    for r in read_csv(D / "team_box.csv"):
        if r["gid"] in gids and r["date"][:4] == str(SEASON):
            box.setdefault(r["gid"], []).append({k: r[k] if k in ("date", "gid", "team") else float(r[k] or 0) for k in r})
    for pair in box.values():
        if len(pair) == 2:
            for me, them in (pair, pair[::-1]):
                t = out.setdefault(me["team"], [0] * 15)
                add = [1, me["sets"], me["kills"], me["errors"], me["attacks"], me["assists"], me["aces"], me["solos"] + me["block_assists"] / 2,
                       me["digs"], me["serve_errors"], me["rec_errors"], them["kills"], them["errors"], them["attacks"], 0]
                out[me["team"]] = [x + y for x, y in zip(t, add)]
    hit = lambda k, e, a: round((k - e) / a, 3) if a else None
    return {t: [int(v[0]), hit(*v[2:5]), hit(*v[11:14])] + [round(v[i] / v[1], 2) for i in (2, 5, 6, 7, 8, 9, 10)] for t, v in out.items() if v[1]}


def history(results):
    """Every result before this season: the teams once, then [date as a number, away, home, away sets, home sets, neutral]."""
    names, rows = {}, []
    for r in results:
        if r["date"][:4] < str(SEASON):
            a, h = (names.setdefault(r[k], len(names)) for k in ("away", "home"))
            rows.append([int(r["date"].replace("-", "")), a, h, int(r["away_sets"]), int(r["home_sets"]), int(r["neutral"] or 0)])
    return dict(teams=[[t, sheet.full(t)] for t in names], rows=sorted(rows))


def called(r):
    return re.sub(r"\bMc([a-z])", lambda m: "Mc" + m[1].upper(), r["player"])


def position(p):
    """One short form for each position. RS is the same as OPP, and a pin hitter plays OH or OPP."""
    out = []
    for x in p.split("/"):
        x = {"O": "OPP", "OP": "OPP", "RS": "OPP", "M": "MB", "MH": "MB", "LIB": "L", "SET": "S", "Utility": "UT", "PIN": "OH/OPP"}.get(x, "MB" if x.startswith("Middle") else x)
        out += [y for y in x.split("/") if y not in out]
    return "L/DS" if sorted(out) == ["DS", "L"] else "/".join(out)


def line(rows):
    """One player's season totals."""
    t = {n: sum(int(r[n] or 0) for r in rows) for n in players.PLAYER_NUMS}
    return [t["sets"], t["kills"], round((t["kills"] - t["errors"]) / t["attacks"], 3) if t["attacks"] >= 10 else None,
            t["assists"], t["digs"], t["solos"] + t["block_assists"], t["aces"]] if t["sets"] else None


def rosters(teams):
    """{team: dict(full, year, rows)}. The school's full roster where its page could be read, or the players with 2026 stats
    that the bot found on it. Stats are from 2026 until the team has a 2027 box score, then 2027 totals only, and anyone
    who has played but isn't on our list is added. Teams with no roster and no box score are left out."""
    last, now, seen = {}, {}, {}
    for r in read_csv(HERE / "stats_2026.csv"):
        last.setdefault(r["team"], {})[players.key(r["player"])] = r
    every = data.all_results()
    skip = {r.get("gid") for r in every} - {r.get("gid") for r in official(every)}
    for r in players.fill_names([r for r in read_csv(D / "player_box.csv") if r["date"][:4] == str(SEASON) and r["gid"] not in skip]):
        seen.setdefault(r["team"], {})[r["gid"]] = r["date"]
        if r["player"].strip():
            now.setdefault(r["team"], {}).setdefault(players.key(r["player"]), []).append(r)
    anywhere = {}
    for t, d in last.items():
        for k in d:
            anywhere.setdefault(k, []).append(t)
    out_list = {(r["team"], r["player"]) for r in read_csv(D / "out_for_season.csv") if str(r["season"]) == str(SEASON)}

    def same(pool, who, listed):
        """The names in a team's box scores that are this listed player. Box scores can have one player under two names (Kai and Kailan).
        A loose match that fits a second listed player isn't used."""
        me = players.key(who)
        fits = lambda k, x: players.is_returner(called((pool[k][0] if isinstance(pool[k], list) else pool[k])), tuple(players.words(x.replace("-", " "))))
        taken = {players.key(r["player"]) for r in listed} - {me}
        return [k for k in pool if k == me or k not in taken and fits(k, who)
                and not any(players.key(r["player"]) != me and fits(k, r["player"]) for r in listed)]

    full, part, out = {}, {}, {}
    for r in read_csv(HERE / "rosters_pasted.csv"):           # copied in by hand, always wins
        full.setdefault(r["team"], []).append(r)
    pasted = set(full)
    for r in read_csv(D / "full_rosters.csv"):                # saved by the bot
        if r["season"] == str(SEASON) and r["team"] not in pasted:
            full.setdefault(r["team"], []).append(r)
    saved = set(full)
    for r in read_csv(HERE / f"rosters_{SEASON}.csv"):        # ours, for teams the bot doesn't have
        if r["team"] not in saved:
            full.setdefault(r["team"], []).append(r)
    for r in read_csv(D / "rosters.csv"):
        if r["season"] == str(SEASON):
            part.setdefault(r["team"], []).append(r)
    for t in teams:
        listed = full.get(t) or sorted(part.get(t, []), key=lambda r: r["player"].split()[-1])
        if not listed and t not in now:
            continue
        rows, used, names = [], set(), {}
        for r in listed:
            k, was, st = None, "", None
            if t in now:
                ks = same(now[t], r["player"], listed)
                if not ks and r.get("number"):                 # a first name we can't match: same number and last name
                    ks = [x for x, b in now[t].items() if b[-1]["number"] == r["number"] and x not in used
                          and players.words(b[-1]["player"])[-1:] == players.words(r["player"])[-1:]]
                used.update(ks)
                names.update({x: called(r) for x in ks})
                k = ks[0] if ks else None
                st = line([b for x in ks for b in now[t][x]])
            else:
                ks = same(last.get(t, {}), r["player"], listed)
                if ks:
                    k = max(ks, key=lambda x: int(last[t][x]["sets"]))
                    st = line([last[t][x] for x in ks])
                else:                                         # a transfer: only on an exact name that one other team had
                    k = players.key(r["player"])
                    if k not in anywhere:                     # listed under a nickname: the bot has already worked out who it is
                        who = [x["player"] for x in part.get(t, []) if players.is_returner(x["player"], tuple(players.words(r["player"].replace("-", " "))))]
                        k = players.key(who[0]) if len(who) == 1 else k
                    if len(anywhere.get(k, [])) == 1:
                        was = anywhere[k][0]
                        st = line([last[was][k]])
            p = r.get("pos") or (last.get(was or t, {}).get(k) or {}).get("pos", "")
            rows.append([r.get("number", ""), called(r), position(p), {"1st": "Fr.", "2nd": "So.", "3rd": "Jr.", "4th": "Sr.", "Fy": "Fr.", "Fr.-R": "R-Fr.", "Rs.": ""}.get(r.get("year", ""), r.get("year", "")), r.get("height", ""), st, was,
                         int(any(tt == t and players.is_returner(who, tuple(players.words(r["player"]))) for tt, who in out_list))])
        for k, b in sorted(now.get(t, {}).items(), key=lambda x: players.words(x[1][-1]["player"])[-1:]):
            if k not in used and line(b):
                rows.append([b[-1]["number"], called(b[-1]), position(b[-1]["pos"]), "", "", line(b), "", 0])
        out[t] = dict(full=int(t in full), listed=len(listed), rows=rows, who=names)
        if t in now:
            out[t].update(now=len(seen[t]), last=max(seen[t].values()))
    return out


# Visitor counts, at datavolley.goatcounter.com. The tabs are #names on one page, so each #name is counted as its own page.
# The campaign tag of a link (?ref=instagram&campaign=bio) leaves the address once it is counted, so a copied link doesn't carry it.
COUNT = """<script>
window.goatcounter={no_onload:true};
{const hit=()=>{const g=window.goatcounter,h=location.hash;if(!g.count)return;
 g.count({path:'/'+(h==='#blog'?'':h)});
 if(location.search)history.replaceState(null,'',location.pathname+h)};
const first=()=>{if(document.visibilityState==='visible')hit();else document.addEventListener('visibilitychange',hit,{once:true})};
addEventListener('hashchange',hit);
const s=document.createElement('script');s.async=true;s.dataset.goatcounter='https://datavolley.goatcounter.com/count';s.src='https://gc.zgo.at/count.js';s.onload=first;
if(location.hostname==='volleydata.app')document.head.append(s)}
</script>
"""


def public(out, page):
    """The extra parts only the real website needs."""
    page = page.replace("</body>", COUNT + "</body>", 1)
    about = re.search(r'name="description" content="([^"]+)"', page)[1]
    page = re.sub(r'<meta name="claude:search"[^>]*>\n', "", page).replace('<link rel="icon"', f'''<link rel="canonical" href="{URL}/">
<meta property="og:type" content="website">
<meta property="og:site_name" content="VolleyData">
<meta property="og:title" content="VolleyData">
<meta property="og:description" content="{about}">
<meta property="og:url" content="{URL}/">
<meta property="og:image" content="{URL}/share.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon"''', 1)
    shutil.copy(HERE / "share.png", out / "share.png")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {URL}/sitemap.xml\n")
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                     f"<url><loc>{URL}/</loc></url></urlset>\n")
    (out / "404.html").write_text('<!DOCTYPE html><meta charset="utf-8"><title>VolleyData</title><meta http-equiv="refresh" content="0;url=/">'
                                  '<p>That page is gone. <a href="/">Go to VolleyData</a></p>\n')
    return page


def build(out, live_site=False):
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    results = official(data.all_results())
    live, rank = rankings(results)
    poll, coaches = avca() if SHOW_AVCA or not live_site else (None, {})
    for r in rank:
        r["avca"] = coaches.get(r["team"])
    made, known = picks(), logos.slugs()
    order = {r["team"]: r["rank"] for r in rank}
    div = {r["team"]: r["division"] for r in read_csv(D / f"teams_{SEASON}.csv")}
    conf = {r["team"]: r["conference"] for r in read_csv(D / f"conferences_{SEASON}.csv")}
    games = season(made, results, set(div))
    squads = rosters(set(div))
    boxes = box_scores(games, {(t, players.key(p[1])): p[2] for t, x in squads.items() for p in x["rows"] if p[2]})
    lead = leaders(games, squads, made)
    for x in squads.values():
        x.pop("who")                                         # {name in the box scores: name on the roster}, only needed above
    teams, art = {}, {}
    for t in sorted(set(order) | set(div) | {t for g in games for t in (g["away"], g["home"])}):
        p = logos.path(t, known, dark=True)
        if p:
            art[p.stem] = small(p, (112, 112))
        teams[t] = dict(n=sheet.full(t), l=p.stem if p else None)
        if t in div:
            teams[t].update(d=div[t], f=conf.get(t, ""))
    palette = colors.table()                                 # for the matchup page
    for t in set(order) | set(div):
        own = [palette[t]] if t in palette and colors.light(palette[t]) < .72 else []
        teams[t]["c"] = (own + colors.logo_colors(t, known) or [colors.FALLBACK])[:5]
    for p in (D / "conference_logos").glob("*.png"):
        art["conf-" + p.stem] = small(p, (200, 92))
    for folder in ("fonts", "art"):
        shutil.copytree(HERE / folder, out / folder)
    arts = posts()
    nice = lambda d: f"{date.fromisoformat(d):%B} {date.fromisoformat(d).day}, {d[:4]}"
    stamp = lambda p: nice(p["date"]) + (f' <span>{html.escape(p["time"])}</span>' if p.get("time") else "")     # when it went up
    # every entry in full, newest first. Past the first SHOWN, a button opens more.
    cards_ = "".join(f'<article class="article entry"{" hidden" if i >= SHOWN else ""}><time>{stamp(p)}</time><div>'
                     f'<h2 class="h"><a href="#{p["id"]}">{html.escape(p["title"])}</a></h2>{p["body"]}</div></article>'
                     for i, p in enumerate(arts))
    if len(arts) > SHOWN:
        cards_ += '<button class="more" id="more">Show older entries</button>'
    pages = "".join(f'<section class="view wrap article" data-view="{p["id"]}" data-title="{html.escape(p["title"])}" hidden>'
                    f'<a class="back" href="#blog">All posts</a><h1>{html.escape(p["title"])}</h1><time>{stamp(p)}</time>'
                    f'{p["body"]}</section>' for p in arts)
    page = (HERE / "template.html").read_text(encoding="utf-8").replace("<!--POSTS-->", cards_).replace("<!--ARTICLES-->", pages)
    if live_site:
        page = public(out, page)
    (out / "index.html").write_text(page, encoding="utf-8")
    payload = dict(live=live, poll=poll, lead=lead, stats=team_stats(games), teams=teams, rank=rank, picks=made, games=[[g["date"], g["away"], g["home"], g["neutral"], g.get("sets"), g.get("pick"), g.get("box", 0) + (0 if g.get("gid") else 2)] for g in games],
                   model=dict(scale=model.P["scale"], home=model.P["home"]))
    (out / "data.js").write_text("window.VD=" + json.dumps(payload, separators=(",", ":"), ensure_ascii=False) + ";\n", encoding="utf-8")
    (out / "teams.js").write_text("window.VR=" + json.dumps(squads, separators=(",", ":"), ensure_ascii=False) + ";\n", encoding="utf-8")
    (out / "history.js").write_text("window.VH=" + json.dumps(history(results), separators=(",", ":"), ensure_ascii=False) + ";\n", encoding="utf-8")
    (out / "games").mkdir()                                  # one file a day, loaded when one of its matches is opened
    for d, x in boxes.items():
        (out / "games" / f"{d}.js").write_text(f'(window.VG=window.VG||{{}})["{d}"]=' + json.dumps(x, separators=(",", ":"), ensure_ascii=False) + ";\n", encoding="utf-8")
    (out / "logos.js").write_text("window.VL=" + json.dumps(art, indent=0) + ";\n")
    print(f"built {out}: {len(rank)} teams ({'live' if live else 'preseason'}), {len(made)} picks, {len(arts)} posts")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--public"]
    build(args[0] if args else HERE / "dist", live_site="--public" in sys.argv)
