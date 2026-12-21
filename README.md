# VolleyData

Daily win percentages for every NCAA D1 and D2 men's volleyball match, plus the results the next day.

## What it does each morning (about 8:17 am Eastern)
1. Pulls yesterday's scores and box scores, and grades yesterday's picks.
2. Rechecks team roster pages (each one weekly), then updates every team's rating.
3. Makes a win % for each of today's matches and locks it in `data/picks.csv`.
4. Draws the slides and writes the captions in `posts/<date>/`.
5. Posts both carousels to Instagram, if the two keys below are set. Without them, post by hand from the folder.

## The model
An Elo rating for each team. A 3-0 win moves it more than a 3-2 win, home teams get a boost, and ratings
shrink toward average between seasons. Then rosters adjust it: how much of last year's production came back,
and what transfers did at their old school. Settings were tuned on 2022-2024 and tested on 2025:

| Season (not used for tuning) | With rosters | Without rosters |
|---|---|---|
| 2026 | 79.5% (797 of 1,002) | 79.6% (798 of 1,002) |
| 2025 | 78.4% (721 of 920) | 77.7% (715 of 920) |
| 2024 (tuned on 2022-23 only) | 80.0% (672 of 840) | 78.2% (657 of 840) |

For 2025, picking the better record got 71.6% and always picking the home team got 59%.
The roster tests used everyone who played that season as the roster, so real use will be a little worse.
Run `python run.py backtest 2026` to repeat one.

It does not know about injuries or freshmen. Adjusting for regulars who missed the last match was tested and made
picks worse, so it is left out.

### Rosters
`data/roster_pages.csv` lists each team's roster page. The run log says which ones could not be read. Fix the link,
or leave it: for those teams the bot learns the roster from their first two box scores.

## Setup
1. Put these files in a **public** GitHub repo (Instagram has to be able to load the images).
2. Edit `config.json` with your page name and handle.
3. Actions tab > Daily picks > Run workflow. The first run also loads the whole 2026 season, with box scores, so give it 15 to 30 minutes.

### Automatic posting
1. Switch the Instagram account to a professional (Creator or Business) account.
2. At developers.facebook.com, create an app, add the Instagram product with Instagram login, connect your account,
   and generate a token with the `instagram_business_basic` and `instagram_business_content_publish` permissions.
3. In the repo: Settings > Secrets and variables > Actions. Add `IG_TOKEN` and `IG_USER_ID`. Never put them in a file.
4. Tokens last 60 days. Make a new one about every 7 weeks and replace `IG_TOKEN`.

## When the NCAA feed is missing a match
Add a row to `data/manual_games.csv` using the NCAA's short team names (see `data/history.csv`). Example:

    2027-01-08,6:00 PM ET,Ball St.,Penn St.,0,,

Put 1 under `neutral` for a neutral site. The feed does not mark neutral sites, so the listed home team gets the
home boost unless you add a row. Fill in the two set scores later only if the feed never gets the result.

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
