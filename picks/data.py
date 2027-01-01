"""Gets schedules and scores. NCAA first, a free mirror of it second."""
import csv, json, time, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data"
ET = ZoneInfo("America/New_York")
RESULT_COLS = ["date", "home", "away", "home_sets", "away_sets", "neutral", "gid"]
HASH = "7287cda610a9326931931080cb3a604828febe6fe3c9016a7e4a36db99efdb7c"


def read_csv(path):
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, cols):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore", restval="")
        w.writeheader()
        w.writerows(rows)


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (mvb-picks bot)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def _sets(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _from_ncaa(day):
    var = {"sportCode": "MVB", "division": 1,
           "seasonYear": day.year - 1 if day.month < 8 else day.year,
           "contestDate": day.strftime("%Y/%m/%d")}
    q = urllib.parse.urlencode({
        "extensions": json.dumps({"persistedQuery": {"version": 1, "sha256Hash": HASH}}),
        "variables": json.dumps(var)})
    js = _get("https://sdataprod.ncaa.com/?" + q)
    if js.get("errors") or not isinstance((js.get("data") or {}).get("contests"), list):
        raise ValueError("unexpected NCAA response")
    out = []
    for c in js["data"]["contests"]:
        h = next((t for t in c["teams"] if t.get("isHome")), None)
        a = next((t for t in c["teams"] if not t.get("isHome")), None)
        if h and a:
            out.append(dict(gid=str(c.get("contestId") or ""), home=h["nameShort"], away=a["nameShort"],
                            home_slug=h.get("seoname") or "", away_slug=a.get("seoname") or "",
                            home_sets=_sets(h.get("score")), away_sets=_sets(a.get("score")),
                            final=c.get("gameState") == "F", pre=c.get("gameState") == "P",
                            time=c.get("startTime") or "", epoch=_sets(c.get("startTimeEpoch"))))
    return out


def _from_mirror(day):
    js = _get(f"https://ncaa-api.henrygd.me/scoreboard/volleyball-men/d1/{day:%Y/%m/%d}/all-conf")
    out = []
    for g in js["games"]:
        g = g["game"]
        out.append(dict(gid=str(g.get("gameID") or ""), home=g["home"]["names"]["short"], away=g["away"]["names"]["short"],
                        home_slug=g["home"]["names"].get("seo") or "", away_slug=g["away"]["names"].get("seo") or "",
                        home_sets=_sets(g["home"]["score"]), away_sets=_sets(g["away"]["score"]),
                        final=g["gameState"] == "final", pre=g["gameState"] == "pre",
                        time=g.get("startTime") or "", epoch=_sets(g.get("startTimeEpoch"))))
    return out


def fetch_day(day):
    """Every D1 and D2 match on a date. Raises if both sources are down."""
    errors = []
    for attempt in range(2):
        for source in (_from_ncaa, _from_mirror):
            try:
                games = source(day)
                for g in games:
                    g["date"], g["neutral"] = day.isoformat(), 0
                    if g["epoch"] and g["time"] and "TB" not in g["time"].upper():
                        g["time"] = datetime.fromtimestamp(g["epoch"], ET).strftime("%I:%M %p ET").lstrip("0")
                return [g for g in games if g["home"] and g["away"]]
            except (urllib.error.URLError, ValueError, KeyError, TimeoutError, OSError) as e:
                errors.append(f"{source.__name__}: {e}")
        time.sleep(3)
    raise RuntimeError(f"could not load {day}: " + "; ".join(errors))


def manual_games(day):
    """Matches typed into data/manual_games.csv, for when the NCAA feed is missing them."""
    out = []
    for r in read_csv(D / "manual_games.csv"):
        if r["date"] == day.isoformat():
            hs, as_ = _sets(r.get("home_sets")), _sets(r.get("away_sets"))
            out.append(dict(gid="", date=r["date"], home=r["home"], away=r["away"], time=r.get("time", ""),
                            home_sets=hs, away_sets=as_, final=3 in (hs, as_), pre=hs is None,
                            epoch=None, neutral=int(r.get("neutral") or 0)))
    return out


def exhibitions():
    """{(date, both teams)} typed into data/exhibitions.csv. The NCAA feed does not say which matches are exhibitions."""
    return {(r["date"].strip(), frozenset((r["team"].strip(), r["opponent"].strip())))
            for r in read_csv(D / "exhibitions.csv") if r.get("date") and r.get("team") and r.get("opponent")}


def official(rows):
    """Matches or picks without the exhibitions. Only that exact date is skipped, so the same teams can play for real the next day."""
    skip = exhibitions()
    return [r for r in rows if (r["date"], frozenset((r["home"], r["away"]))) not in skip]


def official_boxes(rows):
    """The same for box score rows, which have one team each: a match counts as listed when both of its teams are."""
    skip, match = exhibitions(), {}
    for r in rows:
        match.setdefault((r["date"], r["gid"]), set()).add(r["team"])
    return [r for r in rows if (r["date"], frozenset(match[r["date"], r["gid"]])) not in skip]


def exhibition_notes(day, games):
    """A listed exhibition that is not in the feed while one of its teams plays someone else that day: maybe a name typed differently."""
    day, out = day.isoformat(), []
    for d, pair in exhibitions():
        if d == day and not any({g["home"], g["away"]} == pair for g in games):
            out += [f"{' and '.join(sorted(pair))} are listed as an exhibition, but the feed has {g['away']} at {g['home']}. "
                    "If that is the same match, fix the name in data/exhibitions.csv."
                    for g in games if {g["home"], g["away"]} & pair]
    return out


def games_on(day):
    """Every match on a date that counts."""
    return official(all_games_on(day))


def all_games_on(day):
    """NCAA feed plus manual rows, exhibitions included. A manual row corrects the feed's version of that match."""
    games = fetch_day(day)
    for m in manual_games(day):
        same = next((g for g in games if {g["home"], g["away"]} == {m["home"], m["away"]}), None)
        if same is None:
            games.append(m)
            continue
        if same["home"] != m["home"]:
            same["home"], same["away"] = m["home"], m["away"]
            same["home_sets"], same["away_sets"] = same["away_sets"], same["home_sets"]
        same["neutral"] = m["neutral"]
        if m["final"]:
            same.update(home_sets=m["home_sets"], away_sets=m["away_sets"], final=True)
    return games


def _season_days(start, end):
    d = start
    while d <= end:
        if d.month <= 5 or (d.month == 12 and d.day >= 26):
            yield d
        d += timedelta(days=1)


def update_results(through):
    """Bring data/results.csv up to date. Rechecks the last 4 days for late scores."""
    path = D / "results.csv"
    have = read_csv(path)
    marker = D / "fetched_through.txt"
    start = (date.fromisoformat(marker.read_text().strip()) - timedelta(days=3)
             if marker.exists() else date(2025, 12, 26))
    keep = [r for r in have if r["date"] < start.isoformat() or r["date"] > through.isoformat()]
    new = []
    for day in _season_days(start, through):
        for g in all_games_on(day):           # kept in the file, so a wrongly listed exhibition can be undone
            if g["final"] and 3 in (g["home_sets"], g["away_sets"]) and g["home_sets"] != g["away_sets"]:
                new.append(g)
        time.sleep(0.4)
    rows = sorted(keep + new, key=lambda r: r["date"])
    write_csv(path, rows, RESULT_COLS)
    marker.write_text(through.isoformat())
    return rows


def all_results():
    """Every result that counts. Exhibitions are left out here, not in the files."""
    return official(read_csv(D / "history.csv") + read_csv(D / "results.csv"))


def new_programs():
    """{(season, team)} of the D1 and D2 schools in their first season."""
    return {(int(r["season"]), r["team"]) for r in read_csv(D / "new_programs.csv")}


def now_et():
    return datetime.now(ET)
