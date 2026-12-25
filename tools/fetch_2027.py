"""One time, December 2026: rosters for teams we lack, and pages that only load in a browser."""
import gzip, json, re, sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from picks import players
from picks.data import D
from playwright.sync_api import sync_playwright

players.update_rosters(2027, date.today())
out = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    for t, u in (("George Mason", "https://gomason.com/sports/mens-volleyball/roster"),
                 ("Jamestown", "https://jimmiepride.com/sports/mens-volleyball/roster"),
                 ("Jessup", "https://jessupathletics.com/sports/mens-volleyball/roster"),
                 ("Jessup schedule", "https://jessupathletics.com/sports/mens-volleyball/schedule/2026-27")):
        pg = b.new_page()
        try:
            pg.goto(u, timeout=60000)
            pg.wait_for_timeout(8000)
            h = pg.content()
            out[t] = dict(names=sorted(" ".join(n) for n in players.page_players(h)), season_ok=players.right_season(h, 2027),
                          text=re.sub(r"\n+", "|", pg.inner_text("body"))[:40000])
        except Exception as e:
            out[t] = dict(error=repr(e)[:300])
        print(t, len(out[t].get("names", [])), out[t].get("error", ""), flush=True)
    b.close()
(D / "schedules_2027_more.json.gz").write_bytes(gzip.compress(json.dumps(out).encode()))
