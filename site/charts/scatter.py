"""Draws the kills per set vs hitting percentage chart for a blog entry, in the site's own style: player photos, no NCAA logo.

    python site/charts/scatter.py site/charts/opposites-2026.csv PHOTOS      saves the .svg next to the .csv

PHOTOS is the folder with the photos. Columns: player, team, school (as shown), kills, hitting, label (right, left, up or down), photo,
face_x, face_y, face_w (where the face is, as a share of the photo). Put it in an entry with
![What the chart shows](opposites-2026.svg "Photo credit") on a line of its own."""
import base64, csv, html, io, sys
from pathlib import Path
from PIL import Image, ImageDraw

src = Path(sys.argv[1])
R = [dict(r, x=float(r["hitting"]), y=float(r["kills"])) for r in csv.DictReader(src.open(encoding="utf-8"))]
W, H, L, T, RR, B = 400, 452, 38, 30, 392, 404
X0, X1, Y0, Y1 = .235, .430, 1.75, 4.6
px = lambda v: round(L + (v - X0) / (X1 - X0) * (RR - L), 1)
py = lambda v: round(B - (v - Y0) / (Y1 - Y0) * (B - T), 1)
mx, my = (sum(r[k] for r in R) / len(R) for k in "xy")
pct = lambda v: f"{v:.3f}"[1:]
S = 15                                                       # radius of a photo


def face(r, n=132):
    """The face, cut to a circle."""
    g = Image.open(Path(sys.argv[2]) / r["photo"]).convert("RGB")
    w, cx, cy = g.width * float(r["face_w"]), g.width * float(r["face_x"]), g.height * float(r["face_y"])
    g = g.crop(tuple(round(v) for v in (cx - w / 2, cy - w / 2, cx + w / 2, cy + w / 2))).resize((n, n), Image.LANCZOS)
    m = Image.new("L", (n * 4, n * 4), 0)
    ImageDraw.Draw(m).ellipse((0, 0, n * 4 - 1, n * 4 - 1), fill=255)
    g.putalpha(m.resize((n, n), Image.LANCZOS))
    b = io.BytesIO()
    g.save(b, "WEBP", quality=82)
    return "data:image/webp;base64," + base64.b64encode(b.getvalue()).decode()


# photos that would cover each other are pushed just apart; the numbers in the tooltips are exact
P = [[px(r["x"]), py(r["y"])] for r in R]
for _ in range(200):
    for i in range(len(P)):
        for j in range(i):
            dx, dy = P[i][0] - P[j][0], P[i][1] - P[j][1]
            q = max(.1, (dx * dx + dy * dy) ** .5)
            if q < 2 * S + 4:
                m = (2 * S + 4 - q) / 2 / q
                P[i][0] += dx * m; P[i][1] += dy * m; P[j][0] -= dx * m; P[j][1] -= dy * m
text = lambda x, y, s, size=11, fill="var(--mute)", anchor="middle", more="": f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}"{more}>{s}</text>'
o = []
for v in (.25, .30, .35, .40):
    o += [f'<path d="M{px(v)} {T}V{B}" stroke="var(--line)"/>', text(px(v), B + 16, pct(v))]
for v in (2, 2.5, 3, 3.5, 4, 4.5):
    o += [f'<path d="M{L} {py(v)}H{RR}" stroke="var(--line)"/>', text(L - 6, py(v) + 4, f"{v:.1f}", anchor="end")]
o += [f'<path d="M{px(mx)} {T}V{B}M{L} {py(my)}H{RR}" stroke="var(--mute)" stroke-dasharray="4 4"/>',
      text(RR, py(my) - 5, "average", 10, anchor="end"),
      text(L, 15, "KILLS PER SET", 12, "#fff", "start", ' font-weight="700"'), text((L + RR) / 2, B + 38, "HITTING PERCENTAGE", 12, "#fff", more=' font-weight="700"'),
      text(RR, 15, "MORE OF BOTH", 11, "var(--go)", "end", ' font-weight="700"')]
halo = ' stroke="var(--bg)" stroke-width="4" paint-order="stroke" stroke-linejoin="round"'
for r, p in zip(R, P):
    x, y = (round(v, 1) for v in p)
    dx, dy, a = {"right": (S + 5, -1, "start"), "left": (-S - 5, -1, "end"), "down": (0, S + 14, "middle"), "up": (0, -S - 18, "middle")}[r["label"]]
    o.append(f'<g><title>{html.escape(r["player"])}, {html.escape(r["school"])}: {r["y"]:.2f} kills per set, {pct(r["x"])} hitting</title>'
             f'<circle cx="{x}" cy="{y}" r="{S}" fill="#fff"/><image href="{face(r)}" x="{x - S + 1.5:.1f}" y="{y - S + 1.5:.1f}" width="{2 * S - 3}" height="{2 * S - 3}"/>'
             + text(round(x + dx, 1), round(y + dy, 1), html.escape(r["player"].split(" ", 1)[1]), 14, "#fff", a, halo + ' font-weight="600"')
             + text(round(x + dx, 1), round(y + dy + 12, 1), html.escape(r["school"]), 11, "var(--soft)", a, halo) + "</g>")
src.with_suffix(".svg").write_text(f'<svg viewBox="0 0 {W} {H}" font-family="inherit">' + "".join(o) + "</svg>\n", encoding="utf-8")
print("above average in both:", [r["player"] for r in R if r["x"] > mx and r["y"] > my], round(mx, 4), round(my, 3))
