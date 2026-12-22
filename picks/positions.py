"""Player positions from each school's own roster page. The NCAA's box scores get some wrong.

Saved in data/positions.csv, so the slides can be made later without internet."""
import html, re, time
from collections import Counter
from datetime import timedelta
from . import headshots, players
from .data import D, read_csv, write_csv

PATH = D / "positions.csv"
COLS = ["season", "team", "player", "pos", "checked"]
CODES = {"oh": "OH", "outside hitter": "OH", "outside": "OH", "opp": "OPP", "oppo": "OPP", "opposite": "OPP",
         "opposite hitter": "OPP", "rs": "OPP", "right side": "OPP", "right side hitter": "OPP", "mb": "MB", "mh": "MB", "m": "MB",
         "middle": "MB", "middle blocker": "MB", "middle hitter": "MB", "s": "S", "setter": "S", "l": "L", "libero": "L",
         "ds": "DS", "defensive specialist": "DS"}

END = re.compile(r"\bbio\b|new window|instagram|twitter|inflcr", re.I)


def code(text):
    """OH, OPP, MB, S, L or DS. The first one counts when a player has two, and None means it is not a position."""
    return CODES.get(re.split(r"[/,]", text)[0].replace("-", " ").strip().lower())


def _pieces(raw):
    raw = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", raw)
    return [p for t in re.split(r"<[^>]+>", raw) if (p := re.sub(r"\s+", " ", html.unescape(t)).strip())]


def find(raw, player):
    """His position on a roster page: the one written just after his name, wherever the page lists him."""
    want, pieces, votes = players.slug_parts(player), _pieces(raw), Counter()
    named = [players.words(p.replace("-", " ")) for p in pieces]
    for i, w in enumerate(named):
        n = 1
        if len(w) == 1 and i + 1 < len(named) and len(named[i + 1]) == 1:      # first and last name in separate boxes
            w, n = w + named[i + 1], 2
        if not 2 <= len(w) <= 5 or not players.same_person(want, players.name_parts(w)):
            continue
        for q in pieces[i + n:i + n + 7]:
            if END.search(q):                           # the end of his card: the next position is another player's
                break
            if code(q):
                votes[code(q)] += 1
                break
    top = votes.most_common(2)
    return top[0][0] if top and (len(top) == 1 or top[0][1] > top[1][1]) else None


def table(season):
    return {(r["team"], players.key(r["player"])): r["pos"] for r in read_csv(PATH) if r["season"] == str(season)}


def update(season, people, today):
    """Look up these (team, player) pairs, unless they were looked up in the last four weeks."""
    rows = read_csv(PATH)
    old = (today - timedelta(days=28)).isoformat()
    have = {(r["team"], players.key(r["player"])) for r in rows if r["season"] == str(season) and r["checked"] > old}
    urls = {r["team"]: r["url"] for f in ("roster_pages.csv", "roster_pages_more.csv") for r in read_csv(D / f)}
    todo = {}
    for team, player in people:
        if (team, players.key(player)) not in have:
            todo.setdefault(team, []).append(player)
    for team, names in todo.items():
        try:
            if team not in urls:
                raise ValueError("no roster page saved for this school")
            raws = [raw for _, raw in headshots.roster_pages(urls[team], season)][:1]
            if not raws:
                raise ValueError(f"no {season} roster page")
        except (OSError, ValueError) as e:
            print(f"  positions for {team} come from the NCAA: {e}")
            continue
        for n in names:
            pos = find(raws[0], n)
            if not pos:
                print(f"  {n}, {team}: no position found on the roster page, using the NCAA's")
                continue
            rows = [r for r in rows if (r["season"], r["team"], players.key(r["player"])) != (str(season), team, players.key(n))]
            rows.append(dict(season=season, team=team, player=n, pos=pos, checked=today.isoformat()))
        time.sleep(.4)
    write_csv(PATH, rows, COLS)
