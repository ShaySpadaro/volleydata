"""Who is on each team: nightly box scores plus this season's roster pages."""
import html, json, re, time, unicodedata, urllib.error, urllib.parse, urllib.request
from collections import Counter, defaultdict
from datetime import timedelta
from . import data, fullrosters
from .data import D, read_csv, write_csv

BOX_HASH = "4320484382257c2a7ac3be318db2dee09a7fb74029448825c285d5dbdda365ae"
BOX_COLS = ["date", "gid", "team", "player", "value"]
STATS = (("kills", "kills"), ("assists", "assists"), ("digs", "digs"), ("blocks", "totalBlocks"), ("aces", "serviceAces"))
LEADER_COLS = ["date", "gid", "stat", "value", "team", "player"]
ROSTER_COLS = ["season", "team", "player", "checked"]


def words(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.findall("[a-z]+", s.replace("'", "").replace("-", ""))


def key(s):
    return "".join(words(s))


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _raw(gid):
    """The full box score of one match."""
    q = urllib.parse.urlencode({
        "extensions": json.dumps({"persistedQuery": {"version": 1, "sha256Hash": BOX_HASH}}),
        "variables": json.dumps({"contestId": gid, "staticTestEnv": None})})
    err = None
    for url, inner in ((f"https://sdataprod.ncaa.com/?{q}", True),
                       (f"https://ncaa-api.henrygd.me/game/{gid}/boxscore", False)):
        try:
            js = data._get(url)
            b = js["data"]["boxscore"] if inner else js
            if any(t.get("playerStats") for t in b["teamBoxscore"]) and b["teams"]:
                return b
            err = ValueError("empty box score")
        except (OSError, ValueError, KeyError, TypeError) as e:
            err = e
    raise RuntimeError(str(err))


def _players(b):
    """[(team, player, value, stats)] for everyone who played."""
    names = {str(t["teamId"]): t["nameShort"] for t in b["teams"]}
    out = []
    for t in b["teamBoxscore"]:
        for p in t.get("playerStats") or []:
            if p.get("participated") is False:
                continue
            v = _num(p.get("points")) + .2 * _num(p.get("assists")) + .3 * _num(p.get("digs"))
            out.append((names.get(str(t["teamId"]), ""), f"{p.get('firstName') or ''} {p.get('lastName') or ''}".strip(),
                        round(v, 2), {name: _num(p.get(field)) for name, field in STATS}))
    return out


def _box(gid):
    return _players(_raw(gid))


TEAM_STATS = (("kills", "kills"), ("errors", "attackErrors"), ("attacks", "attackAttempts"), ("assists", "assists"),
              ("aces", "serviceAces"), ("serve_errors", "serviceErrors"), ("digs", "digs"), ("solos", "blockSolos"),
              ("block_assists", "blockAssists"), ("rec_errors", "receptionErrors"), ("receptions", "receptionAttempts"))
TEAM_COLS = ["date", "gid", "team", "sets"] + [n for n, _ in TEAM_STATS]


PLAYER_NUMS = ["sets", "kills", "errors", "attacks", "assists", "aces", "serve_errors", "digs", "solos", "block_assists"]
PLAYER_COLS = ["date", "gid", "team", "player", "pos", "number"] + PLAYER_NUMS


def player_rows(b, day, gid):
    """Every player's full stat line for one match. Both teams must have stats."""
    names, fields, out = {str(t["teamId"]): t["nameShort"] for t in b["teams"]}, dict(TEAM_STATS, sets="gamesPlayed"), []
    if sum(bool(t.get("playerStats")) for t in b["teamBoxscore"]) < 2:
        return []
    for t in b["teamBoxscore"]:
        for p in t["playerStats"]:
            if p.get("participated") is not False:
                out.append(dict(date=day, gid=gid, team=names.get(str(t["teamId"]), ""), pos=p.get("position") or "",
                                number="" if p.get("number") is None else p["number"],
                                player=f"{p.get('firstName') or ''} {p.get('lastName') or ''}".strip(),
                                **{n: int(_num(p.get(fields[n]))) for n in PLAYER_NUMS}))
    return out


def fill_names(rows):
    """Some box scores come with jersey numbers but no names. Takes the name that number has in the team's other matches."""
    seen, out = defaultdict(Counter), []
    for r in rows:
        if r["player"].strip() and r.get("number"):
            seen[r["date"][:4], r["team"], r["number"]][r["player"]] += 1
    for r in rows:
        if not r["player"].strip():
            top = seen.get((r["date"][:4], r["team"], r.get("number")), Counter()).most_common(1)
            if top and top[0][1] >= .9 * sum(seen[r["date"][:4], r["team"], r["number"]].values()):
                r = dict(r, player=top[0][0])
        out.append(r)
    return out


def team_totals(b, day, gid):
    """One row of team totals per side, or nothing if either side's stats are missing."""
    names = {str(t["teamId"]): t["nameShort"] for t in b["teams"]}
    out = []
    for t in b["teamBoxscore"]:
        s = t.get("teamStats") or {}
        if _num(s.get("attackAttempts")) > 0:
            out.append(dict(date=day, gid=gid, team=names.get(str(t["teamId"]), ""), sets=int(_num(s.get("gamesPlayed"))),
                            **{n: int(_num(s.get(f))) for n, f in TEAM_STATS}))
    return out if len(out) == 2 else []


def leaders(box):
    """Who led the match in each stat. Ties are all kept. Needs both teams' stats, or it would be wrong."""
    sizes = [sum(b[0] == t for b in box) for t in {b[0] for b in box}]
    if len(sizes) != 2 or min(sizes) < 6 or any(sum(b[3]["kills"] for b in box if b[0] == t) == 0 for t in {b[0] for b in box}):
        return []
    out = []
    for name, _ in STATS:
        top = max((b[3][name] for b in box), default=0)
        if top > 0:
            out += [dict(stat=name, value=int(top), team=b[0], player=b[1]) for b in box if b[3][name] == top]
    if any(not r["player"].strip() for r in out):       # the NCAA sometimes sends stats without names
        return []
    return out


def update_boxes(results, today):
    """Load box scores not loaded yet. Old matches with no box score are given up on."""
    path, log = D / "boxes.csv", D / "boxes_done.json"
    rows, lead, totals = read_csv(path), read_csv(D / "leaders.csv"), read_csv(D / "team_box.csv")
    lines = read_csv(D / "player_box.csv")
    done = set(json.loads(log.read_text())) if log.exists() else set()
    gone = {r["gid"] for r in rows} - {r["gid"] for r in data.official_boxes(rows)}      # listed as an exhibition after its stats came in
    rows, lead, totals, lines = ([r for r in x if r["gid"] not in gone] for x in (rows, lead, totals, lines))
    done -= gone                                            # loaded again if it is ever taken off the list
    todo = [r for r in results if r.get("gid") and r["gid"] not in done]
    fresh = (today - timedelta(days=5)).isoformat()
    got, row_of_fails = 0, []
    for r in todo:
        try:
            raw = _raw(r["gid"])
            box = _players(raw)
            totals += team_totals(raw, r["date"], r["gid"])
            lines += player_rows(raw, r["date"], r["gid"])
            rows += [dict(date=r["date"], gid=r["gid"], team=t, player=p, value=v) for t, p, v, _ in box]
            lead += [dict(date=r["date"], gid=r["gid"], **x) for x in leaders(box)]
            done.add(r["gid"])
            got += 1
            done.update(row_of_fails)      # the site works, so those really have no box score
            row_of_fails = []
        except RuntimeError:
            if r["date"] < fresh:
                row_of_fails.append(r["gid"])
            if len(row_of_fails) >= 15:
                print("box scores look down, will try again next run")
                break
        time.sleep(0.35)
    write_csv(path, rows, BOX_COLS)
    write_csv(D / "leaders.csv", lead, LEADER_COLS)
    write_csv(D / "team_box.csv", totals, TEAM_COLS)
    write_csv(D / "player_box.csv", lines, PLAYER_COLS)
    log.write_text(json.dumps(sorted(done)))
    print(f"box scores: {got} new, {len(todo) - got} not available")


SET_COLS = ["date", "gid", "home", "away", "sets"]


def _set_scores(gid):
    """(home team, away team, [(home points, away points) for each set]) of one match."""
    c = data._get(f"https://ncaa-api.henrygd.me/game/{gid}")["contests"][0]
    names = {bool(t["isHome"]): t["nameShort"] for t in c["teams"]}
    return names[True], names[False], [(int(x["home"]), int(x["visit"])) for x in c["linescores"] or []]


def update_set_scores(results, today):
    """Points in each set, in data/set_scores.csv as the home team's points first. Only for showing matches.
    Looks for a missing one for a week, and only saves it if the sets add up to the final score."""
    rows = read_csv(D / "set_scores.csv")
    have, since = {r["gid"] for r in rows}, (today - timedelta(days=7)).isoformat()
    todo = [r for r in results if r.get("gid") and r["gid"] not in have and since <= r["date"] < today.isoformat()]
    got = fails = 0
    for r in todo:
        try:
            home, away, sets = _set_scores(r["gid"])
            won = {home: sum(h > a for h, a in sets), away: sum(a > h for h, a in sets)}
            if won != {r["home"]: int(r["home_sets"]), r["away"]: int(r["away_sets"])}:
                raise ValueError(f"sets do not add up for {r['away']} at {r['home']}: {sets}")
            rows.append(dict(date=r["date"], gid=r["gid"], home=home, away=away, sets=" ".join(f"{h}-{a}" for h, a in sets)))
            got, fails = got + 1, 0
        except ValueError as e:                             # no set scores for this one yet, or wrong ones
            print(f"set scores: {e}")
        except (OSError, KeyError, IndexError, TypeError) as e:
            fails += 1
            if fails == 5:
                print(f"set scores look down, will try again next run: {e!r}")
                break
        time.sleep(0.35)
    write_csv(D / "set_scores.csv", rows, SET_COLS)
    print(f"set scores: {got} new, {len(todo) - got} not available")


def shares():
    """{(season, team): {name key: share of the team's production}} and the display names."""
    out, names = defaultdict(dict), {}
    for r in read_csv(D / "shares.csv"):
        k = key(r["player"])
        out[int(r["season"]), r["team"]][k] = float(r["share"])
        names[k] = r["player"]
    tot = defaultdict(lambda: defaultdict(float))
    for r in read_csv(D / "boxes.csv"):
        k = key(r["player"])
        tot[int(r["date"][:4]), r["team"]][k] += float(r["value"])
        names[k] = r["player"]
    for st, d in tot.items():
        s = max(1.0, sum(d.values()))
        out[st] = {k: v / s for k, v in d.items()}
    return dict(out), names


SUFFIX = {"jr", "sr", "ii", "iii", "iv", "v"}
NOT_PLAYERS = {"coaches", "staff", "season", "player", "print", "support", "coach"}


def name_parts(tokens):
    t = [w for w in tokens if w not in SUFFIX]
    return (t[0], t[-1]) if len(t) >= 2 else None


def same_person(a, b):
    """Same last name and the same or a shortened first name (Matt and Matthew)."""
    return bool(a and b and a[1] == b[1] and (a[0] == b[0] or a[0][:3] == b[0][:3]))


# Short and long forms of the same first name, and spellings that schools and the NCAA mix up.
NICKNAMES = [set(g.split()) for g in (
    "alex alexander alexandre alejandro", "andrew andy drew", "anthony tony", "ben benjamin benji", "bill billy will william",
    "bob bobby rob robert", "brad bradley", "cam cameron", "charles charlie chuck", "chris christopher", "dan daniel danny",
    "dave david", "dom dominic dominick", "ed eddie edward", "eli elijah", "ethan etan", "frank francis", "gabe gabriel",
    "greg gregory", "jack john johnny", "jake jacob", "james jim jimmy", "jeff jeffrey", "joe joseph joey", "jon jonathan",
    "josh joshua", "ken kenneth kenny", "lucas luke lukas", "matt matthew", "max maxwell maximilian", "mike michael mikey",
    "mitch mitchell", "nate nathan nathaniel", "nick nicholas nicolas", "pat patrick", "pete peter", "phil philip phillip",
    "ray raymond", "sam samuel sammy", "steve steven stephen", "theo theodore", "tim timothy", "tom thomas tommy",
    "tristan tristen", "ty tyler", "vince vincent", "zach zachary zack zac zak")]


def same_first(a, b):
    return a == b or any(a in g and b in g for g in NICKNAMES)


def joined(tokens):
    """The whole name as one word, so Salva-Torres is Salvatorres and O'Brien is O-Brien."""
    return "".join(w for w in tokens if w not in SUFFIX)


def is_returner(player, listed):
    """Is a teammate from last season this listed player? Loose, because the two are on the same team."""
    a, b = slug_parts(player), name_parts(listed)
    if joined(words(player)) == joined(listed) or same_person(a, b):
        return True
    if not a or not b or not (same_first(a[0], b[0]) or a[0][:3] == b[0][:3]):
        return False
    return b[1] in words(str(player).replace("-", " "))[1:] or a[1] in listed[1:]     # one of two last names left out


def roster_match(team, pages, last, names, known):
    """(last season's players who are on this team now, how each loosely matched transfer was listed).
    pages: names on the roster page, last: {team: {player: share}}, known: {team: players already on its roster this season}"""
    mine = last.get(team, {})
    found, loose, home = set(), {}, defaultdict(set)
    for t, d in last.items():
        for k in d:
            home[k].add(t)
    for n in pages:
        back = {k for k in mine if is_returner(names[k], n)}
        part = name_parts(n)
        exact = {k for k in home if k not in mine and (slug_parts(names[k]) == part or joined(words(names[k])) == joined(n))}
        found |= back | exact
        if back or exact or not part:
            continue
        # A nickname is only trusted for a transfer if one player fits and his old team does not still list him.
        near = {k for k in home if k not in mine and (slug_parts(names[k]) or ("", ""))[1] == part[1]
                and same_first(slug_parts(names[k])[0], part[0])}
        if len(near) == 1 and not any(near <= known.get(t, set()) for t in home[next(iter(near))]):
            found |= near
            loose[next(iter(near))] = " ".join(n)
    return found, loose


def page_names(raw):
    """Names from the page's player links, as tuples of words. Staff have a different kind of link."""
    out = set()
    for slug in re.findall(r"/roster/(?:player/)?([a-z][a-z0-9.'%-]+)(?:/\d+)?/?[\"'?\\]", raw, re.I):
        if slug.lower() not in NOT_PLAYERS:
            n = tuple(re.findall("[a-z]+", unicodedata.normalize(
                "NFKD", urllib.parse.unquote(slug)).encode("ascii", "ignore").decode().lower().replace("'", "")))
            if name_parts(n):
                out.add(n)
    return out


def page_players(raw):
    """First and last names from the page's player links."""
    return {name_parts(n) for n in page_names(raw)}


def slug_parts(player):
    """A display name cut up the way roster links are (hyphens split words)."""
    return name_parts(words(str(player).replace("-", " ")))


def right_season(raw, year):
    title = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw)
    season = re.search(r"\b(20\d\d)(?:\s*-\s*(?:20)?(\d\d))?\b", title[1]) if title else None
    if season:                              # old rosters can link to next year's schedule, so the title decides
        return year == (2000 + int(season[2]) if season[2] else int(season[1]))
    y = rf"(?:{year - 1}\s*-\s*(?:20)?{year % 100}|{year})"
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw))).replace("\u2019", "'")
    return bool(re.search(rf"{y} men'?s volleyball|men'?s volleyball {y}\b", t, re.I)
                or re.search(rf"\b{y}\b[^.]{{0,40}}roster", t, re.I))


def _page(url):
    for u in (url, url.replace("/mens-volleyball/", "/mvball/")):
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (volleydata bot)"})
            with urllib.request.urlopen(req, timeout=25) as f:
                return f.read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as e:
            if e.code != 404 or u != url:
                raise


def update_rosters(season, today):
    """Recheck roster pages once a week. Teams whose page fails fall back to box scores."""
    path = D / "rosters.csv"
    rows = [r for r in read_csv(path)]
    checked = {r["team"]: r["checked"] for r in rows if int(r["season"]) == season}
    old = (today - timedelta(days=7)).isoformat()
    prev, names = shares()
    last = {t: d for (s, t), d in prev.items() if s == season - 1}
    known = defaultdict(set)
    for r in rows:
        if int(r["season"]) == season:
            known[r["team"]].add(key(r["player"]))
    full, names_only = defaultdict(list), []
    for r in read_csv(D / "full_rosters.csv"):
        full[r["season"], r["team"]].append(r)
    ok, bad = [], []
    for r in read_csv(D / "roster_pages.csv"):
        t, this = r["team"], (str(season), r["team"])
        if checked.get(t, "") > old and this in full:
            continue
        try:
            raw = _page(r["url"])
            if not right_season(raw, season):
                raise ValueError(f"page is not showing {season}")
            listed = page_players(raw)
            if not 8 <= len(listed) <= 45:
                raise ValueError(f"found {len(listed)} player links, expected 8 to 45")
            try:
                everyone = fullrosters.read(raw, page_names(raw))
                full[this] = [dict(season=season, team=t, checked=today.isoformat(), **p) for p in everyone]
                if not any(p["pos"] for p in everyone):
                    names_only.append(t)
            except Exception as e:                          # only for show, so it never stops the ratings
                print(f"  {t}: full roster problem, carrying on: {e!r}")
            found, loose = roster_match(t, page_names(raw), last, names, known)
            found = sorted(found)
            if not any(k in last.get(t, {}) for k in found):
                raise ValueError("no returning players found, page may not be readable")
            rows = [x for x in rows if not (int(x["season"]) == season and x["team"] == t)]
            rows += [dict(season=season, team=t, player=names[k], checked=today.isoformat()) for k in found]
            back = sum(last[t].get(k, 0) for k in found)
            new = [names[k] + (f" (listed as {loose[k]})" if k in loose else "") for k in found if k not in last[t]]
            print(f"  {t}: {len(listed)} listed, {back:.0%} of last year back" + (f", in: {', '.join(new)}" if new else ""))
            ok.append(t)
        except (OSError, ValueError) as e:
            bad.append(f"{t} ({e})")
        time.sleep(0.5)
    write_csv(path, rows, ROSTER_COLS)
    write_csv(D / "full_rosters.csv", [p for k in sorted(full) for p in full[k]], fullrosters.COLS)
    print(f"full rosters: {sum(k[0] == str(season) for k in full)} teams saved"
          + (f", names only for {', '.join(names_only)}" if names_only else ""))
    if ok or bad:
        print(f"rosters: {len(ok)} read, {len(bad)} failed" + ("".join("\n  " + b for b in bad)))


def rosters():
    out = defaultdict(set)
    for r in read_csv(D / "rosters.csv"):
        out[int(r["season"]), r["team"]].add(key(r["player"]))
    return dict(out)


def out_for_season(season, known):
    """Rosters without the players in data/out_for_season.csv, and a note on each row for that season.
    Only for players who miss the whole season. One who has played this season stays in: taking points off
    for losing a regular midway did not make the 2026 picks better."""
    rows = [r for r in read_csv(D / "out_for_season.csv") if str(r["season"]).strip() == str(season)]
    if not rows:
        return known, []
    prod, names = shares()
    played = defaultdict(set)
    for r in read_csv(D / "boxes.csv"):
        if r["date"][:4] == str(season):
            played[r["team"]].add(r["player"])
    known, notes = dict(known), []
    for r in rows:
        team, player = (r["team"] or "").strip(), (r["player"] or "").strip()
        label, who = f"{player} ({team})", tuple(words(player.replace("-", " ")))
        listed = known.get((season, team))
        hit = [k for k in listed or () if k == key(player)] or [
            k for k in listed or () if is_returner(names.get(k, ""), who)]
        if any(key(n) == key(player) or is_returner(n, who) for n in played[team]):
            notes.append(f"{label}: has played in {season}, so nothing was changed")
        elif not listed:
            notes.append(f"{label}: no {season} roster for that team, so nothing was changed. Check the team name")
        elif len(hit) != 1:
            notes.append(f"{label}: " + ("more than one player fits, use the full name" if hit else
                         f"not on the {season} roster with stats from {season - 1}, so nothing was changed. Check the spelling"))
        else:
            known[season, team] = listed - {hit[0]}
            share = next((d[hit[0]] for (s, t), d in prod.items() if s == season - 1 and hit[0] in d), 0)
            notes.append(f"{label}: counted as out, {share:.0%} of a team's production in {season - 1}")
    return known, notes
