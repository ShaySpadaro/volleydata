"""Team logos from the NCAA site, in the versions made for dark backgrounds.

data/logos has the regular ones (used to find school colors), data/logos_dark the ones on the posts."""
import io, time, urllib.request
from datetime import date, timedelta
from PIL import Image, ImageChops, ImageStat
from . import data
from .data import D, read_csv, write_csv

NAMES, FOLDER, DARK = D / "logo_names.csv", D / "logos", D / "logos_dark"
SOURCES = ("https://www.ncaa.com/sites/default/files/images/logos/schools/bgl/{}.svg",
           "https://ncaa-api.henrygd.me/logo/{}.svg")
DARK_SOURCES = ("https://www.ncaa.com/sites/default/files/images/logos/schools/bgd/{}.svg",
                "https://ncaa-api.henrygd.me/logo/{}.svg?dark=true")


def slugs():
    return {r["team"]: r["slug"] for r in read_csv(NAMES)}


def path(team, known, dark=False):
    p = (DARK if dark else FOLDER) / f"{known.get(team, '')}.png"
    return p if known.get(team) and p.exists() else None


def _is_blank(im):
    """The NCAA serves a gray pennant when it has no logo for a school."""
    for ref in ("logo_blank.png", "logo_blank_dark.png"):
        blank = Image.open(D / ref).convert("RGBA")
        if im.size == blank.size and max(ImageStat.Stat(ImageChops.difference(im, blank)).mean) < 4:
            return True
    return False


def _download(slug, sources=SOURCES):
    import cairosvg
    for src in sources:
        try:
            req = urllib.request.Request(src.format(slug), headers={"User-Agent": "Mozilla/5.0 (volleydata bot)"})
            with urllib.request.urlopen(req, timeout=25) as r:
                svg = r.read()
            im = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg, output_width=700))).convert("RGBA")
            box = im.getchannel("A").getbbox()
            if box:
                im = im.crop(box)
                im.thumbnail((400, 400), Image.LANCZOS)
                return None if _is_blank(im) else im
        except Exception:
            continue
    return None


def update(games):
    """Save the logo of any team we do not have yet. Missing ones are drawn as initials."""
    known = slugs()
    if not known:                               # first time: learn the teams from last season's Fridays
        d = date(2026, 1, 9)
        while d < date(2026, 4, 20):
            games = games + data.fetch_day(d) + data.fetch_day(d + timedelta(days=1))
            d += timedelta(days=7)
            time.sleep(0.4)
    for g in games:
        for side in ("home", "away"):
            if g.get(side + "_slug"):
                known[g[side]] = g[side + "_slug"]
    FOLDER.mkdir(exist_ok=True)
    DARK.mkdir(exist_ok=True)
    missing = []
    for team, slug in sorted(known.items()):
        p = FOLDER / f"{slug}.png"
        if not p.exists():
            im = _download(slug)
            if im:
                im.save(p)
            else:
                missing.append(team)
            time.sleep(0.2)
        q = DARK / f"{slug}.png"
        if p.exists() and not q.exists():
            im = _download(slug, DARK_SOURCES)
            if im:
                im.save(q)
            time.sleep(0.2)
    write_csv(NAMES, [dict(team=t, slug=s) for t, s in sorted(known.items())], ["team", "slug"])
    print(f"logos: {len(known) - len(missing)} of {len(known)} teams" + (f", none for {', '.join(missing)}" if missing else ""))
