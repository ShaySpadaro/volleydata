"""Roster headshots for player of the week and players to watch, from each school's own site.

The bot's run saves them in data/headshots, next to the week's candidates."""
import html, io, re, time, unicodedata, urllib.error, urllib.parse, urllib.request
from PIL import Image, ImageDraw, ImageFilter, ImageOps
from . import logos, players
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
    pages = {r["team"]: r["url"] for r in read_csv(D / "roster_pages.csv")}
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


def _good(f):
    if not f.exists():
        return False
    with Image.open(f) as im:
        return im.width >= 300


def save_all(season, people):
    """Headshots for these (team, player) pairs. One that fails is skipped, and the slide does without.

    A small one we already have is kept unless the school's site gives a bigger one."""
    got = 0
    for team, player in people:
        f = path(season, team, player)
        try:
            got += bool(_good(f) or fetch(season, team, player))
        except Exception as e:
            got += f.exists()
            print(f"  no {'bigger ' if f.exists() else ''}headshot for {player}, {team}: {e}")
    print(f"headshots: {got} of {len(people)}")


def _face(im):
    """(center x, center y, width) of the square around his head, in pixels."""
    w, h = im.size
    try:
        import cv2
        import numpy as np
        look = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        found = look.detectMultiScale(cv2.cvtColor(np.array(im), cv2.COLOR_RGB2GRAY), 1.05, 6, minSize=(w // 6, w // 6))
        big = [f for f in found if f[2] >= .6 * max(g[2] for g in found)]
        if big:                                         # logos on the shirt can look like faces, his own is the highest up
            x, y, a, _ = (int(v) for v in min(big, key=lambda f: f[1] + f[3] / 2))
            return x + a / 2, y + a * .46, a * 1.55
    except Exception as e:
        print(f"  could not look for the face, using the top middle of the photo: {e!r}")
    side = min(w, h * .6)
    return w / 2, h * .33, side * .8


def circle(photo, size, edge="#FFFFFF", back="#16211C"):
    """The headshot as a round picture with a thin edge, zoomed in on the face."""
    k = 4
    im = Image.open(photo).convert("RGB")
    x, y, side = _face(im)
    side = min(side, im.width)                          # stay inside the photo on both sides
    x = min(max(x, side / 2), im.width - side / 2)
    box = tuple(round(v) for v in (x - side / 2, y - side / 2, x + side / 2, y + side / 2))
    big = Image.new("RGB", (box[2] - box[0], box[3] - box[1]), back)
    big.paste(im, (-box[0], -box[1]))
    if box[1] < 0:                                      # little room over his head: carry on the background
        big.paste(im.crop((0, 0, im.width, 1)).resize((im.width, -box[1])), (-box[0], 0))
    return _ring(big.resize((size * k, size * k), Image.LANCZOS), size, edge, k)


def _ring(big, size, edge, k):
    ImageDraw.Draw(big).ellipse((0, 0, size * k - 1, size * k - 1), outline=edge, width=4 * k)
    mask = Image.new("L", big.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * k - 1, size * k - 1), fill=255)
    big.putalpha(mask)
    return big.resize((size, size), Image.LANCZOS)


def logo_circle(team, known, size, edge="#FFFFFF", back="#16211C"):
    """The team logo in the same round frame, for a player with no headshot."""
    from . import cards
    k = 4
    big = Image.new("RGB", (size * k, size * k), back)
    cards._logo(big, team, known, size * k * .19, size * k / 2, round(size * k * .62))
    return _ring(big, size, edge, k)


def sticker(team, known, size):
    """The team logo cut out with a thin white edge, or None if there is no logo."""
    f = logos.path(team, known)
    if not f:
        return None
    k, edge = 6, 2
    hard = lambda a, low=40: a.point(lambda v: 255 if v > low else 0)
    g = Image.open(f).convert("RGBA")
    g = g.crop(hard(g.getchannel("A")).getbbox())
    z = min(size * k / g.width, .82 * size * k / g.height)
    g = g.resize((round(g.width * z), round(g.height * z)), Image.LANCZOS)
    p = (edge + 1) * k
    full = Image.new("RGBA", (g.width + 2 * p, g.height + 2 * p))
    full.paste(g, (p, p))
    outside = hard(full.getchannel("A"), 90)
    ImageDraw.floodfill(outside, (0, 0), 128)           # what the flood can't reach is inside the logo, and gets filled white
    solid = outside.point(lambda v: 0 if v == 128 else 255)
    for i in range(edge * k // 2):                      # grow a little at a time, so corners stay round
        solid = solid.filter(ImageFilter.MaxFilter(3)) if i % 2 else hard(solid.filter(ImageFilter.GaussianBlur(2)))
    out = Image.new("RGBA", full.size, "#FFFFFF")
    out.putalpha(solid.filter(ImageFilter.GaussianBlur(2)))
    out.alpha_composite(full)
    return out.resize((round(out.width / k), round(out.height / k)), Image.LANCZOS)
