"""Saves each school's full 2027 roster for the team pages.

    python site/rosters.py           reads every page in data/roster_pages.csv

Writes site/rosters_2027.csv. A page that can't be read, or still shows last year, keeps whatever was saved before.
Nothing in data/ is changed, and the picks don't use this file."""
import csv, html, re, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from picks import players                                    # noqa: E402
from picks.data import D, read_csv                           # noqa: E402

SEASON = 2027
COLS = ["team", "number", "player", "pos", "year", "height", "home", "checked"]
OUT = HERE / f"rosters_{SEASON}.csv"
POS = {"outside hitter": "OH", "opposite": "OPP", "opposite hitter": "OPP", "middle blocker": "MB", "middle hitter": "MB", "middle": "MB",
       "setter": "S", "libero": "L", "defensive specialist": "DS", "right side": "RS", "right side hitter": "RS", "pin hitter": "PIN", "o": "OPP", "op": "OPP", "opp": "OPP", "oppo": "OPP", "mid": "MB", "outside": "OH"}
YEAR = {"freshman": "Fr.", "sophomore": "So.", "junior": "Jr.", "senior": "Sr.", "graduate": "Gr.", "graduate student": "Gr.", "fifth year": "5th", "5th yr.": "5th", "fy.": "Fr."}


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def pos(s):
    s = re.sub(r"(?i)\s*is captain", "", s)
    return "/".join(POS.get(p.strip().lower(), p.strip().upper() if len(p.strip()) <= 4 else p.strip()) for p in re.split(r"[/,]", s) if p.strip())


def year(s):
    red = re.match(r"(?i)(redshirt|r-|rs[. -])\s*(.+)", s)
    base = red[2] if red else s
    return ("R-" if red else "") + YEAR.get(base.lower(), base)


def height(s):
    n = re.findall(r"\d+", s)
    return f"{n[0]}'{n[1]}\"" if len(n) >= 2 else f"{n[0]}'0\"" if n else ""


def parse(raw):
    """Players from the three page layouts the schools use."""
    def one(block, rx):
        m = re.search(rx, block, re.S)
        return text(m[1]) if m else ""
    out = []
    if "sidearm-roster-player-container" in raw:
        for b in raw.split("sidearm-roster-player-container")[1:]:
            c = lambda k: rf'class="sidearm-roster-player-{k}[^"]*"[^>]*>(.*?)</span>'
            out.append((one(b, c("jersey-number")), one(b, r"<h[23][^>]*>(.*?)</h[23]>"),
                        one(b, r'sidearm-roster-player-position-long-short[^"]*"[^>]*>(.*?)</span>') or one(b, r'class="text-bold"[^>]*>(.*?)</span>'),
                        one(b, c("academic-year")), one(b, c("height")), one(b, c("hometown"))))
    elif 'class="s-person-card ' in raw:
        for b in re.split(r'class="s-person-card ', raw)[1:]:
            c = lambda k: rf'<span class="sr-only">{k}</span>(.*?)</span>'
            num = one(b, r"jersey number (\w+) full bio")
            out.append((num, one(b, r"<h3[^>]*>(.*?)</h3>"), one(b, c("Position")), one(b, c("Academic Year")), one(b, c("Height")), one(b, c("Hometown"))))
    elif 'class="roster-card-item"' in raw:
        for b in raw.split('class="roster-card-item"')[1:]:
            f = {text(k).lower(): text(v) for k, v in re.findall(
                r'profile-field__label"[^>]*>(.*?)</span>.*?profile-field__value"[^>]*>(.*?)</(?:span|div)>', b, re.S)}
            g = lambda *ks: next((v for k, v in f.items() if any(x in k for x in ks)), "")
            # some of these sites show the values without labels, so go by what they look like
            f.update({text(k).lower(): text(v) for k, v in re.findall(r'field-content__title"[^>]*>(.*?)</strong>.*?field-content__value[^>]*>(.*?)</span>', b, re.S)})
            loose = [text(v) for v in re.findall(r'__value--basic"[^>]*>(.*?)</span>', b, re.S)]
            tall = next((v for v in loose if re.match(r"[5-7]\D+\d{1,2}\D*$", v)), "")
            cls = next((v for v in loose if re.match(r"(?i)(r-|rs|redshirt|fr|so|jr|sr|gr|fresh|soph|jun|sen|[1-6](st|nd|rd|th))", v)), "")
            out.append((one(b, r'roster-card-item__(?:jersey-)?number"[^>]*>(.*?)</').lstrip("#"),
                        one(b, r'<a[^>]*class="roster-card-item__(?:name|title)[^"]*"[^>]*>(.*?)</a>'),
                        g("position") or one(b, r'roster-card-item__position"[^>]*>(.*?)</'), g("class", "year") or cls, g("height") or tall,
                        g("hometown") or one(b, r'__value--hometown"[^>]*>(.*?)</span>')))
    seen, rows = set(), []
    for n, who, p, y, h, home in out:
        # staff have no number, position or class, and some pages list everyone twice
        if who and who.lower() not in seen and (n or p) and (p or y):
            seen.add(who.lower())
            rows.append(dict(number=n, player=who, pos=pos(p), year=year(y), height=height(h), home=home))
    return rows


def read(team, url):
    raw = players._page(url)
    if not players.right_season(raw, SEASON):
        raise ValueError(f"page is not showing {SEASON}")
    rows = parse(raw)
    if not 8 <= len(rows) <= 45:
        raise ValueError(f"found {len(rows)} players, expected 8 to 45")
    return rows


if __name__ == "__main__":
    have = {}
    for r in (csv.DictReader(OUT.open(encoding="utf-8")) if OUT.exists() else ()):
        have.setdefault(r["team"], []).append(r)
    pages = read_csv(D / "roster_pages.csv")

    def job(r):
        try:
            return r["team"], read(r["team"], r["url"]), None
        except Exception as e:                               # one broken page never stops the rest
            return r["team"], None, e
    bad = []
    with ThreadPoolExecutor(8) as ex:
        for team, rows, err in ex.map(job, pages):
            if rows:
                have[team] = [dict(team=team, **x, checked=date.today().isoformat()) for x in rows]
            else:
                bad.append(f"{team} ({err})")
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        for team in sorted(have):
            w.writerows(have[team])
    print(f"rosters: {len(have)} teams saved, {len(bad)} pages not read" + "".join("\n  " + b for b in bad))
