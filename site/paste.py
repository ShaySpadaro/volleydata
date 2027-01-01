"""Saves a roster that was copied off a school's page, for schools the bot can't read.

    python site/paste.py "George Mason" < pasted.txt

Reads the usual "number, name, position class height" lists, with or without links. Writes site/rosters_pasted.csv, which build.py
uses before anything the bot finds, so the daily roster check can't change it. Running it again for a school replaces that school."""
import csv, re, sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from picks import fullrosters as F                            # noqa: E402
from picks.data import D, read_csv                            # noqa: E402

OUT, COLS = HERE / "rosters_pasted.csv", ["team", "number", "player", "pos", "year", "height", "checked"]
CLASS = r"((?:R-|RS |Redshirt )?(?:Fr|So|Jr|Sr|Gr|Freshman|Sophomore|Junior|Senior|Graduate)\b\.?)"


def table(raw):
    """A pasted table: number, name, then class, position and height in any order. A missing number is left blank."""
    out = []
    for x in raw.splitlines():
        c = [re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", v).strip() for v in x.split("\t")]
        num = c.pop(0) if re.fullmatch(r"#?\d{1,2}", c[0]) or not c[0] else ""
        cls = next((v for v in c[1:] if re.fullmatch(r"(?i)R?-?(Fr|So|Jr|Sr|Gr)\.?", v)), "")
        tall = next((re.fullmatch(r"([5-7])\s*['’-]\s*(\d{1,2})\D*", v) for v in c[1:] if re.fullmatch(r"([5-7])\s*['’-]\s*(\d{1,2})\D*", v)), None)
        spot = next((v for v in c[1:] if re.fullmatch(r"(OH|OPP|MB|MH|S|L|DS|RS|PIN|UT|M)(/(OH|OPP|MB|MH|S|L|DS|RS|PIN|UT|M))*", v)), "")
        if cls and (tall or spot):
            base = re.sub(r"(?i)^R-?", "", cls).rstrip(".").capitalize() + "."
            out.append(dict(number=num.lstrip("#"), player=c[0], pos=F.pos(spot).replace("MH", "MB"),
                            year=("R-" if cls[0] in "Rr" else "") + base, height=f"{tall[1]}'{tall[2]}\"" if tall else ""))
    return out


def parse(raw):
    lines = [re.sub(r"^[*\s]+", "", re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", x)).strip() for x in raw.splitlines()]
    lines, out = [x for x in lines if x], []
    for i, x in enumerate(lines):
        m = re.match(r"(.*?)\s*" + CLASS + r"\s*(\d)\s*['’\-]\s*(\d{1,2})", x)
        if m and i >= 2 and re.fullmatch(r"#?\d{1,2}", lines[i - 2]):
            out.append(dict(number=lines[i - 2].lstrip("#"), player=lines[i - 1], pos=F.pos(m[1]).replace("MH", "MB"),
                            year=F.year(m[2]), height=f"{m[3]}'{m[4]}\""))
    return out


if __name__ == "__main__":
    team = sys.argv[1]
    if team not in {r["team"] for r in read_csv(D / "teams_2027.csv")}:
        sys.exit(f"{team} is not a team name in data/teams_2027.csv")
    raw = sys.stdin.read()
    if "\t" in raw:
        rows, numbers = table(raw), sum(x.count("\t") > 2 and not re.search(r"(?i)\bname\b.*\bpos", x) for x in raw.splitlines())
    else:
        rows, numbers = parse(raw), len(re.findall(r"(?m)^[*\s]*#?\d{1,2}\s*$", raw))
    if len(rows) != numbers or not rows:
        sys.exit(f"found {numbers} players in the text but read {len(rows)} players, nothing saved")
    keep = [r for r in read_csv(OUT) if r["team"] != team]
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(keep + [dict(team=team, checked=date.today().isoformat(), **r) for r in rows])
    print(f"{team}: {len(rows)} players saved")
    for r in rows:
        print("  ", *r.values())
