"""Where a player stands in the country, from the NCAA's own stat lists. The slides never print a rank worked out here."""
import re
from datetime import datetime
from . import data, players

URL = "https://ncaa-api.henrygd.me/stats/volleyball-men/nc/current/individual/{}?page={}"
LISTS = dict(kills=(521, "Per Set"), aces=(532, "Per Set"), blocks=(523, "Per Set"), hitting=(520, "Pct."))
STALE = 8                       # days. Older lists, like last season's in January, are not used


def _through(text):
    m = re.search(r"Through games \w+, (\w+ \d+, \d{4})", text or "")
    return datetime.strptime(m[1].replace("Sept.", "Sep."), "%B %d, %Y").date() if m else None


def _rows(number, day):
    out, page, pages = [], 1, 1
    while page <= min(pages, 4):
        js = data._get(URL.format(number, page))
        through = _through(js.get("updated"))
        if not through or not 0 <= (day - through).days <= STALE:
            raise ValueError(f"the list runs through {through}")
        out += js["data"]
        page, pages = page + 1, int(js.get("pages") or 1)
    return out


def ranks(day):
    """{(team, name key): {stat: (place, number)}}. A list that can't be read is left out, so nobody gets a rank from it.

    Hitting is the place among players with 3 or more kills per set, counted down the NCAA's hitting list."""
    out = {}
    for stat, (number, column) in LISTS.items():
        try:
            got, place, ahead, before = {}, 0, 0, None
            for r in _rows(number, day):
                value = float(r[column])
                if stat == "hitting":
                    if float(r["Kills"]) / float(r["S"]) < 3:
                        continue
                    ahead += 1
                    place, before = (place if value == before else ahead), value
                else:                               # a tie can leave the place empty: it is the one above
                    place = int(r["Rank"]) if str(r["Rank"]).isdigit() else place
                if place:
                    got[r["Team"], players.key(r["Name"])] = place, value
            for k, v in got.items():
                out.setdefault(k, {})[stat] = v
        except Exception as e:
            print(f"  no {stat} ranks from the NCAA, so no reason uses one: {e!r}")
    return out
