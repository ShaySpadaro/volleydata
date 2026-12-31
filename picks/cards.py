"""Draws the 1080x1350 Instagram slides: a few matches each, logos beside the names."""
import math
from datetime import date
from PIL import Image, ImageDraw, ImageFont
from . import colors, logos
from .data import ROOT

W, H, M = 1080, 1350, 84
PER_SLIDE, MAX_SLIDES = 3, 20                       # Instagram allows 20 slides in a post
BG, INK, MUTE, LINE = "#0A0F0D", "#FFFFFF", "#9CA8A2", "#22312A"
SOFT, FAINT = "#C5CEC9", "#74817A"                 # stat names, stat labels
TOP, BOTTOM, LOGO = 222, 1246, 112
NCAA = 42                                          # height of the NCAA Volleyball logo in the footer
NAMES = {"CUI": "Concordia Irvine", "FDU": "Fairleigh Dickinson", "UMES": "Md. Eastern Shore",
         "Southern California": "USC"}


def name(t):
    return NAMES.get(t, t)


def font(size, w="Bold"):
    return ImageFont.truetype(str(ROOT / "fonts" / f"BarlowCondensed-{w}.ttf"), int(size))


def fit(d, text, size, width, w="Bold"):
    while size > 24 and d.textlength(text, font=font(size, w)) > width:
        size -= 2
    return font(size, w)


def nice_date(day):
    d = date.fromisoformat(day)
    return f"{d:%A}, {d:%B} {d.day}"


def pct(p):
    return f"{round(p * 100)}%"


def _logo(im, team, known, x, cy, box):
    """Logo centered in a square, or a plain badge with initials if there is none."""
    p = logos.path(team, known, dark=True)
    if p:
        g = Image.open(p).convert("RGBA")
        k = min(box / g.width, box / g.height)
        g = g.resize((max(1, round(g.width * k)), max(1, round(g.height * k))), Image.LANCZOS)
        im.paste(g, (round(x + (box - g.width) / 2), round(cy - g.height / 2)), g)
        return
    s = 4
    b = Image.new("L", (box * s, box * s), 0)
    ImageDraw.Draw(b).ellipse((6 * s, 6 * s, (box - 6) * s, (box - 6) * s), fill=255)
    im.paste(Image.new("RGB", (box, box), LINE), (round(x), round(cy - box / 2)), b.resize((box, box), Image.LANCZOS))
    words = [w for w in name(team).split("(")[0].split() if w[0].isalpha()] or [team]
    text = "".join(w[0] for w in words[:2]).upper() if len(words) > 1 else words[0][:2].upper()
    ImageDraw.Draw(im).text((x + box / 2, cy), text, font=font(box * .42), fill=MUTE, anchor="mm")


def _name(d, team, x, cy, room, anchor, color, weight):
    """Team name on one line, or two if it is long."""
    text = name(team)
    words = text.split()
    f = fit(d, text, 58, room, weight)
    if f.size >= 42 or len(words) < 2:
        d.text((x, cy), text, font=f, fill=color, anchor=anchor + "m")
        return
    cut = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
    lines = [" ".join(words[:cut]), " ".join(words[cut:])]
    f = font(min(fit(d, t, 50, room, weight).size for t in lines), weight)
    for i, t in enumerate(lines):
        d.text((x, cy + (-25 if i == 0 else 25)), t, font=f, fill=color, anchor=anchor + "m")


def _bar(im, p_away, left, right, y, h):
    """One long pill, filled from each side by that team's win chance."""
    s, w = 4, W - 2 * M
    split = min(w - h * .5, max(h * .5, w * p_away))     # keep a visible sliver for a 1% team
    bar = Image.new("RGB", (w * s, h * s), right)
    b = ImageDraw.Draw(bar)
    b.rectangle((0, 0, split * s, h * s), fill=left)
    b.rectangle((split * s - 3 * s, 0, split * s + 3 * s, h * s), fill=BG)
    mask = Image.new("L", bar.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * s - 1, h * s - 1), radius=h * s // 2, fill=255)
    im.paste(bar.resize((w, h), Image.LANCZOS), (M, round(y)), mask.resize((w, h), Image.LANCZOS))
    ring = Image.new("L", bar.size, 0)                  # thin edge, so black and navy bars still show
    ImageDraw.Draw(ring).rounded_rectangle((0, 0, w * s - 1, h * s - 1), radius=h * s // 2, outline=130, width=3 * s)
    im.paste(Image.new("RGB", (w, h), INK), (M, round(y)), ring.resize((w, h), Image.LANCZOS))
    d = ImageDraw.Draw(im)
    cy = y + h / 2
    on = lambda c: "#FFFFFF" if colors.light(c) < .36 else BG
    for p, side, own, other in ((p_away, "l", left, right), (1 - p_away, "r", right, left)):
        t = pct(p)
        width = split if side == "l" else w - split
        size = 54
        while size > 40 and d.textlength(t, font=font(size, "ExtraBold")) + (56 if size == 54 else 30) > width:
            size -= 2
        f = font(size, "ExtraBold")
        if d.textlength(t, font=f) + 30 <= width:
            pad = 28 if size == 54 else 18
            d.text((M + pad if side == "l" else W - M - pad, cy), t, font=f, fill=on(own), anchor=side + "m")
        else:                                           # too thin for the number: put it just past the split
            d.text((M + split + (20 if side == "l" else -20), cy), t, font=font(54, "ExtraBold"),
                   fill=on(other), anchor=side + "m")


LABELS = (("kills", "Kills"), ("assists", "Assists"), ("digs", "Digs"), ("blocks", "Blocks"), ("aces", "Aces"))


def _leaders(d, g, y):
    """A quiet line under the bar: who led the match in each stat."""
    col = (W - 2 * M) / 5
    for i, (key, label) in enumerate(LABELS):
        rows = g["leaders"].get(key) or []
        cx = M + col * (i + .5)
        value = str(rows[0]["value"]) if rows else "0"
        names = [r["player"].split(" ", 1)[-1] for r in rows if r["player"].strip()]
        d.text((cx, y), label, font=font(26, "Medium"), fill=FAINT, anchor="mm")
        if len(names) > 2:
            lines = [f"{len(names)} tied at {value}"]
        else:                                               # a two-way tie gets both names, one above the other
            lines = [f"{n} {value}" for n in names] or [value]
        for k, text in enumerate(lines):
            d.text((cx, y + 33 + 31 * k), text, font=fit(d, text, 31, col - 14, "SemiBold"), fill=SOFT, anchor="mm")


def _match(im, d, g, known, palette, y, h, result):
    """Away team on the left, home team on the right, one bar between them."""
    home_fav = g["p_home"] >= 0.5
    where = "neutral site" if g["neutral"] else f"at {name(g['home'])}"
    if not result:
        d.text((W / 2, y + 40), f"{g['time'] or 'Time TBA'}, {where}", font=font(36, "Medium"), fill=MUTE, anchor="mm")
    cy, size = (y + 82, 108) if result else (y + 134, LOGO)
    room = W / 2 - M - size - 24 - (84 if result else 14)
    for team, sets, fav, left in ((g["away"], g.get("away_sets"), not home_fav, True),
                                  (g["home"], g.get("home_sets"), home_fav, False)):
        strong = sets == 3 if result else fav
        color, weight = (INK, "Bold") if strong else (MUTE, "SemiBold")
        _logo(im, team, known, M if left else W - M - size, cy, size)
        _name(d, team, M + size + 24 if left else W - M - size - 24, cy, room, "l" if left else "r", color, weight)
        if result:
            d.text((W / 2 + (-40 if left else 40), cy), str(sets), font=font(88, "ExtraBold"), fill=color, anchor="mm")
    if result:
        d.text((W / 2, cy), "-", font=font(60, "Medium"), fill=MUTE, anchor="mm")
    a, b = colors.pair(g["away"], g["home"], palette, known)
    _bar(im, 1 - g["p_home"], a, b, y + (152 if result else 218), 68 if result else 80)
    if result:
        if any(g.get("leaders", {}).values()):
            _leaders(d, g, y + 250)
        else:
            d.text((W / 2, y + 278), "Stat leaders not available", font=font(28, "Medium"), fill=FAINT, anchor="mm")


def footer(im, handle="@volleydata", y=1276, size=36, high=NCAA):
    """The bottom line of every slide: the handle on the left, the NCAA Volleyball logo on the right."""
    ImageDraw.Draw(im).text((M, y), handle, font=font(size, "SemiBold"), fill=MUTE, anchor="lm")
    g = Image.open(ROOT / "brand" / "ncaa_volleyball_on_dark.png").convert("RGBA")
    g = g.resize((round(g.width * high / g.height), high), Image.LANCZOS)
    im.paste(g, (W - M - g.width, round(y - high / 2)), g)


def pages(cfg, title, day, games, result=False):
    known, palette = logos.slugs(), colors.table()
    per = PER_SLIDE
    if len(games) > per * MAX_SLIDES:
        print(f"{len(games)} matches today, only the top {per * MAX_SLIDES} fit in one post")
        games = games[:per * MAX_SLIDES]
    n = math.ceil(len(games) / per)
    out = []
    for i in range(n):
        im = Image.open(ROOT / "brand" / "background.png").convert("RGB")
        d = ImageDraw.Draw(im)
        mark = Image.open(ROOT / "brand" / "volleydata_post.png").convert("RGBA")
        mark = mark.resize((600, round(mark.height * 600 / mark.width)), Image.LANCZOS)
        im.paste(mark, ((W - 600) // 2, round(112 - mark.height / 2)), mark)
        d.text((W / 2, 184), f"{title} {nice_date(day)}".strip(), font=font(44, "SemiBold"), fill=INK, anchor="mm")
        h = (BOTTOM - TOP) / 3
        chunk = games[i * per:(i + 1) * per]
        for j in range(len(chunk) + 1):
            if j < 3 or len(chunk) == 3:
                d.line((M, TOP + j * h, W - M, TOP + j * h), fill=LINE, width=3)
        for j, g in enumerate(chunk):
            _match(im, d, g, known, palette, TOP + j * h, h, result)
        footer(im, cfg["handle"])
        out.append(im)
    return out


def save(images, folder, prefix):
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob(f"{prefix}_*.jpg"):
        old.unlink()
    paths = []
    for i, im in enumerate(images):
        p = folder / f"{prefix}_{i + 1:02d}.jpg"
        im.save(p, quality=94, subsampling=0)
        paths.append(p)
    return paths
