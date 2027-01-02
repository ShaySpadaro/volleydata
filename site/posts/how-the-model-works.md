title: How the algorithm picks a match
date: 2027-01-01
time: 4:40 PM ET
summary: One number per team, updated every morning. Here is what moves it, and what it can't see.

Every D1 and D2 men's team has one number: its rating, shown as PTS on the rankings. Hawaii starts 2027 on top at 1,868. The gap between two teams' ratings is all it takes to get a win chance.

Take Hawaii and UCLA, 45 points apart. On a neutral court that makes Hawaii a 59% pick. Put the match in Hawaii and it's 70%, because home teams get about 56 points. Move it to UCLA and it's close to a coin flip, 52% UCLA.

## What moves a rating

- **Winning.** Beat someone you were supposed to beat and you gain a little. Beat someone well above you and you gain a lot. The loser drops.
- **Sets.** A 3-0 win moves the ratings more than a 3-2 win.
- **The offseason.** Every rating gets pulled back toward average, because teams change a lot between years.
- **Who came back.** Before the season, each roster is compared with last year's stats. Purdue Fort Wayne finished 2026 ranked 21st here. With 98% of its production back and a setter transferring in, it starts 2027 ranked 11th.

## It starts as Elo

What you see now is an Elo model, the same idea chess uses to rate players. It learns from who won, how many sets it took, where the match was played and who is on the roster. It works from day one, which matters in January when nobody has any stats yet.

The catch is that Elo only knows that a team won, not how.

## Where it goes next

Later this season, the plan is to move to a logistic regression model. That is the version of linear regression made for yes or no questions, like who wins a match. It keeps the Elo rating and adds how teams actually play: hitting percentage, blocks, aces, digs. Then it works out how much each one really matters for winning.

That needs a couple of months of 2027 matches first. The new model will run quietly next to the old one on the same matches, and it only takes over if it's clearly better.

## What it can't see

It doesn't know about injuries (But, the admin will try and keep it informed). It doesn't know how good a freshman is going to be (Yet). And when a team with no history shows up, its first rating is a guess until it has played.

## Does it work?

Trained only on 2022 to 2025, it was tested on 2026, a season it had never seen. It got 802 of 1,002 matches right, which is 80.0%. Picking the home team every time would have got 62.7%.

That was a test on a season that was already over. This year every pick is locked before the match starts, and [the record](#record) is there for anyone to check.
