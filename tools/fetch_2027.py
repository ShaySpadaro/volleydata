"""One time, December 2026: saves the text of every school's 2027 schedule page, and roster names for teams we lack."""
import gzip, html, json, re, sys, time, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from picks import players
from picks.data import D, read_csv


def text(raw):
    t = re.sub(r"(?is)<(script|style|svg|noscript)\b.*?</\1>", " ", raw)
    t = html.unescape(re.sub(r"<[^>]+>", "|", t))
    return re.sub(r"[\s|]*\|[\s|]*", "|", t)


def get(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (volleydata bot)"})
        with urllib.request.urlopen(req, timeout=30) as f:
            return f.status, f.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except (OSError, ValueError) as e:
        return repr(e), ""


have = {t for s, t in players.rosters() if s == 2027}
out = {}
for r in read_csv(D / "roster_pages.csv") + read_csv(D / "roster_pages_more.csv"):
    base, best = r["url"].rsplit("/", 1)[0], None
    tried = []
    for url in (f"{base}/schedule/2027", f"{base}/schedule", f"{base.replace('mens-volleyball', 'mvball')}/schedule",
                f"{base}/2026-27/schedule"):
        code, raw = get(url)
        t = text(raw)
        dates = len(set(re.findall(r"\b(?:Jan|Feb|Mar|Apr)[a-z]*\.? \d{1,2}\b", t)))
        tried.append([url, code, dates, t.count("2027")])
        time.sleep(0.5)
        if dates >= 10 and "2027" in raw:
            best = dict(url=url, text=t)
            break
    out[r["team"]] = dict(tried=tried, schedule=best)
    if r["team"] not in have:
        code, raw = get(r["url"])
        out[r["team"]]["roster"] = dict(code=code, season_ok=bool(raw) and players.right_season(raw, 2027),
                                        names=sorted(" ".join(n) for n in players.page_players(raw)), text=text(raw)[:60000])
        time.sleep(0.5)
    print(r["team"], "ok" if best else "MISSING", tried[-1], flush=True)
(D / "schedules_2027_raw.json.gz").write_bytes(gzip.compress(json.dumps(out).encode()))
