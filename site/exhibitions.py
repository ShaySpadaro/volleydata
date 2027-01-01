"""Finds exhibition matches on the schools' own schedule pages and adds them to site/exhibitions.csv, which build.py leaves out
everywhere on the site. The NCAA feed doesn't say which matches are exhibitions, so this and rows typed in by hand are the only source.
Run: python site/exhibitions.py [YEAR]. Rows already in the file stay, also when a page can't be read."""
import csv
import html
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from picks import data, players
from picks.data import D, read_csv

OUT, COLS = HERE / "exhibitions.csv", ["date", "team", "opponent", "source"]
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
WORD = re.compile(r"\bexhibition\b|\(\s*exh?\.?\s*\)|\bexh\.|\bscrimmage\b", re.I)
DAY = re.compile(r"(20\d\d)-(\d\d)-(\d\d)T|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? (\d{1,2})\b", re.I)


def find(raw, games, year):
    """The team's matches {(date, opponent)} that its page marks as exhibitions. The mark has to sit next to the match's date,
    with the opponent's name close by."""
    raw = re.sub(r"<style.*?</style>", " ", raw, flags=re.S)
    text = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", raw)).split())
    out = set()
    for m in WORD.finditer(text):
        a = max(0, m.start() - 350)
        near = text[a:m.end() + 350]
        days = []
        for d in DAY.finditer(near):
            y, mo, dd = (d[1], d[2], d[3]) if d[1] else (year, MONTHS.index(d[4].lower()) + 1, d[5])
            days.append((min(abs(a + d.start() - m.start()), abs(a + d.end() - m.start())), f"{int(y)}-{int(mo):02}-{int(dd):02}"))
        for day, opp in games:
            name = players.words(re.sub(r"\(.*?\)", "", opp).replace("St.", "").replace("Int'l", ""))
            if any(x == day for _, x in sorted(days)[:1]) and name and name[-1] in near.lower():
                out.add((day, opp))
    return out


def main(year):
    games = {}
    for r in read_csv(D / f"schedule_{year}.csv"):
        games.setdefault(r["team"], set()).add((r["date"], r["opponent"]))
    for r in data.all_results():
        if r["date"][:4] == str(year):
            games.setdefault(r["home"], set()).add((r["date"], r["away"]))
            games.setdefault(r["away"], set()).add((r["date"], r["home"]))

    def look(r):
        url = re.sub(r"/roster.*", f"/schedule/{year}", r["url"])
        for wait in (0, 3):
            time.sleep(wait)
            try:
                raw = players._page(url)
                seen = re.findall(r"<title>.*?(20\d\d)", raw, re.S)
                return r["team"], url, find(raw, games.get(r["team"], ()), year) if str(year) in seen or not seen else None
            except Exception:
                pass
        return r["team"], url, None

    rows = {(x["date"], frozenset((x["team"], x["opponent"]))): x for x in read_csv(OUT)}
    failed = []
    with ThreadPoolExecutor(12) as pool:
        for team, url, got in pool.map(look, read_csv(D / "roster_pages.csv")):
            if got is None:
                failed.append(team)
            for day, opp in got or ():
                rows.setdefault((day, frozenset((team, opp))), dict(date=day, team=team, opponent=opp, source=url))
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(sorted(rows.values(), key=lambda x: (x["date"], x["team"])))
    print(f"{year}: {len(rows)} exhibitions on file. Could not read {len(failed)} schools: {', '.join(failed)}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else date.today().year)
