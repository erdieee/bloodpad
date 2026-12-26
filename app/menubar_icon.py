"""Turns assets/logo/menubar.svg and icon.svg into icon_data.blood: small PDFs, which AppKit draws sharp at any size.

Run it again when the logo changes: python3 app/menubar_icon.py
"""
import math
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
SVG = (HERE.parent / "assets/logo/menubar.svg").read_text()
POINTS = 18.0  # the height of the picture in the menu bar

x0, y0, width, height = map(float, re.search(r'viewBox="([^"]+)"', SVG).group(1).split())
ax, ay, bx, by, radius, _, cx, cy, dx, dy = map(float, re.search(
    r'd="M([\d.]+) ([\d.]+)L([\d.]+) ([\d.]+)A([\d.]+) ([\d.]+) 0 1 1 ([\d.]+) ([\d.]+)L([\d.]+) ([\d.]+)"', SVG).groups())
line = float(re.search(r'stroke-width="([\d.]+)"', SVG).group(1))
dot_x, dot_y, dot_r = (float(re.search(rf'<circle[^>]* {k}="([\d.]+)"', SVG).group(1)) for k in ("cx", "cy", "r"))


def arc(mx, my, r, start, end):
    """Bezier curves for a part of a circle."""
    parts = math.ceil(abs(end - start) / (math.pi / 2))
    step = (end - start) / parts
    k = 4 / 3 * math.tan(step / 4)
    out = []
    for i in range(parts):
        a, b = start + i * step, start + (i + 1) * step
        out.append("%.2f %.2f %.2f %.2f %.2f %.2f c" % (
            mx + r * (math.cos(a) - k * math.sin(a)), my + r * (math.sin(a) + k * math.cos(a)),
            mx + r * (math.cos(b) + k * math.sin(b)), my + r * (math.sin(b) - k * math.cos(b)),
            mx + r * math.cos(b), my + r * math.sin(b)))
    return " ".join(out)


# The big arc goes through the bottom, so its middle lies below the two ends.
mx = (bx + cx) / 2
my = by + math.sqrt(radius ** 2 - ((bx - cx) / 2) ** 2)
start = math.atan2(by - my, bx - mx)
end = math.atan2(cy - my, cx - mx) + 2 * math.pi
drop = f"{ax} {ay} m {bx} {by} l {arc(mx, my, radius, start, end)}"
outline = f"{line} w 1 J 1 j {drop} {dx} {dy} l S"
dot = f"{dot_x + dot_r} {dot_y} m {arc(dot_x, dot_y, dot_r, 0, 2 * math.pi)} f"
# Bottom right: a round badge with room around it, cut out of the drop.
badge_x, badge_y = x0 + width - 95, y0 + height - 95
cut = f"q {x0} {y0} {width} {height} re {badge_x + 150} {badge_y} m {arc(badge_x, badge_y, 150, 0, 2 * math.pi)} W* n"
badge = f"{badge_x + 95} {badge_y} m {arc(badge_x, badge_y, 95, 0, 2 * math.pi)} f"
PICTURES = {
    "ICON_PLAIN": f"{outline} {dot}",
    "ICON_ACTIVE": f"{drop} h f {outline} {dot}",
    "ICON_ERROR": f"{cut} {outline} {dot} Q {badge}",
}


def logo():
    """icon.svg: the drop in its colours on a square with round corners."""
    svg = (HERE.parent / "assets/logo/icon.svg").read_text()
    x, y, w, h, r = map(float, re.search(r'<rect x="([^"]+)" y="([^"]+)" width="([^"]+)" height="([^"]+)" rx="([^"]+)"', svg).groups())
    ground, red, cream = (" ".join(f"{int(c[i:i + 2], 16) / 255:.4f}" for i in (0, 2, 4)) for c in re.findall(r'(?:fill|stroke)="#(\w{6})"', svg))
    thick, big = (float(re.search(p, svg).group(1)) for p in (r'stroke-width="([\d.]+)"', r'<circle[^>]* r="([\d.]+)"'))
    corners = [(x + w - r, y + r, -1), (x + w - r, y + h - r, 0), (x + r, y + h - r, 1), (x + r, y + r, 2)]
    square = f"{x + r:.2f} {y:.2f} m"
    for cx, cy, turn in corners:
        a = turn * math.pi / 2
        square += f" {cx + r * math.cos(a):.2f} {cy + r * math.sin(a):.2f} l {arc(cx, cy, r, a, a + math.pi / 2)}"
    spot = f"{dot_x + big} {dot_y} m {arc(dot_x, dot_y, big, 0, 2 * math.pi)} f"
    return f"{ground} rg {square} h f {red} RG {thick} w 1 J 1 j {drop} {dx} {dy} l S {cream} rg {spot}"


def pdf(drawing, box=(x0, y0, width, height), points=POINTS):
    x0, y0, width, height = box
    scale = points / height
    w = width * scale
    # PDF counts y from the bottom.
    body = f"{scale:.6f} 0 0 {-scale:.6f} {-x0 * scale:.4f} {(y0 + height) * scale:.4f} cm {drawing}"
    objects = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
               f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 {w:.2f} {points:.2f}]/Contents 4 0 R/Resources<<>>>>",
               f"<</Length {len(body)}>>stream\n{body}\nendstream"]
    out, places = "%PDF-1.4\n", []
    for i, o in enumerate(objects, 1):
        places.append(len(out))
        out += f"{i} 0 obj{o}endobj\n"
    table = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n" + "".join(f"{p:010d} 00000 n \n" for p in places)
    return out + f"trailer<</Size {len(objects) + 1}/Root 1 0 R>>\nstartxref\n{table}\n%%EOF\n"


text = "/// Made from assets/logo/menubar.svg and icon.svg by menubar_icon.py. Don't edit.\nnamespace bloodpad.app\n"
files = {name: pdf(drawing) for name, drawing in PICTURES.items()}
files["ICON_APP"] = pdf(logo(), (0.0, 0.0, 1024.0, 1024.0), 512.0)
for name, data in files.items():
    literal = data.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    text += f'\npriv const {name}: str = "{literal}"\n'
(HERE / "icon_data.blood").write_text(text)
