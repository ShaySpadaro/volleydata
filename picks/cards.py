"""Draws the 1080x1350 Instagram slides."""
import math
from datetime import date
from PIL import Image, ImageDraw, ImageFont
from .data import ROOT

W, H, M = 1080, 1350, 64
COURT, FREE, LINE = "#C8552B", "#12453F", "#FFFFFF"   # court floor, free zone, court lines
PAPER, INK, MUTE, RULE = "#F6F4EF", "#14211F", "#5E6B68", "#D5D3CB"
NAMES = {"CUI": "Concordia Irvine", "FDU": "Fairleigh Dickinson", "UMES": "Md. Eastern Shore",
         "Southern California": "USC", "American Int'l": "American Int'l"}


def name(t):
    return NAMES.get(t, t)


def font(size, w="Bold"):
    return ImageFont.truetype(str(ROOT / "fonts" / f"BarlowCondensed-{w}.ttf"), size)


def fit(d, text, size, width, w="Bold"):
    while size > 20 and d.textlength(text, font=font(size, w)) > width:
        size -= 2
    return font(size, w)


def nice_date(day):
    d = date.fromisoformat(day)
    return f"{d:%A}, {d:%B} {d.day}"


def pct(p):
    return f"{round(p * 100)}%"


def cover(cfg, day, kicker, big, sub, notes):
    """Top-down court: free zone around an orange floor, with real court lines."""
    im = Image.new("RGB", (W, H), FREE)
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = M, 150, W - M, H - 110
    d.rectangle((x0, y0, x1, y1), fill=COURT, outline=LINE, width=8)
    net = y0 + 640
    d.text((M, 58), cfg["page_name"], font=font(54, "ExtraBold"), fill=LINE)
    d.text((W - M, 66), nice_date(day), font=font(44, "SemiBold"), fill=LINE, anchor="ra")
    ix = x0 + 48
    d.text((ix, y0 + 44), kicker, font=font(64, "SemiBold"), fill=LINE)
    d.text((ix - 6, y0 + 330), big, font=fit(d, big, 400, x1 - ix - 48, "ExtraBold"), fill=LINE, anchor="lm")
    d.text((ix, y0 + 536), sub, font=fit(d, sub, 58, x1 - ix - 48, "SemiBold"), fill=LINE)
    d.rectangle((x0 - 30, net - 5, x1 + 30, net + 5), fill=LINE)
    y = net + 36
    for label, text in notes[:3]:
        d.text((ix, y), label, font=font(38, "Medium"), fill=LINE)
        d.text((ix, y + 40), text, font=fit(d, text, 58, x1 - ix - 48), fill=LINE)
        y += 122
    d.text((M, H - 82), cfg["handle"], font=font(42, "SemiBold"), fill=LINE)
    d.text((W - M, H - 82), "Swipe for every match", font=font(42, "SemiBold"), fill=LINE, anchor="ra")
    return im


def _frame(cfg, title, day, page, pages):
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 132), fill=FREE)
    d.text((M, 66), title, font=font(62, "ExtraBold"), fill=LINE, anchor="lm")
    d.text((W - M, 66), nice_date(day), font=font(44, "SemiBold"), fill=LINE, anchor="rm")
    d.text((M, H - 40), cfg["handle"], font=font(36, "SemiBold"), fill=MUTE, anchor="lm")
    d.text((W - M, H - 40), f"{page} of {pages}", font=font(36, "SemiBold"), fill=MUTE, anchor="rm")
    return im, d


def _row(d, g, y, h, result):
    """Away on the left, home on the right, and a bar split at the win chance."""
    ph, pa = g["p_home"], 1 - g["p_home"]
    pick_home = ph >= 0.5
    cx, half = W / 2, W / 2 - M - 14
    s = min(1, h / 158)
    mid = " at " if not g["neutral"] else " vs "
    top = y + 14 * s
    if result:
        hit = g["hit"]
        d.text((M, top), "Picked it" if hit else "Missed", font=font(int(32 * s)),
               fill=FREE if hit else COURT)
        d.text((W - M, top), "Final", font=font(int(32 * s), "Medium"), fill=MUTE, anchor="ra")
    else:
        d.text((M, top), g["time"] or "Time TBA", font=font(int(32 * s), "Medium"), fill=MUTE)
    d.text((cx, top), "neutral site" if g["neutral"] else "", font=font(int(32 * s), "Medium"), fill=MUTE, anchor="ma")
    ny = top + 66 * s
    for team, p, picked, left, sets in ((g["away"], pa, not pick_home, True, g.get("away_sets")),
                                        (g["home"], ph, pick_home, False, g.get("home_sets"))):
        label = name(team)
        strong = (sets == 3) if result else picked
        f = fit(d, label, int(54 * s), half - (56 if result else 0), "Bold" if strong else "Medium")
        x = M if left else W - M
        d.text((x, ny), label, font=f, fill=INK if strong else MUTE, anchor="lm" if left else "rm")
        if result:
            d.text((cx - 40 if left else cx + 40, ny), str(sets), font=font(int(60 * s), "ExtraBold"),
                   fill=INK if strong else MUTE, anchor="mm")
    d.text((cx, ny), "-" if result else mid.strip(), font=font(int(36 * s), "Medium"), fill=MUTE, anchor="mm")
    by, bh = ny + 38 * s, 36 * s
    split = M + (W - 2 * M) * pa
    pc = FREE if not result or g["hit"] else COURT
    d.rectangle((M, by, W - M, by + bh), fill=RULE)
    d.rectangle((split, by, W - M, by + bh) if pick_home else (M, by, split, by + bh), fill=pc)
    f = font(int(34 * s))
    for p, x, a, on in ((pa, M + 12, "lm", not pick_home), (ph, W - M - 12, "rm", pick_home)):
        if on or p >= 0.09:
            d.text((x, by + bh / 2), pct(p), font=f, fill=LINE if on else INK, anchor=a)


def pages(cfg, title, day, games, result=False):
    per = max(7, math.ceil(len(games) / 9))          # 10 slides at most, cover included
    n = math.ceil(len(games) / per)
    out = []
    for i in range(n):
        im, d = _frame(cfg, title, day, i + 1, n)
        chunk = games[i * per:(i + 1) * per]
        h = (H - 132 - 84 - 12) / per
        for j, g in enumerate(chunk):
            _row(d, g, 138 + j * h, h, result)
        out.append(im)
    return out


def save(images, folder, prefix):
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob(f"{prefix}_*.jpg"):
        old.unlink()
    paths = []
    for i, im in enumerate(images):
        p = folder / f"{prefix}_{i + 1:02d}.jpg"
        im.save(p, quality=93, subsampling=0)
        paths.append(p)
    return paths
