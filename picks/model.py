"""Team ratings (Elo, adjusted for set score and rosters) turned into win percentages.

Settings are trained on the 2022-2026 seasons. Trained on 2022-2025 only, the same
method got 802 of 1,002 right on 2026.
"""
import math
from collections import defaultdict

P = dict(k=65.5752, early=1.5089, new_team=2.1581, home=55.8523, carry=0.8242,
         start=1000.0, mean=1500.0, win31=0.7324, win32=0.5753, scale=0.0085,
         returning=331.8429, returning_strength=0.253, transfers=603.554,
         typical_return=0.62, late=0.5,
         # Where a D1 or D2 school's first ever season starts. The best fit for the 15 schools that started
         # from 2023 to 2026. Their division and incoming transfers did not make it any better.
         new_program=1100.0)


def win_prob(diff):
    p = 1 / (1 + math.exp(-diff * P["scale"]))
    return min(0.99, max(0.01, p))


class Ratings:
    """shares: {(season, team): {player: share of production}}
    rosters: {(season, team): players known to be on the team before the season}
    programs: {(season, team)} of D1 and D2 schools in their first season"""

    def __init__(self, shares=None, rosters=None, programs=()):
        self.shares, self.rosters, self.programs = shares or {}, rosters or {}, set(programs)
        self.where = defaultdict(list)
        for (s, t), d in self.shares.items():
            for n, v in d.items():
                self.where[s, n].append((t, v))
        self.r, self.last, self.played, self.known, self.season = {}, {}, {}, set(), None
        self.seen = {}

    def roster_shift(self, team, players):
        """Rating points for who came back and who transferred in."""
        prev, base = self.shares.get((self.season - 1, team)), self.last.get(team)
        if not prev or base is None or not players:
            return 0.0
        gap = sum(prev.get(n, 0) for n in players) - P["typical_return"]
        shift = gap * (P["returning"] + P["returning_strength"] * (base - P["mean"]))
        for n in players:
            if n not in prev:
                for old, share in self.where.get((self.season - 1, n), ()):
                    if old != team:
                        shift += P["transfers"] * share * max(0, 1 + (self.last.get(old, P["start"]) - base) / 400)
        return shift

    def start_season(self, season):
        """Pull each team toward average, then adjust for its roster."""
        if season == self.season:
            return
        self.last, self.season = dict(self.r), season
        self.played, self.seen = {}, {}
        for t, v in self.last.items():
            self.r[t] = (P["mean"] + P["carry"] * (v - P["mean"])
                         + self.roster_shift(t, self.rosters.get((season, t))))

    def rating(self, team):
        """A team with no match yet gets a starting guess."""
        return self.r.get(team, P["new_program"] if (self.season, team) in self.programs else P["start"])

    def diff(self, home, away, neutral=False):
        return (self.rating(home) - self.rating(away)
                + (0 if neutral else P["home"]))

    def predict(self, home, away, neutral=False):
        """Chance that the home team wins."""
        return win_prob(self.diff(home, away, neutral))

    def _k(self, team):
        k = P["k"] * (1 + P["early"] * math.exp(-self.played.get(team, 0) / 5))
        return k if team in self.known else k * P["new_team"]

    def update(self, home, away, hs, as_, neutral=False, lineups=None):
        expected = 1 / (1 + 10 ** (-self.diff(home, away, neutral) / 400))
        credit = {0: 1.0, 1: P["win31"], 2: P["win32"]}[min(hs, as_)]
        score = credit if hs > as_ else 1 - credit
        kh, ka = self._k(home), self._k(away)
        self.r[home] = self.rating(home) + kh * (score - expected)
        self.r[away] = self.rating(away) - ka * (score - expected)
        for t in (home, away):
            self.played[t] = self.played.get(t, 0) + 1
            if self.played[t] > 8:
                self.known.add(t)
            # No roster page for this team: learn the roster from its first two box scores.
            if lineups and lineups.get(t) and (self.season, t) not in self.rosters:
                s = self.seen.setdefault(t, [0, set()])
                s[0] += 1
                s[1] |= lineups[t]
                if s[0] == 2:
                    self.r[t] += P["late"] * self.roster_shift(t, s[1])


def build(results, before=None, shares=None, rosters=None, lineups=None, programs=()):
    """Ratings from every result strictly before a date (YYYY-MM-DD).
    For finished seasons, the roster is everyone who played."""
    now = int((before or "9999")[:4])
    past = {st: set(d) for st, d in (shares or {}).items() if st[0] < now}
    m = Ratings(shares, {**past, **(rosters or {})}, programs)
    for g in sorted(results, key=lambda g: g["date"]):
        if before and g["date"] >= before:
            break
        m.start_season(int(g["date"][:4]))
        m.update(g["home"], g["away"], int(g["home_sets"]), int(g["away_sets"]),
                 str(g.get("neutral", 0)) == "1", (lineups or {}).get(g.get("gid") or None))
    return m
