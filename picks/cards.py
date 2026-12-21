"""Draws the 1080x1350 Instagram slides: a few matches each, logos beside the names."""
import math
from datetime import date
from PIL import Image, ImageDraw, ImageFont
from . import logos
from .data import ROOT

W, H, M = 1080, 1350, 72
PER_SLIDE, MAX_SLIDES = 3, 20                       # Instagram allows 20 slides in a post
BG, INK, MUTE, LINE = "#FFFFFF", "#111827", "#6B7280", "#E5E7EB"
GOOD, BAD = "#0F766E", "#C2410C"
TOP, BOTTOM, LOGO = 196, 1236, 102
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
    p = logos.path(team, known)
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


def _arrow(d, x, y):
    d.line((x - 44, y, x, y), fill=INK, width=5)
    d.line((x - 18, y - 16, x, y, x - 18, y + 16), fill=INK, width=5, joint="curve")


def _match(im, d, g, known, y, h, result):
    home_fav = g["p_home"] >= 0.5
    mid = y + h / 2
    rows = ((g["away"], 1 - g["p_home"], not home_fav, g.get("away_sets")),
            (g["home"], g["p_home"], home_fav, g.get("home_sets")))
    ly = mid - 126                                  # small line above the two teams
    if result:
        d.text((M, ly), "Picked it" if g["hit"] else "Missed", font=font(36), fill=GOOD if g["hit"] else BAD, anchor="lm")
    else:
        d.text((M, ly), g["time"] or "Time TBA", font=font(36, "Medium"), fill=MUTE, anchor="lm")
    where = "Neutral site" if g["neutral"] else f"at {name(g['home'])}"
    d.text((W - M, ly), where, font=font(36, "Medium"), fill=MUTE, anchor="rm")
    for i, (team, p, fav, sets) in enumerate(rows):
        cy = mid - 32 + i * 126
        strong = sets == 3 if result else fav
        color, weight = (INK, "Bold") if strong else (MUTE, "Medium")
        _logo(im, team, known, M, cy, LOGO)
        nx = M + LOGO + 32
        if result:
            d.text((W - M, cy), str(sets), font=font(96, "ExtraBold"), fill=color, anchor="rm")
            d.text((W - M - 84, cy), pct(p), font=font(48, "Medium"), fill=MUTE, anchor="rm")
            room = W - M - 84 - 110 - nx
        else:
            d.text((W - M, cy), pct(p), font=font(104, "ExtraBold" if fav else "Medium"), fill=color, anchor="rm")
            room = W - M - 220 - nx
        d.text((nx, cy), name(team), font=fit(d, name(team), 72, room, weight), fill=color, anchor="lm")


def pages(cfg, title, day, games, result=False):
    known = logos.slugs()
    per = PER_SLIDE
    if len(games) > per * MAX_SLIDES:
        print(f"{len(games)} matches today, only the top {per * MAX_SLIDES} fit in one post")
        games = games[:per * MAX_SLIDES]
    n = math.ceil(len(games) / per)
    out = []
    for i in range(n):
        im = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(im)
        d.text((M, 104), title, font=font(84, "ExtraBold"), fill=INK, anchor="lm")
        d.text((W - M, 108), nice_date(day), font=font(44, "Medium"), fill=MUTE, anchor="rm")
        h = (BOTTOM - TOP) / 3
        chunk = games[i * per:(i + 1) * per]
        for j in range(len(chunk) + 1):
            if j < 3 or len(chunk) == 3:
                d.line((M, TOP + j * h, W - M, TOP + j * h), fill=LINE, width=3)
        for j, g in enumerate(chunk):
            _match(im, d, g, known, TOP + j * h, h, result)
        fy = (BOTTOM + H) / 2
        d.text((M, fy), cfg["handle"], font=font(40, "SemiBold"), fill=MUTE, anchor="lm")
        left = len(games) - (i + 1) * per
        if left > 0:
            d.text((W - M - 66, fy), f"Swipe for {left} more", font=font(44), fill=INK, anchor="rm")
            _arrow(d, W - M, fy)
        elif n > 1:
            d.text((W - M, fy), f"{i + 1} of {n}", font=font(40, "SemiBold"), fill=MUTE, anchor="rm")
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
