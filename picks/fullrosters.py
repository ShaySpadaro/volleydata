"""Everyone on a school's roster page, freshmen included, with number, position, class and height. Saved in data/full_rosters.csv
each time a roster page is read. Only for showing rosters: the ratings use data/rosters.csv, which has players with stats."""
import html, re

COLS = ["season", "team", "number", "player", "pos", "year", "height", "checked"]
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
                        one(b, c("academic-year")), one(b, c("height"))))
    elif 'class="s-person-card ' in raw:
        for b in re.split(r'class="s-person-card ', raw)[1:]:
            c = lambda k: rf'<span class="sr-only">{k}</span>(.*?)</span>'
            num = one(b, r"jersey number (\w+) full bio")
            out.append((num, one(b, r"<h3[^>]*>(.*?)</h3>"), one(b, c("Position")), one(b, c("Academic Year")), one(b, c("Height"))))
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
                        g("position") or one(b, r'roster-card-item__position"[^>]*>(.*?)</'), g("class", "year") or cls, g("height") or tall))
    seen, rows = set(), []
    for n, who, p, y, h in out:
        # staff have no number, position or class, and some pages list everyone twice
        if who and who.lower() not in seen and (n or p) and (p or y):
            seen.add(who.lower())
            rows.append(dict(number=n, player=who, pos=pos(p), year=year(y), height=height(h)))
    return rows


def read(raw, links):
    """The players on a page. links: the names in its player links, used alone when the layout is new to us or only part of it was read."""
    rows = parse(raw)
    if .8 * len(links) <= len(rows) <= 45:
        return rows
    return [dict(number="", player=" ".join(w.capitalize() for w in n), pos="", year="", height="")
            for n in sorted(links, key=lambda n: (n[-1], n))]
