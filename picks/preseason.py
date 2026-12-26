"""The one-off 2027 preseason ranking: rating, conference, predicted record, schedule strength and returning production.

Needs data/schedule_2027.csv, one row per team per regular season match, read from the schools' sites on 2026-12-25."""
from PIL import Image
from . import cards, data, model, players, sheet
from .data import D, read_csv

SEASON = 2027
# No schedule we could find, only what opponents list. Shown as a dash.
PARTIAL = {"Jessup", "Dominican (NY)", "P.R.-Rio Piedras"}
SHORT = {"Barry"}                       # only part of the schedule is posted (12 matches, 27 last year), shown with a *
# Shay wants it in for the IVA, though four matches are too few for the monthly ranking.
EXTRA = {"P.R.-Rio Piedras"}


def ratings():
    """The same ratings the daily run makes."""
    shares, _ = players.shares()
    rosters, lineups = players.rosters(), {}
    for r in read_csv(D / "boxes.csv"):
        lineups.setdefault(r["gid"], {}).setdefault(r["team"], set()).add(players.key(r["player"]))
    m = model.build(data.all_results(), f"{SEASON - 1}-12-25", shares, rosters, lineups, data.new_programs())
    m.start_season(SEASON)
    return m, shares, rosters


def table():
    """One row per ranked team, best first.

    SOS works like the NFL's, but from ratings: the average share of matches this
    schedule's teams would win against an average ranked team. Repeat opponents count every time. Unrated opponents get the model's starting rating."""
    m, shares, rosters = ratings()
    listed = {r["team"] for r in read_csv(D / f"teams_{SEASON}.csv")}
    rank = sorted((t for t in m.r if (t in m.known or t in EXTRA) and t in listed), key=lambda t: -m.r[t])
    average = sum(m.r[t] for t in rank) / len(rank)
    games = {}
    for r in read_csv(D / f"schedule_{SEASON}.csv"):
        games.setdefault(r["team"], []).append(r)
    out = []
    for t in rank:
        g = games[t]
        sos = sum(model.win_prob(m.rating(x["opponent"]) - average) for x in g) / len(g)
        wins = sum(1 - m.predict(x["opponent"], t) if x["site"] == "away" else
                   m.predict(t, x["opponent"], x["site"] == "neutral") for x in g)
        prev, now = shares[SEASON - 1, t], rosters.get((SEASON, t))
        full = t not in PARTIAL
        out.append(dict(team=t, pts=round(m.r[t]), matches=len(g), w=round(wins) if full else None,
                        l=len(g) - round(wins) if full else None, sos=sos if full else None,
                        back=sum(prev.get(n, 0) for n in now) if now else None))
    return out


def badges():
    """{team: conference logo}. The IVA has no logo we could find, so its file is plain letters. All are drawn with about the same area so wide ones do not look small."""
    art, out = {}, {}
    for r in read_csv(D / f"conferences_{SEASON}.csv"):
        k = r["conference"]
        if k not in art:
            g = Image.open(D / "conference_logos" / f"{k.lower().replace(' ', '-')}.png").convert("RGBA")
            f = min(98 / g.width, 46 / g.height, (2900 / (g.width * g.height)) ** .5)
            art[k] = g.resize((round(g.width * f), round(g.height * f)), Image.LANCZOS)
        out[r["team"]] = art[k]
    return out


def slides(rows):
    x = {r["team"]: r for r in rows}

    def star(t):
        return "*" if t in SHORT else ""

    def note(teams):
        out = "SOS: higher = harder" + (", * = partial schedule" if SHORT & set(teams) else "")
        gaps = any(x[t]["w"] is None or x[t]["back"] is None for t in teams)
        return [out] + (["- = couldn't find it online"] if gaps else [])
    cols = [("PTS", lambda t, p: p, lambda t, v: f"{v:,.0f}"),
            ("2027 PROJ.", lambda t, p: x[t]["w"] / x[t]["matches"] if x[t]["w"] is not None else None,
             lambda t, v: f"{x[t]['w']}-{x[t]['l']}{star(t)}"),
            ("SOS", lambda t, p: x[t]["sos"], lambda t, v: f"{v:.3f}".lstrip("0") + star(t)),
            ("RETURNING\nPRODUCTION", lambda t, p: x[t]["back"], lambda t, v: f"{v:.0%}")]
    return sheet.draw(data.date(SEASON - 1, 12, 28), [(r["team"], r["pts"]) for r in rows], {}, {}, {}, [], cols,
                      f"=PRESEASON_RANK({len(rows)} D1 and D2 teams, {SEASON})", note, badges().get)


def make(folder):
    """Saves the slides, and the ranking the first monthly post is compared with, which leaves out EXTRA."""
    rows = table()
    cards.save(slides(rows), folder, "rankings")
    sheet.remember(data.date(SEASON - 1, 12, 22), [(r["team"], r["pts"]) for r in rows if r["team"] not in EXTRA])
    return rows
