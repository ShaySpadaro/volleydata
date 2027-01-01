"""python run.py make             results for yesterday, picks for today
   python run.py sheet DATE       spreadsheet post for a past day, saved in the preview folder
   python run.py watch DATE "Name" "Name=reason"   players to watch again, with other names or reasons
   python run.py check            is the NCAA schedule loaded for the next week (or opening week)
   python run.py preview DATE     sample posts for a past day (YYYY-MM-DD), saved in the preview folder
   python run.py backtest [YEAR]  how good the model was on a past season
"""
import difflib, json, re, sys
from datetime import date, timedelta
from picks import cards, colors, data, logos, model, players, potw, sheet, teamstats, watch
from picks.data import D, ROOT, read_csv, write_csv

CFG = json.loads((ROOT / "config.json").read_text())
PICKS = D / "picks.csv"
COLS = ["date", "time", "away", "home", "neutral", "p_home", "made_at", "home_sets", "away_sets", "hit", "gid"]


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
            r = next((g for g in got if p["gid"] and g.get("gid") == p["gid"]), got[0])
            got.remove(r)
            p["gid"] = r.get("gid") or p["gid"]
            hs, as_ = int(r["home_sets"]), int(r["away_sets"])
            if r["home"] != p["home"]:
                hs, as_ = as_, hs
            p.update(home_sets=hs, away_sets=as_, hit=(hs > as_) == (p["p_home"] >= 0.5))


def make_picks(day, games, m, stamp, now_epoch=None):
    out = []
    for g in games:
        started = not g["pre"] or (now_epoch and g["epoch"] and g["epoch"] <= now_epoch)
        if not started:
            out.append(dict(date=day.isoformat(), gid=g.get("gid", ""), time=g["time"], away=g["away"], home=g["home"],
                            neutral=g["neutral"], p_home=m.predict(g["home"], g["away"], g["neutral"]),
                            made_at=stamp, home_sets=None, away_sets=None, hit=None,
                            level=min(m.rating(g["home"]), m.rating(g["away"]))))
    return sorted(out, key=lambda g: -g["level"])       # best matchups first, so people start swiping


def picks_caption(day, games):
    """Opens with the best close match, or the best match of the day if nothing is close."""
    close = [g for g in games if 0.45 <= g["p_home"] <= 0.55]
    fair = [g for g in games if 0.1 <= g["p_home"] <= 0.9]
    g = (close or fair or games)[0]                     # games come in with the best matchup first
    home, away, p = sheet.full(g["home"]), sheet.full(g["away"]), g["p_home"]
    if close:
        hook = f"{away} {'vs' if g['neutral'] else 'at'} {home} is basically a coin flip. Who you got?"
    else:
        fav, dog = (home, away) if p >= 0.5 else (away, home)
        hook = f"I've got {fav} at {cards.pct(max(p, 1 - p))} to beat {dog}. Too high or too low?"
    n = len(games)
    return f"{hook}\n\n" + (f"Win chances for {'both' if n == 2 else f'all {n}'} matches on {cards.nice_date(day)}." if n > 1 else
                            f"The only match on {cards.nice_date(day)}.") + f"\n\n{CFG['hashtags']}"


def results_caption(day, games):
    """Opens with the biggest upset, or the record if every pick was right."""
    w, l = record(games)
    missed = [g for g in games if not g["hit"]]
    if missed:
        g = max(missed, key=lambda g: abs(g["p_home"] - 0.5))
        won_home = g["home_sets"] > g["away_sets"]
        win, lose = (g["home"], g["away"]) if won_home else (g["away"], g["home"])
        p = g["p_home"] if won_home else 1 - g["p_home"]
        hook = (f"I gave {sheet.full(win)} a {cards.pct(p)} chance against {sheet.full(lose)}. They won anyway." if p < 0.4
                else f"{sheet.full(win)} over {sheet.full(lose)} got me.")
    elif w > 1:
        hook = f"{w} for {w}. Don't get used to it."
    else:
        g = games[0]
        a, b = (g["home"], g["away"]) if g["home_sets"] > g["away_sets"] else (g["away"], g["home"])
        hook = f"One match, one right: {sheet.full(a)} over {sheet.full(b)}."
    ask = "How did you do?" if not missed else "Which result surprised you most?" if len(games) > 1 else "Did you see it coming?"
    return f"{hook}\n\n{w}-{l} on {cards.nice_date(day)}. {ask}\n\n{CFG['hashtags']}"


def picks_post(day, games, folder):
    cards.save(cards.pages(CFG, "", day, games), folder, "picks")
    (folder / "picks_caption.txt").write_text(picks_caption(day, games), encoding="utf-8")


def results_post(day, games, folder, rows=None):
    lead = {}
    for r in rows or read_csv(D / "leaders.csv"):
        lead.setdefault(r["gid"], {}).setdefault(r["stat"], []).append(r)
    games = [{**g, "leaders": lead.get(g["gid"], {}) if g["gid"] else {}} for g in games]
    cards.save(cards.pages(CFG, "Results from", day, games, result=True), folder, "results")
    (folder / "results_caption.txt").write_text(results_caption(day, games), encoding="utf-8")


def save_rankings(m):
    """data/rankings.csv: how good the bot thinks every team is right now."""
    listed = {r["team"] for r in read_csv(D / f"teams_{m.season}.csv")}      # official program list, if we have it
    teams = sorted((t for t in m.r if t in m.known and (not listed or t in listed)), key=lambda t: -m.r[t])
    write_csv(D / "rankings.csv", [dict(rank=i, team=cards.name(t), rating=round(m.r[t]), matches_this_season=m.played.get(t, 0))
                                   for i, t in enumerate(teams, 1)], ["rank", "team", "rating", "matches_this_season"])


def _plain(team):
    """A team name without the bits that change between sources."""
    t = re.sub(r"\bst\.?$|\bst\.?(?= \()", "state", team.lower())
    return [w for w in re.findall(r"[a-z&]+", t.replace("'", "")) if w not in ("univ", "university", "college", "col", "the", "of")]


def new_teams(picks, m):
    """Today's teams with no earlier match, so their rating is only the starting guess.
    maybe: rated teams that could be the same school under another name (same NCAA slug, or a similar name)."""
    slugs, out = logos.slugs(), []
    for p in picks:
        for t in (p["away"], p["home"]):
            if t in m.r:
                continue
            maybe = [x for x in m.r if slugs.get(t) and slugs.get(x) == slugs[t]]
            if not maybe:
                a = _plain(t)
                for x in m.r:
                    b = _plain(x)
                    if a and b and (set(a) <= set(b) or set(b) <= set(a)
                                    or difflib.SequenceMatcher(None, " ".join(a), " ".join(b)).ratio() >= 0.85):
                        maybe.append(x)
            out.append(dict(team=t, match=f"{p['away']} at {p['home']}", maybe=maybe))
    return out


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
                     lambda: players.update_rosters(upcoming, today),
                     lambda: logos.update(data.fetch_day(today)),
                     lambda: colors.update(results), teamstats.update,
                     lambda: players.update_set_scores(results, today)):
            try:
                step()
            except Exception as e:                      # picks still go out without player data
                print(f"player data problem, carrying on: {e!r}")
    counted = data.official(picks)                      # a locked pick stays in the file, but an exhibition is never counted
    y = [p for p in counted if p["date"] == yday.isoformat() and p["hit"] is not None]
    log = D / "last_run.json"
    last = json.loads(log.read_text()) if log.exists() else {}
    have = {x["gid"] for x in read_csv(D / "leaders.csv")}
    got = [yday.isoformat(), len(y), sum(p["gid"] in have for p in y)]
    if y and last.get("results") != got:            # made again if late scores or stats came in
        try:
            results_post(yday.isoformat(), y, ROOT / "posts" / yday.isoformat())
            print(f"results for {yday}: {record(y)}")
        except Exception as e:                          # never let this stop today's picks
            print(f"results post problem, carrying on: {e!r}")
    shares, _ = players.shares()
    lineups = {}
    for r in read_csv(D / "boxes.csv"):
        lineups.setdefault(r["gid"], {}).setdefault(r["team"], set()).add(players.key(r["player"]))
    season = today.year + (today.month >= 11)
    known, out_notes = players.rosters(), []
    try:
        known, out_notes = players.out_for_season(season, known)
    except Exception as e:                              # a bad row never stops today's picks
        print(f"out for season problem, carrying on: {e!r}")
        out_notes = [f"data/out_for_season.csv could not be read: {e!r}"]
    for n in out_notes:
        print(f"out for season: {n}")
    m = model.build(results, today.isoformat(), shares, known, lineups, data.new_programs())
    m.start_season(season)
    save_rankings(m)
    folder = ROOT / "posts" / today.isoformat()
    if sheet.due(today, CFG) and not (folder / "rankings_caption.txt").exists():
        try:
            notes = sheet.make(today, m, results, folder, CFG["hashtags"])
            (folder / "rankings_notes.txt").write_text("\n".join(notes) or "Every record checked matched the NCAA.")
            print(f"spreadsheet post made, {len(notes)} record notes")
        except Exception as e:                          # never let this stop today's picks
            print(f"spreadsheet post problem, carrying on: {e!r}")
    if potw.due(today):                                 # made again on a second run if late stats came in
        try:
            print(f"player of the week: {len(potw.candidates(today, m, results, folder))} candidates")
        except Exception as e:
            print(f"player of the week problem, carrying on: {e!r}")
    if watch.due(today, CFG):                           # made again on a second run if late stats came in
        try:
            ahead = [g for d in watch.weekend(today) for g in data.games_on(d)]
            got_players = watch.make(today, ahead, m, results, folder, CFG["hashtags"])
            print(f"players to watch: {', '.join(p['player'] for p in got_players) or 'not enough regulars with a match'}")
        except Exception as e:
            print(f"players to watch problem, carrying on: {e!r}")
    exhibition_notes = []
    if any(p["date"] == today.isoformat() for p in picks):
        print("today's picks are already locked")
    else:
        every = data.all_games_on(today)
        exhibition_notes = data.exhibition_notes(today, every)
        for n in exhibition_notes:
            print(f"exhibitions: {n}")
        new = make_picks(today, data.official(every), m, now.isoformat(timespec="minutes"), now.timestamp())
        if new:
            picks_post(today.isoformat(), new, ROOT / "posts" / today.isoformat())
            picks += new
        print(f"{len(new)} picks for {today}")
    save_picks(picks)
    try:
        unseen = new_teams([p for p in picks if p["date"] == today.isoformat()], m)
    except Exception as e:                              # only a note for the morning message
        print(f"new team check problem, carrying on: {e!r}")
        unseen = None
    log.write_text(json.dumps(dict(
        ran_at=now.isoformat(timespec="minutes"), date=today.isoformat(), results=got,
        picks_today=sum(p["date"] == today.isoformat() for p in picks), new_teams=unseen, out_for_season=out_notes,
        exhibition_notes=exhibition_notes,
        yesterday_without_result=[f"{p['away']} at {p['home']}" for p in counted
                                  if p["date"] == yday.isoformat() and p["hit"] is None]), indent=1))


def preview(day):
    """Real matches and stats from a past day, picked using only what was known before it."""
    if day.startswith("potw "):
        return potw_preview(date.fromisoformat(day[5:]))
    d = date.fromisoformat(day)
    shares, _ = players.shares()
    m = model.build(data.all_results(), day, {k: v for k, v in shares.items() if k[0] < d.year},
                    {k: set(v) for k, v in shares.items() if k[0] == d.year}, programs=data.new_programs())
    m.start_season(d.year)
    games = [g for g in data.games_on(d) if g["final"] and 3 in (g["home_sets"], g["away_sets"])]
    picks = make_picks(d, [{**g, "pre": True} for g in games], m, "preview")
    rows = []
    for g in games:
        try:
            rows += [dict(gid=g["gid"], **x) for x in players.leaders(players._box(g["gid"]))]
        except RuntimeError as e:
            print(f"no box score for {g['away']} at {g['home']}: {e}")
    folder = ROOT / "preview"
    picks_post(day, picks, folder)
    grade(picks, games)
    results_post(day, picks, folder, rows)
    print(f"preview of {day}: {len(picks)} matches, {record(picks)}, leaders for {len({r['gid'] for r in rows})}")


def potw_preview(d):
    """Player of the week for a past Monday, from box scores loaded again."""
    res, rows = data.all_results(), []
    for r in res:
        if (d - timedelta(days=7)).isoformat() <= r["date"] < d.isoformat() and r.get("gid"):
            try:
                rows += players.player_rows(players._raw(r["gid"]), r["date"], r["gid"])
            except RuntimeError:
                pass
    write_csv(ROOT / "data" / "potw_preview.csv", rows, players.PLAYER_COLS)
    m = model.build(res, d.isoformat())
    for q in potw.candidates(d, m, res, ROOT / "preview", rows):
        print(q)


def potw_final(day, names):
    """run.py potw 2027-01-11 "Winner" "Second" "Third". Needs no internet. Add /Team if two players share a name."""
    d, res = date.fromisoformat(day), data.all_results()
    for q in potw.final(d, model.build(res, day), res, ROOT / "posts" / day, CFG["hashtags"], names):
        print(q["player"], q["team"])


def watch_final(day, names):
    """run.py watch 2027-01-21 "Name" "Name/Team" "Name=your reason". Needs no internet."""
    for p in watch.final(ROOT / "posts" / day, CFG["hashtags"], names):
        print(p["player"], "|", p["why"], "|", p["flag"])


def sheet_preview(day):
    """The spreadsheet post for a past day, compared with four weeks before. Saved in the preview folder."""
    d, res = date.fromisoformat(day), data.all_results()
    sh, _ = players.shares()

    def upto(x):
        m = model.build(res, x.isoformat(), {k: v for k, v in sh.items() if k[0] < d.year},
                        {k: set(v) for k, v in sh.items() if k[0] == d.year})
        m.start_season(d.year)
        return m
    old = upto(d - timedelta(days=28))
    before = sorted((t for t in old.r if t in old.known), key=lambda t: -old.r[t])
    keep = sheet.HISTORY.read_bytes() if sheet.HISTORY.exists() else None
    print(sheet.make(d, upto(d), res, ROOT / "preview", CFG["hashtags"], {t: i for i, t in enumerate(before, 1)}))
    sheet.HISTORY.write_bytes(keep) if keep else sheet.HISTORY.unlink()


def check():
    today = data.now_et().date()
    start = max(today, date(today.year + (today.month >= 6), 1, 6))
    counts = {}
    for i in range(7):
        d = start + timedelta(days=i)
        counts[d] = len(data.games_on(d))
        print(f"{d:%a %b} {d.day}: {counts[d]} matches")
    (D / "upcoming.json").write_text(json.dumps({d.isoformat(): n for d, n in counts.items()}, indent=1))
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
    elif cmd == "sheet":
        sheet_preview(sys.argv[2])
    elif cmd == "potw":
        potw_final(sys.argv[2], sys.argv[3:])
    elif cmd == "watch":
        watch_final(sys.argv[2], sys.argv[3:])
    elif cmd == "preview":
        preview(sys.argv[2])
    elif cmd in ("make", "check"):
        {"make": make, "check": check}[cmd]()
    else:
        sys.exit(__doc__)
