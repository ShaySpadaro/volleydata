"""Official team stats from the NCAA (hitting, blocks, aces, records), saved in data/team_stats.json."""
import json, time
from . import data
from .data import D

PATH = D / "team_stats.json"
URL = "https://ncaa-api.henrygd.me/stats/volleyball-men/d1/current/team/{}?page={}"


def update():
    old = json.loads(PATH.read_text()) if PATH.exists() else {}
    ids = old.get("ids") or list(range(515, 545))         # first time: find which numbers are team stats
    stats, good = {}, []
    for i in ids:
        page, pages, rows, title, when = 1, 1, [], "", ""
        while page <= pages:
            try:
                js = data._get(URL.format(i, page))
            except (OSError, ValueError):
                break
            if not js.get("data") or not any("Team" in r and "Name" not in r for r in js["data"][:1]):
                break
            title, when, pages = js.get("title", str(i)), js.get("updated", ""), int(js.get("pages") or 1)
            rows += js["data"]
            page += 1
            time.sleep(0.4)
        if rows:
            stats[title] = dict(id=i, updated=when, rows=rows)
            good.append(i)
        time.sleep(0.4)
    if stats:
        PATH.write_text(json.dumps(dict(ids=good, stats=stats)))
    print("team stats: " + (", ".join(f"{t} ({len(s['rows'])})" for t, s in stats.items()) or "not available"))
