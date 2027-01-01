"""Drafts the blog entry for a match day from the bot's real numbers.

    python site/daily.py [YYYY-MM-DD]      default is today, US Eastern

Writes site/posts/<date>.md: the last match day's results, the biggest miss and today's matches to watch.
No matches that day means no entry. An entry that is already there is left alone, so edits are safe."""
import sys
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from picks import data, sheet                                # noqa: E402
from picks.data import D, read_csv                           # noqa: E402

name = sheet.full
pct = lambda p: f"{round(p * 100)}%"
count = lambda n, w="match", ws="matches": f"{n} {w if n == 1 else ws}"
sure = lambda g: max(g["p"], 1 - g["p"])


def load():
    out = []
    for r in read_csv(D / "picks.csv"):
        g = {**r, "p": float(r["p_home"]), "neutral": r["neutral"] == "1", "hit": None if r["hit"] == "" else r["hit"] == "True"}
        g["fav"], g["dog"] = (r["home"], r["away"]) if g["p"] >= .5 else (r["away"], r["home"])
        if g["hit"] is not None:
            g["won"], g["lost"] = (g["fav"], g["dog"]) if g["hit"] else (g["dog"], g["fav"])
            a, b = int(r["home_sets"]), int(r["away_sets"])
            g["score"] = f"{max(a, b)}-{min(a, b)}"
        out.append(g)
    return out


def match(g):
    return f"{name(g['away'])} {'vs' if g['neutral'] else 'at'} {name(g['home'])}"


def standout(g):
    """The winner's or loser's kill leader, if the box score is in."""
    top = [r for r in read_csv(D / "leaders.csv") if r["gid"] and r["gid"] == g["gid"] and r["stat"] == "kills"
           and r["player"].strip()]
    return f" {top[0]['player']} led the match with {top[0]['value']} kills for {name(top[0]['team'])}." if len(top) == 1 else ""


def results(done, day, today):
    when = "Last night" if today - day == timedelta(days=1) else f"On {day:%A}"
    w = sum(g["hit"] for g in done)
    out = [f"{when} the algorithm went {w}-{len(done) - w}."]
    miss = sorted((g for g in done if not g["hit"]), key=sure, reverse=True)
    if miss:
        g = miss[0]
        out[0] += (f" The biggest miss: it gave {name(g['won'])} a {pct(1 - sure(g))} chance against {name(g['lost'])}, "
                   f"and {name(g['won'])} won {g['score']}.{standout(g)}")
        if len(miss) > 1 and sure(miss[1]) >= .6:
            g = miss[1]
            out.append(f"It also had {name(g['lost'])} at {pct(sure(g))}. {name(g['won'])} won that one {g['score']}.")
    else:
        out[0] += " Nothing missed." if len(done) > 1 else ""
    return out, (miss[0] if miss else None)


def ahead(games):
    """games come best matchup first."""
    fair = [g for g in games if sure(g) < .9]
    close = min(fair or games, key=sure)
    out = [f"{count(len(games))}. "
           + (f"The closest call is {match(close)}: {name(close['fav'])} at {pct(sure(close))}." if len(games) > 1 else
              f"{match(close)}, with {name(close['fav'])} at {pct(sure(close))}.")]
    big = next((g for g in fair if g is not close), None)
    if big:
        out.append(f"The strongest matchup on paper{' after that' if games[0] is close else ''} is {match(big)}. "
                   f"{name(big['fav'])} is the pick at {pct(sure(big))}.")
    lock = max(games, key=sure)
    if lock not in (close, big) and sure(lock) >= .8:
        out.append(f"The one it's surest about: {name(lock['fav'])} over {name(lock['dog'])}, {pct(sure(lock))}.")
    return out, close


def draft(day):
    picks, iso = load(), day.isoformat()
    today = [g for g in picks if g["date"] == iso]
    if not today:
        return None
    before = [g for g in picks if g["date"] < iso and g["date"][:4] == iso[:4]]
    last = max((g["date"] for g in before), default=None)
    done = [g for g in before if g["date"] == last and g["hit"] is not None]
    now, close = ahead(today)
    body, miss = [], None
    if done:
        text, miss = results(done, date.fromisoformat(last), day)
        open_ = sum(g["date"] == last and g["hit"] is None for g in before)
        if open_:
            text.append(f"{count(open_)} from that day {'has' if open_ == 1 else 'have'} no result yet.")
        season = [g["hit"] for g in before if g["hit"] is not None]
        if len(season) > len(done):
            text.append(f"That makes it {sum(season)}-{len(season) - sum(season)} on the season, {pct(sum(season) / len(season))} right. "
                        "[Every pick is on the record](#record).")
        body += text + [f"## {day:%A}'s matches"]
    body += now + [f"[All of {day:%A}'s win chances](#picks-{iso})"]
    if miss and sure(miss) >= .7:
        title = f"{name(miss['won'])} had a {pct(1 - sure(miss))} chance and won"
    elif sure(close) <= .55:
        title = f"{match(close)} is basically a coin flip"
    else:
        title = f"{count(len(today))} on {day:%A}, and {match(close)} is the closest"
    bits = ([f"{sum(g['hit'] for g in done)}-{sum(not g['hit'] for g in done)} last time out"] if done else []) + [f"{count(len(today))} on {day:%A}"]
    return f"title: {title}\ndate: {iso}\nsummary: {', '.join(bits)}.\n\n" + "\n\n".join(body) + "\n"


if __name__ == "__main__":
    day = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else data.now_et().date()
    path = HERE / "posts" / f"{day}.md"
    if path.exists():
        sys.exit(f"{path.name} is already there, left alone")
    text = draft(day)
    if text:
        path.write_text(text, encoding="utf-8")
    print(text or f"no matches on {day}, no entry")
