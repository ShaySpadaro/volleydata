"""The one-off 2027 preseason ranking: rating, last season, returning production and schedule strength."""
from . import cards as c, data, model, players, sheet
from .data import D, read_csv

SEASON = 2027


def table():
    """One row per ranked team, best first. Points come from data/rankings.csv."""
    results, (shares, _), rosters = data.all_results(), players.shares(), players.rosters()
    m = model.build(results, f"{SEASON - 1}-12-25", shares, rosters)
    m.start_season(SEASON)                                  # m.last is now every team's rating at the end of 2026
    by_name = {c.name(t): t for t in m.r}
    rank = [(by_name[r["team"]], int(r["rating"])) for r in read_csv(D / "rankings.csv")]
    opponents = {}
    for r in results:
        if r["date"][:4] == str(SEASON - 1):
            for a, b in ((r["home"], r["away"]), (r["away"], r["home"])):
                opponents.setdefault(a, []).append(b)
    teams = [t for t, _ in rank]
    sos = {t: sum(m.last[o] for o in opponents[t]) / len(opponents[t]) for t in teams}

    def places(v):
        return {t: i for i, t in enumerate(sorted(teams, key=lambda t: -v[t]), 1)}
    last, hard = places(m.last), places(sos)
    rec, _ = sheet.records(results, data.date(SEASON - 1, 12, 25))
    out = []
    for t, p in rank:
        prev, now = shares[SEASON - 1, t], rosters.get((SEASON, t))
        out.append(dict(team=t, pts=p, w=rec[t][0], l=rec[t][1], last=last[t], sos=hard[t], sos_rating=sos[t],
                        back=sum(prev.get(n, 0) for n in now) if now else None))
    return out


def slides(rows, sos_name="2026 SOS", note="SOS: 1 = hardest schedule"):
    x = {r["team"]: r for r in rows}
    cols = [("PTS", lambda t, p: p, lambda t, v: f"{v:,.0f}"),
            ("2026 W-L", lambda t, p: x[t]["w"] / (x[t]["w"] + x[t]["l"]), lambda t, v: f"{x[t]['w']}-{x[t]['l']}"),
            ("2026 RANK", lambda t, p: -x[t]["last"], lambda t, v: str(-v)),
            ("RETURNING", lambda t, p: x[t]["back"], lambda t, v: f"{v:.0%}"),
            (sos_name, lambda t, p: -x[t]["sos"], lambda t, v: str(-v))]
    return sheet.draw(data.date(SEASON - 1, 12, 28), [(r["team"], r["pts"]) for r in rows], {}, {}, {}, [],
                      cols, "=PRESEASON_RANK(every D1 and D2 team, 2027)", note)
