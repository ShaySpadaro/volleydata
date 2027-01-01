# VolleyData

Daily win percentages for every NCAA D1 and D2 men's volleyball match, plus the results the next day.

## What it does each morning (about 10:30 am in Slovenia, 4:30 am Eastern, January to May)
The DataVolley project's morning task starts it. To start it by hand: Actions tab > Daily picks > Run workflow.

1. Pulls yesterday's scores and box scores, and grades yesterday's picks.
2. Rechecks team roster pages (each one weekly), then updates every team's rating.
3. Makes a win % for each of today's matches and locks it in `data/picks.csv`.
4. Draws the slides and writes the captions in `posts/<date>/`.
5. Stops there. Posts are checked and put on Instagram by hand.

## The model
An Elo rating for each team. A 3-0 win moves it more than a 3-2 win, home teams get a boost, and ratings
shrink toward average between seasons. Then rosters adjust it: how much of last year's production came back,
and what transfers did at their old school. 

**Test:** trained on 2022-2025 only, it got 802 of 1,002 right (80.0%) on 2026, a season it had not seen. The version
running now is trained on 2022-2026. On 2025, picking the better record got 71.6% and always picking the home team
got 59%. `run.py backtest` on a past year will look a bit better than real life, because those years are now training data.
Starting each season with no history was tested too, and got 75.1% on 2026.

Last season is only the starting point. Every result changes both teams' ratings the next morning.
`data/rankings.csv` shows the current order.

It does not know about freshmen, or about injuries unless a player is out for the whole season (see below). Adjusting for regulars who missed the last match was tested and made
picks worse, so it is left out.

### Rosters
`data/roster_pages.csv` lists each team's roster page. The run log says which ones could not be read. Fix the link,
or leave it: for those teams the bot learns the roster from their first two box scores.

Nicknames (Nate for Nathan) and joined names (Salva-Torres, O'Brien) are matched too. For a transfer, a nickname only counts
when exactly one player from last season fits and his old team does not still list him. The log shows those as "listed as".
A short or long form it doesn't know can be added to `NICKNAMES` in `picks/players.py`.

`data/full_rosters.csv` has everyone on those pages, freshmen included, with number, position, class and height. It is only
for showing rosters and never changes a rating.

### Match stats
`data/player_box.csv` has every player's line and `data/team_box.csv` the team totals for each match, from the NCAA's box scores.
`data/set_scores.csv` has the points in each set, home team first. All three fill in by themselves the morning after a match.
They are only for showing matches; a match typed in by hand has none.

### Out for the season
Add a row to `data/out_for_season.csv` for a player who will miss the whole season, with the NCAA's short team name:

    2027,Ball St.,First Last

He then counts as not returning, the same way the model was trained. It stays that way when the roster page is checked
again, and locked picks never change. To undo it, delete the row. Each row gets a note in the run log and `last_run.json`.

It is ignored for anyone who has already played this season. Taking points off for a regular lost midway was tested on
14 players in 2026: 163 of 194 picks right instead of 165, with slightly better percentages. Too little to go on.
The preseason version is thin too: 13 players who missed 2022 to 2025 and came back. Counting them out got 267 of 325,
counting them as healthy 266, with slightly better percentages.

## Setup
1. Put these files in a GitHub repo.
2. Edit `config.json` with your page name and handle.
3. Actions tab > Daily picks > Run workflow. The first run also loads the whole 2026 season, with box scores, so give it 15 to 30 minutes.

## When the NCAA feed is missing a match
Add a row to `data/manual_games.csv` using the NCAA's short team names (see `data/history.csv`). Example:

    2027-01-08,6:00 PM ET,Ball St.,Penn St.,0,,

Put 1 under `neutral` for a neutral site. The feed does not mark neutral sites, so the listed home team gets the
home boost unless you add a row. Fill in the two set scores later only if the feed never gets the result.

## Exhibitions
The feed does not say which matches are exhibitions, so they are listed by hand in `data/exhibitions.csv`, with the NCAA's
short team names and the date the feed uses:

    2027-01-05,Lewis,St. Xavier,where you saw it

To find them, look for "Exhibition" or "(Exh.)" on a school's schedule page. The order of the two teams does not matter.
From the next run on, that match gets no pick and doesn't count in the record, the ratings or the player stats. That also works
for a match already played. Only that exact date is skipped, so the same two teams can play for real the day after.

If it is listed too late and the pick is already posted, the pick stays in `data/picks.csv` but is never counted.
To undo it, delete the row. `exhibition_notes` in `last_run.json` warns about a row that looks like a misspelled name.

## Every four weeks, on a Monday: the spreadsheet post
Starting on `sheet_first` in `config.json` and every 28 days after, the bot also saves `rankings_*.jpg` in that day's
posts folder: every rated team with points, spots moved since the last one, record and season stats. Records use the
NCAA's own numbers where it publishes them. `rankings_notes.txt` lists teams where the NCAA and the match feed disagree.
Try a past date with `python run.py sheet 2026-02-02`.

## Logos
Pulled from the NCAA site into `data/logos` the first time a team shows up. Schools without one there get their
initials. To add one by hand, save a PNG as `data/logos/<slug>.png` using the slug in `data/logo_names.csv`.
Logos belong to the schools. They are only used here to show who is playing.

## Colors
`data/team_colors.csv` holds each school's color from the NCAA. Edit a row to change one. When two teams look alike,
one of them switches to the next color in its logo.

## Data
2021-2025 results: ncaavolleyballr by Jeffrey R. Stevens (MIT). 2026 on: NCAA scoreboard feed.
Font: Barlow Condensed (OFL).

## Player of the week headshots

Each Monday the bot saves headshots for the ten candidates and the week's top 50 players in `data/headshots`, from this season's roster on each school's site. The slide centers the winner's photo with the team logo tilted over its corner. If a school has no photo up, the slide uses the big logo instead. Roster addresses are in `data/roster_pages.csv`. To use your own photo, save it as `data/headshots/2027/team_player.jpg`, for example `mountolive_korygrant.jpg`.

## Players to watch

Every Thursday from `watch_first` in `config.json` until early May, the bot saves `watch_01.jpg` in that day's posts folder:
five hitters for Friday to Sunday, never two from the same match. They are ranked by kills a match, adjusted for how
close the match should be and how well the other team blocks. Each has his roster headshot in a circle, or his team logo if
the school has no photo or its site turns the bot away. The bot saves headshots for about 25 players, so names can be
swapped later. The reason under each name is always about the player himself, and no two on a slide are the same kind. Any national rank in it is read from the NCAA's own stat list that morning; if the list can't be read or he isn't on it, he gets a reason without a rank. `watch_candidates.csv` has those five and five more, and
its `flag` column marks anyone who missed or sat out part of the last match. In 2026 those players missed the
next weekend 14% to 18% of the time, against 5% for the others. Setters and liberos are not ranked.

To change the names, their order or a reason (no internet needed):

    python run.py watch 2027-01-21 "First Player" "Second Player/Team" "Third Player=Your own reason."

Week 1 is the Monday to Sunday of the season's first match.

## Positions

The NCAA's box scores get some positions wrong, so player of the week and players to watch use each school's roster page.
They are saved in `data/positions.csv`, where a row can be fixed by hand. Write `fixed` in its `checked` column to keep it, or it is looked up again after four weeks.
If a page can't be read, the NCAA's position is used and the run log says so.

## Schools in their first season

A team with no earlier match starts at 1000. A D1 or D2 school playing its first ever season starts at 1100 instead,
once it has a row in `data/new_programs.csv`. In the first five matches of the 15 schools that started from 2023 to 2026,
1100 got 57 of 75 right and 1000 got 54. It is still a guess, so the new team note in `last_run.json` still lists them.
