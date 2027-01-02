"""Saves a pasted AVCA coaches poll (National Collegiate Men, D1 and D2) for the tags on the Rankings page.

    python site/avca.py 2027-01-18 < pasted.txt

Any list with a rank and a school on each line works. Ties can be written 18-T, T18, or as the same number twice.
Goes to site/avca_poll.csv, where the newest date is the one shown. Sending a poll again for the same date replaces it."""
import csv, re, sys, unicodedata
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from picks import sheet                                       # noqa: E402
from picks.data import D, read_csv                            # noqa: E402

OUT = HERE / "avca_poll.csv"
ALSO = {"usc": "Southern California", "ucsb": "UC Santa Barbara", "uci": "UC Irvine", "ucsd": "UC San Diego", "lbsu": "Long Beach St.",
        "cal state northridge": "CSUN", "concordia university irvine": "CUI", "concordia": "CUI", "loyola": "Loyola Chicago",
        "loyola university chicago": "Loyola Chicago", "brigham young": "BYU", "purdue fort wayne": "Purdue Fort Wayne",
        "pfw": "Purdue Fort Wayne", "gmu": "George Mason", "penn state university": "Penn St.", "hawai i": "Hawaii"}


def plain(s):
    s = unicodedata.normalize("NFD", s.replace("\u02bb", "").replace("\u2018", "").replace("\u2019", "").replace("'", ""))
    return " ".join(re.findall(r"[a-z&]+", "".join(c for c in s if not unicodedata.combining(c)).lower()))


def poll(raw):
    known = {}
    for r in read_csv(D / "teams_2027.csv"):
        for n in (r["team"], sheet.full(r["team"])):
            known[plain(n)] = r["team"]
    known.update({plain(k): v for k, v in ALSO.items()})
    out, lost = [], []
    for x in re.split(r"(?i)others receiving|dropped out", raw)[0].splitlines():
        m = re.match(r"^[\s|*#T-]*(\d{1,2})(?:\s*-?\s*T)?[\s|.):,-]+(?:\[)?([^\d\[|\t(]*[A-Za-z][^\d\[|\t(]*)", x)
        if m and 1 <= int(m[1]) <= 25:
            team = known.get(plain(m[2]))
            (out if team else lost).append((int(m[1]), team or m[2].strip()))
    return out, lost


if __name__ == "__main__":
    day = str(date.fromisoformat(sys.argv[1]))
    rows, lost = poll(sys.stdin.read())
    if lost or len(rows) < 15 or len({t for _, t in rows}) != len(rows) or rows != sorted(rows, key=lambda r: r[0]):
        sys.exit(f"nothing saved. Read {len(rows)} teams, could not place {lost}, got {rows}")
    old = [(r["date"], r["rank"], r["team"]) for r in read_csv(OUT) if r["date"] != day]
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", "rank", "team"])
        w.writerows(old + [(day, *r) for r in rows])
    print(f"{day}: " + ", ".join(f"{r} {t}" for r, t in rows))
