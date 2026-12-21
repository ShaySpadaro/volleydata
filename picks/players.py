"""Who is on each team: nightly box scores plus this season's roster pages."""
import html, json, re, time, unicodedata, urllib.parse, urllib.request
from collections import defaultdict
from datetime import date, timedelta
from . import data
from .data import D, read_csv, write_csv

BOX_HASH = "4320484382257c2a7ac3be318db2dee09a7fb74029448825c285d5dbdda365ae"
BOX_COLS = ["date", "gid", "team", "player", "value"]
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


def _box(gid):
    """[(team, player, value)] for everyone who played."""
    q = urllib.parse.urlencode({
        "extensions": json.dumps({"persistedQuery": {"version": 1, "sha256Hash": BOX_HASH}}),
        "variables": json.dumps({"contestId": gid, "staticTestEnv": None})})
    err = None
    for url, inner in ((f"https://sdataprod.ncaa.com/?{q}", True),
                       (f"https://ncaa-api.henrygd.me/game/{gid}/boxscore", False)):
        try:
            js = data._get(url)
            b = js["data"]["boxscore"] if inner else js
            names = {str(t["teamId"]): t["nameShort"] for t in b["teams"]}
            out = []
            for t in b["teamBoxscore"]:
                for p in t.get("playerStats") or []:
                    if p.get("participated") is False:
                        continue
                    v = _num(p.get("points")) + .2 * _num(p.get("assists")) + .3 * _num(p.get("digs"))
                    out.append((names[str(t["teamId"])], f"{p['firstName']} {p['lastName']}", round(v, 2)))
            if out:
                return out
            err = ValueError("empty box score")
        except (OSError, ValueError, KeyError, TypeError) as e:
            err = e
    raise RuntimeError(str(err))


def update_boxes(results, today):
    """Load box scores not loaded yet. Old matches with no box score are given up on."""
    path, log = D / "boxes.csv", D / "boxes_done.json"
    rows = read_csv(path)
    done = set(json.loads(log.read_text())) if log.exists() else set()
    todo = [r for r in results if r.get("gid") and r["gid"] not in done]
    fresh = (today - timedelta(days=5)).isoformat()
    got, row_of_fails = 0, []
    for r in todo:
        try:
            rows += [dict(date=r["date"], gid=r["gid"], team=t, player=p, value=v) for t, p, v in _box(r["gid"])]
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
    log.write_text(json.dumps(sorted(done)))
    print(f"box scores: {got} new, {len(todo) - got} not available")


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


def on_page(tokens_by_last, player):
    """True if the page has this name, allowing Matt for Matthew."""
    w = words(player)
    if len(w) < 2:
        return False
    return any(first and first[0] == w[0][0] and (first == w[0] or first[:3] == w[0][:3])
               for first in tokens_by_last.get(w[-1], ()))


def page_names(raw):
    raw = re.sub(r"(?is)<style.*?</style>", " ", raw)
    text = words(html.unescape(re.sub(r"<[^>]+>", " ", raw)))
    idx = defaultdict(set)
    for a, b in zip(text, text[1:]):
        idx[b].add(a)
    return idx


def right_season(raw, year):
    y = rf"(?:{year - 1}\s*-\s*(?:20)?{year % 100}|{year})"
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw))).replace("\u2019", "'")
    return bool(re.search(rf"{y} men'?s volleyball|men'?s volleyball {y}\b", t, re.I)
                or re.search(rf"\b{y}\b[^.]{{0,40}}roster", t, re.I))


def update_rosters(season, today):
    """Recheck roster pages once a week. Teams whose page fails fall back to box scores."""
    path = D / "rosters.csv"
    rows = [r for r in read_csv(path)]
    checked = {r["team"]: r["checked"] for r in rows if int(r["season"]) == season}
    old = (today - timedelta(days=7)).isoformat()
    prev, names = shares()
    last = {t: d for (s, t), d in prev.items() if s == season - 1}
    known = [k for d in last.values() for k in d]
    ok, bad = [], []
    for r in read_csv(D / "roster_pages.csv"):
        t = r["team"]
        if checked.get(t, "") > old:
            continue
        try:
            req = urllib.request.Request(r["url"], headers={"User-Agent": "Mozilla/5.0 (volleydata bot)"})
            with urllib.request.urlopen(req, timeout=25) as f:
                raw = f.read().decode("utf-8", "ignore")
            if not right_season(raw, season):
                raise ValueError(f"page is not showing {season}")
            idx = page_names(raw)
            found = sorted({k for k in known if on_page(idx, names[k])})
            if not any(k in last.get(t, {}) for k in found):
                raise ValueError("no returning players found, page may not be readable")
            rows = [x for x in rows if not (int(x["season"]) == season and x["team"] == t)]
            rows += [dict(season=season, team=t, player=names[k], checked=today.isoformat()) for k in found]
            ok.append(t)
        except (OSError, ValueError) as e:
            bad.append(f"{t} ({e})")
        time.sleep(0.5)
    write_csv(path, rows, ROSTER_COLS)
    if ok or bad:
        print(f"rosters: {len(ok)} read, {len(bad)} failed" + ("".join("\n  " + b for b in bad)))


def rosters():
    out = defaultdict(set)
    for r in read_csv(D / "rosters.csv"):
        out[int(r["season"]), r["team"]].add(key(r["player"]))
    return dict(out)
