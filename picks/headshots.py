"""Roster headshots for the player of the week slide, from each school's own site.

The nightly run saves them in data/headshots, next to the week's candidates."""
import html, io, re, time, unicodedata, urllib.error, urllib.parse, urllib.request
from PIL import Image, ImageOps
from . import players
from .data import D, read_csv

FOLDER = D / "headshots"
AGENT = {"User-Agent": "Mozilla/5.0 (volleydata bot)"}
NOT_PHOTOS = re.compile(r"logo|\.svg|placeholder|no[-_]?photo|no[-_]?image|default|silhouette|sponsor|favicon", re.I)


def path(season, team, player):
    return FOLDER / str(season) / f"{players.key(team)}_{players.key(player)}.jpg"


def _get(url):
    for wait in (4, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=25) as f:
                return f.geturl(), f.read(15_000_000)
        except urllib.error.HTTPError as e:                 # some sites turn away quick repeat visits
            if not wait or e.code == 404:
                raise
            time.sleep(wait)


def _text(url):
    final, raw = _get(url)
    return final, raw.decode("utf-8", "ignore")


def roster_pages(url, season):
    """This season's roster, by its own address first: the plain one can show another year off season."""
    for u in (f"{url}/{season}", f"{url}/{season - 1}-{season % 100:02d}", url):
        for v in dict.fromkeys((u, u.replace("/mens-volleyball/", "/mvball/"))):
            try:
                final, raw = _text(v)
            except (OSError, ValueError):
                continue
            if players.right_season(raw, season):
                yield final, raw


def bio_link(raw, player):
    """The link to this player's own page, or None if it is missing or could be someone else."""
    want, hits = players.slug_parts(player), {}
    for m in re.finditer(r"[\"'\\]([^\"'\\\s<>]*/roster/(?:season/[\d-]+/)?(?:player/)?([a-z][a-z0-9.'%-]+)(?:/\d+)?/?)[\"'\\?]", raw, re.I):
        slug = unicodedata.normalize("NFKD", urllib.parse.unquote(m[2])).encode("ascii", "ignore").decode().lower()
        got = players.name_parts(re.findall("[a-z]+", slug.replace("'", "")))
        if players.same_person(want, got):
            hits.setdefault(got, m[1])
    if want in hits:
        return hits[want]
    return next(iter(hits.values())) if len(hits) == 1 else None


def _full_size(u):
    """School sites link small versions. Ask for a big one."""
    s = urllib.parse.urlsplit(u)
    q = urllib.parse.parse_qs(s.query)
    if s.netloc == "images.sidearmdev.com" and q.get("url"):
        return "https://images.sidearmdev.com/resize?" + urllib.parse.urlencode(dict(url=q["url"][0], height=1100, type="jpeg"))
    return u.split("?")[0] if re.search(r"\.(jpe?g|png|webp)$", s.path, re.I) else u


def photo_links(raw, base, player):
    """Photos on the player's page: the one labeled with just his name, the page's share image, then others that name him.

    Pictures labeled any other way are skipped, since they can be action shots or teammates."""
    want, exact, share, named = players.slug_parts(player), [], [], []
    for tag in re.findall(r"<img\b[^>]*>", raw, re.I):
        at = {k.lower(): html.unescape(a or b) for k, a, b in re.findall(r"([\w:-]+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", tag)}
        src = at.get("data-src") or at.get("data-original") or at.get("src") or ""
        label = players.words(at.get("alt", "").replace("-", " "))
        if not src or src.startswith("data:"):
            continue
        if players.same_person(want, players.name_parts([w for w in label if w not in ("headshot", "view", "profile")])) and len(label) < 6:
            exact.append(src)
        elif any(players.same_person(want, p) for p in zip(label, label[1:])):
            named.append(src)
    for tag in re.findall(r"<meta\b[^>]*>", raw, re.I):
        m = re.search(r"content\s*=\s*\"([^\"]+)", tag)
        if m and re.search(r"(og|twitter):image[\"']", tag):
            share.append(html.unescape(m[1]))
    out = [_full_size(urllib.parse.urljoin(base, u)) for u in exact + share + named]
    return [u for u in dict.fromkeys(out) if not NOT_PHOTOS.search(urllib.parse.unquote(u))]


def is_headshot(im):
    """Upright and big enough. Wide ones are action shots or share banners."""
    return im.width >= 160 and im.height >= 200 and .5 <= im.width / im.height <= 1.05


def fetch(season, team, player):
    """Saves one headshot and returns its path, or raises ValueError saying what was missing."""
    # the second file is only for photos: the ratings read the first one, so adding schools there would move predictions
    pages = {r["team"]: r["url"] for f in ("roster_pages.csv", "roster_pages_more.csv") for r in read_csv(D / f)}
    if team not in pages:
        raise ValueError("no roster page saved for this school")
    base, link = next(((u, x) for u, raw in roster_pages(pages[team], season) if (x := bio_link(raw, player))), (None, None))
    if not link:
        raise ValueError(f"not found on the {season} roster page")
    bio, raw = _text(urllib.parse.urljoin(base, link))
    for u in photo_links(raw, bio, player)[:6]:
        try:
            im = ImageOps.exif_transpose(Image.open(io.BytesIO(_get(urllib.parse.quote(u, safe=":/?&=%+,;@!$()*~'"))[1])))
        except (OSError, ValueError):
            continue
        if is_headshot(im):
            im = im.convert("RGBA")
            flat = Image.new("RGBA", im.size, "#22312A")       # some schools use cut-outs with no background
            flat.alpha_composite(im)
            flat.thumbnail((900, 1100), Image.LANCZOS)
            p = path(season, team, player)
            p.parent.mkdir(parents=True, exist_ok=True)
            flat.convert("RGB").save(p, quality=90)
            return p
    raise ValueError(f"no headshot on {bio}")


def save_all(season, people):
    """Headshots for these (team, player) pairs. One that fails is skipped, and the slide does without."""
    got = 0
    for team, player in people:
        try:
            got += bool(path(season, team, player).exists() or fetch(season, team, player))
        except Exception as e:
            print(f"  no headshot for {player}, {team}: {e}")
    print(f"headshots: {got} of {len(people)}")
