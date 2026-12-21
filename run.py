"""python run.py make             results for yesterday, picks for today
   python run.py publish          post whatever is made but not posted yet
   python run.py check            is the NCAA schedule loaded for the next week (or opening week)
   python run.py backtest [YEAR]  how good the model was on a past season
"""
import json, os, sys
from datetime import date, timedelta
from picks import cards, data, instagram, model, players
from picks.data import D, ROOT, read_csv, write_csv

CFG = json.loads((ROOT / "config.json").read_text())
PICKS, POSTED = D / "picks.csv", D / "posted.json"
COLS = ["date", "time", "away", "home", "neutral", "p_home", "made_at", "home_sets", "away_sets", "hit"]


def load_picks():
    rows = read_csv(PICKS)
    for r in rows:
        r["p_home"], r["neutral"] = float(r["p_home"]), int(r["neutral"])
        r["hit"] = None if r["hit"] == "" else r["hit"] == "True"
        for c in ("home_sets", "away_sets"):
            r[c] = int(r[c]) if r[c] else None
    return rows


def save_picks(rows):
    write_csv(PICKS, [{**r, "p_home": f"{r['p_home']:.4f}", "hit": "" if r["hit"] is None else r["hit"]}
                      for r in rows], COLS)


def conf(g):
    return max(g["p_home"], 1 - g["p_home"])


def fav(g):
    return cards.name(g["home"] if g["p_home"] >= 0.5 else g["away"])


def dog(g):
    return cards.name(g["away"] if g["p_home"] >= 0.5 else g["home"])


def record(rows):
    done = [r for r in rows if r["hit"] is not None]
    w = sum(r["hit"] for r in done)
    return w, len(done) - w


def grade(picks, results):
    """Fill in final scores. A pick itself is never changed."""
    final = {}
    for r in results:
        final.setdefault((r["date"], frozenset((r["home"], r["away"]))), []).append(r)
    for p in picks:
        got = final.get((p["date"], frozenset((p["home"], p["away"]))))
        if p["hit"] is None and got:
            r = got.pop(0)
            hs, as_ = int(r["home_sets"]), int(r["away_sets"])
            if r["home"] != p["home"]:
                hs, as_ = as_, hs
            p.update(home_sets=hs, away_sets=as_, hit=(hs > as_) == (p["p_home"] >= 0.5))


def make_picks(day, games, m, stamp, now_epoch=None):
    m.start_season(day.year)
    out = []
    for g in games:
        started = not g["pre"] or (now_epoch and g["epoch"] and g["epoch"] <= now_epoch)
        if not started:
            out.append(dict(date=day.isoformat(), time=g["time"], away=g["away"], home=g["home"],
                            neutral=g["neutral"], p_home=m.predict(g["home"], g["away"], g["neutral"]),
                            made_at=stamp, home_sets=None, away_sets=None, hit=None, epoch=g["epoch"] or 9e12))
    return sorted(out, key=lambda g: g["epoch"])


def picks_post(day, games, season, folder):
    close, sure = min(games, key=conf), max(games, key=conf)
    w, l = record(season)
    n = len(games)
    notes = [("Closest call", f"{fav(close)} {cards.pct(conf(close))} over {dog(close)}")]
    if n > 1:
        notes.append(("Surest pick", f"{fav(sure)} {cards.pct(conf(sure))} over {dog(sure)}"))
    if w + l:
        notes.append(("Season record", f"{w}-{l} ({cards.pct(w / (w + l))} right)"))
    ims = [cards.cover(CFG, day, "Win chances for", str(n),
                       "D1 and D2 men's match" + ("es today" if n > 1 else " today"), notes)]
    ims += cards.pages(CFG, "Today's picks", day, games)
    cap = (f"{cards.nice_date(day)}: win chances for {'all ' if n > 1 else ''}{n} D1 and D2 men's "
           f"match{'es' if n > 1 else ''}.\n\nClosest call: {notes[0][1]}.\n\n"
           + (f"Season record: {w}-{l}.\n" if w + l else "")
           + f"Percentages come from my rating model. Results tomorrow.\n\n{CFG['hashtags']}")
    cards.save(ims, folder, "picks")
    (folder / "picks_caption.txt").write_text(cap, encoding="utf-8")


def results_post(day, games, season, folder):
    w, l = record(games)
    sw, sl = record(season)
    miss = [g for g in games if not g["hit"]]
    good = [g for g in games if g["hit"]]
    notes = [("Season record", f"{sw}-{sl} ({cards.pct(sw / (sw + sl))} right)")]
    if miss:
        b = max(miss, key=conf)
        notes.append(("Worst miss", f"Had {fav(b)} at {cards.pct(conf(b))}, {dog(b)} won"))
    if good:
        b = min(good, key=conf)
        notes.append(("Best call", f"{fav(b)} over {dog(b)} at {cards.pct(conf(b))}"))
    order = sorted(games, key=lambda g: (g["hit"], -conf(g)))
    ims = [cards.cover(CFG, day, "How the picks did", f"{w}-{l}", f"{cards.pct(w / (w + l))} right", notes)]
    ims += cards.pages(CFG, "Results", day, order, result=True)
    cap = (f"{cards.nice_date(day)}: the picks went {w}-{l}. Season: {sw}-{sl}.\n\n"
           + (f"{notes[1][0]}: {notes[1][1]}.\n\n" if len(notes) > 1 else "")
           + f"Every pick was locked before first serve.\n\n{CFG['hashtags']}")
    cards.save(ims, folder, "results")
    (folder / "results_caption.txt").write_text(cap, encoding="utf-8")


def make():
    now = data.now_et()
    today, yday = now.date(), now.date() - timedelta(days=1)
    data.update_results(yday)
    results = data.all_results()
    picks = load_picks()
    grade(picks, results)
    save_picks(picks)
    if today.month <= 5 or today.month >= 11:
        upcoming = today.year + (today.month >= 11)
        for step in (lambda: players.update_boxes(results, today),
                     lambda: players.update_rosters(upcoming, today)):
            try:
                step()
            except Exception as e:                      # picks still go out without player data
                print(f"player data problem, carrying on: {e!r}")
    season = [p for p in picks if p["date"][:4] == str(today.year)]
    y = [p for p in picks if p["date"] == yday.isoformat() and p["hit"] is not None]
    if y and not (ROOT / "posts" / yday.isoformat() / "results_caption.txt").exists():
        results_post(yday.isoformat(), y, season, ROOT / "posts" / yday.isoformat())
        print(f"results for {yday}: {record(y)}")
    if any(p["date"] == today.isoformat() for p in picks):
        print("today's picks are already locked")
    else:
        shares, _ = players.shares()
        lineups = {}
        for r in read_csv(D / "boxes.csv"):
            lineups.setdefault(r["gid"], {}).setdefault(r["team"], set()).add(players.key(r["player"]))
        m = model.build(results, today.isoformat(), shares, players.rosters(), lineups)
        new = make_picks(today, data.games_on(today), m, now.isoformat(timespec="minutes"), now.timestamp())
        if new:
            picks_post(today.isoformat(), new, season, ROOT / "posts" / today.isoformat())
            picks += new
        print(f"{len(new)} picks for {today}")
    save_picks(picks)


def publish():
    if not instagram.enabled():
        print("No Instagram keys set, so nothing was posted. Images are in the posts folder.")
        return
    posted = json.loads(POSTED.read_text()) if POSTED.exists() else {}
    today = data.now_et().date()
    base = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{os.environ['POST_SHA']}/"
    for day, kind in ((today - timedelta(days=1), "results"), (today, "picks")):
        folder = ROOT / "posts" / day.isoformat()
        cap = folder / f"{kind}_caption.txt"
        key = f"{day} {kind}"
        if cap.exists() and key not in posted:
            urls = [base + p.relative_to(ROOT).as_posix() for p in sorted(folder.glob(f"{kind}_*.jpg"))]
            posted[key] = instagram.publish(urls, cap.read_text(encoding="utf-8"))
            POSTED.write_text(json.dumps(posted, indent=1))
            print("posted", key)


def check():
    today = data.now_et().date()
    start = max(today, date(today.year + (today.month >= 6), 1, 6))
    counts = {}
    for i in range(7):
        d = start + timedelta(days=i)
        counts[d] = len(data.games_on(d))
        print(f"{d:%a %b} {d.day}: {counts[d]} matches")
    if not any(counts.values()):
        print("SCHEDULE IS EMPTY for this week. If it is still empty the day before opening night, "
              "fill in data/manual_games.csv.")


def backtest(year):
    shares, _ = players.shares()
    m = model.Ratings(shares, {st: set(d) for st, d in shares.items()})
    out = []
    for g in sorted(data.all_results(), key=lambda g: g["date"]):
        m.start_season(int(g["date"][:4]))
        neu = str(g["neutral"]) == "1"
        hs, as_ = int(g["home_sets"]), int(g["away_sets"])
        if g["date"][:4] == year:
            p = m.predict(g["home"], g["away"], neu)
            out.append((max(p, 1 - p), (p >= 0.5) == (hs > as_)))
        m.update(g["home"], g["away"], hs, as_, neu)
    if not out:
        sys.exit(f"no results stored for {year}")
    print(f"{year}: {sum(h for _, h in out)}/{len(out)} right ({sum(h for _, h in out) / len(out):.1%})")
    for lo in (0.5, 0.6, 0.7, 0.8, 0.9):
        b = [(p, h) for p, h in out if lo <= p < lo + 0.1]
        if b:
            print(f"  picks at {lo:.0%}-{lo + .1:.0%}: said {sum(p for p, _ in b) / len(b):.0%}, "
                  f"won {sum(h for _, h in b) / len(b):.0%} ({len(b)} matches)")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "make"
    if cmd == "backtest":
        backtest(sys.argv[2] if len(sys.argv) > 2 else "2025")
    elif cmd in ("make", "publish", "check"):
        {"make": make, "publish": publish, "check": check}[cmd]()
    else:
        sys.exit(__doc__)
