"""Finish the free-style infographic of Chapter 14: add the four notes with curved arrows to the SVG that QGIS
exported, then let Inkscape write the A3 PDF and a PNG for the chapter.

  python qgis/finish_infographic.py <folder with old_river_channels.svg>

The chapter does these steps by hand in Inkscape. This script does the same, so that the numbers in the notes
come from the data and the result can be checked. Run it with the Python that has geopandas and rasterio.
"""
import re
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

import geopandas as gpd
import numpy as np
import rasterio
from scipy.ndimage import gaussian_filter1d
from shapely.geometry import LineString, Point

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "figures"))
from say import LANG, OUT, say  # noqa: E402

DATA = ROOT / "sample-data"
INKSCAPE = Path("C:/Program Files/Inkscape/bin/inkscape.com")
W, H, M = 420, 297, 14
INK, GREY, SERIF = "#2e2b28", "#77726b", "Georgia"
folder = Path(sys.argv[1])                                                 # use one folder per language
source = folder / "old_river_channels.svg"

# ---------------------------------------------------------------- the places the notes point at, from the data
with rasterio.open(DATA / "taritatu_river_map.tif") as src:
    b = src.bounds
cut = ((b.top - b.bottom) - (b.right - b.left) * H / W) / 2               # the QGIS map keeps the full width
view = (b.left, b.right, b.bottom + cut, b.top - cut)


def to_page(x, y):
    return (x - view[0]) / (view[1] - view[0]) * W, (view[3] - y) / (view[3] - view[2]) * H


channels = gpd.read_file(DATA / "taritatu_example.fgb")
named = channels.set_index("name").geometry


def end_at(a, b_):
    g = named[a]
    return min((Point(g.coords[0]), Point(g.coords[-1])), key=lambda p: p.distance(named[b_]))


stops = [end_at(a, b_) for a, b_ in (("J", "I"), ("I", "H"), ("H", "Taritatu"))]

river = named["Taritatu"]
points = np.array([river.interpolate(v).coords[0] for v in np.arange(0, river.length, 50)])
middle = LineString(gaussian_filter1d(points, 120, axis=0, mode="nearest"))       # the middle line of Chapter 7
far, far_at = 0, None
for _, ch in channels[channels.steps_back != 0].iterrows():
    for c in ch.geometry.coords:
        if middle.distance(Point(c)) > far:
            far, far_at = middle.distance(Point(c)), c

line_y, along = 14600, np.arange(6400, 18200, 15)                         # the profile line, ledger L13
places = [(b.left + v, b.bottom + line_y) for v in along]


def sample(name):
    with rasterio.open(DATA / f"taritatu_{name}.tif") as src:
        v = np.array([s[0] for s in src.sample(places)], float)
        return np.where(v == src.nodata, np.nan, v)


gap = sample("dsm") - sample("dtm")
k = int(np.nanargmax(gap))
print(f"farthest old channel {far / 1000:.2f} km from the middle line; forest {np.nanmax(gap):.1f} m above the ground")

# ---------------------------------------------------------------- the notes: Georgia, selective bold, a tight white box
PT = 0.3528                                                               # mm per point
SIZE = 8.4


def note(x, y, lines, to, bend=0.3):
    """lines: a list of lines, each a list of (words, bold). to: the page point the arrow ends at."""
    size, lead = SIZE * PT, SIZE * PT * 1.3
    width = max(sum(len(w if w[:1].isdigit() else say(w)) * (0.53 if bold else 0.48) for w, bold in line) for line in lines) * size
    height = lead * len(lines)
    pad = 1.3
    out = [f'<rect x="{x - pad:.2f}" y="{y - pad:.2f}" width="{width + 2 * pad:.2f}" height="{height + 2 * pad:.2f}" '
           f'fill="white" fill-opacity="0.85"/>']
    for i, line in enumerate(lines):
        spans = "".join(f'<tspan font-weight="{"bold" if bold else "normal"}">{escape(w if w[:1].isdigit() else say(w))}</tspan>'
                        for w, bold in line)
        out.append(f'<text x="{x:.2f}" y="{y + size * 0.82 + i * lead:.2f}" font-family="{SERIF}" font-size="{size:.3f}" '
                   f'fill="{INK}" xml:space="preserve">{spans}</text>')
    tx, ty = to                                                           # start on the side that faces the target
    if ty > y + height + 3:
        sx, sy = np.clip(tx, x + 4, x + width - 4), y + height + pad + 1
    elif ty < y - 3:
        sx, sy = np.clip(tx, x + 4, x + width - 4), y - pad - 1
    else:
        sx, sy = (x + width + pad + 1, y + height / 2) if tx > x + width else (x - pad - 1, y + height / 2)
    dx, dy = tx - sx, ty - sy
    length = np.hypot(dx, dy)
    ex, ey = tx - dx / length * 2.5, ty - dy / length * 2.5               # stop short of the feature
    cx, cy = (sx + ex) / 2 - dy * bend, (sy + ey) / 2 + dx * bend          # one gentle curve
    out.append(f'<path d="M {sx:.2f} {sy:.2f} Q {cx:.2f} {cy:.2f} {ex:.2f} {ey:.2f}" fill="none" stroke="{GREY}" '
               f'stroke-width="0.25" marker-end="url(#tip)"/>')
    return "\n".join(out)


notes = ['<marker id="tip" viewBox="0 0 6 6" refX="5" refY="3" markerWidth="5" markerHeight="5" orient="auto">'
         f'<path d="M 0 0 L 6 3 L 0 6 z" fill="{GREY}"/></marker>']
for p in stops:                                                           # ring the three ends that give the order
    px, py = to_page(p.x, p.y)
    notes.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="1.15" fill="none" stroke="{INK}" stroke-width="0.28"/>')
notes.append(note(M + 2, 168, [[("Read age from the ends. ", False), ("J stops at I", True), (",", False)],
                               [("I stops at H, H at today's river:", False)],
                               [("J is ", False), ("three steps", True), (" older than the river.", False)]],
                  to_page(stops[0].x, stops[0].y), 0.15))
r = named["R"].interpolate(0.6, normalized=True)
notes.append(note(305, 150, [[("Old loop R was cut off", False)], [("and is ", False), ("now a lake", True), (".", False)]],
                  to_page(r.x, r.y), -0.3))
notes.append(note(364, 152, [[("The river has wandered: an old", False)],
                             [("channel lies ", False), (f"{far / 1000:.1f} km".replace(".", "," if LANG == "id" else "."), True), (" from the", False)],
                             [("middle of the plain.", False)]], to_page(*far_at), 0.3))
kx, ky = to_page(b.left + along[k], b.bottom + line_y)
notes.append(note(M + 2, 122, [[("Here the forest stands ", False), (f"{np.nanmax(gap):.0f} m", True)],
                               [("above the ground.", False)]], (kx, ky - 1), -0.12))

# ---------------------------------------------------------------- put them in the SVG as their own layer
svg = source.read_text(encoding="utf-8")
box = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
scale = float(box.group(1)) / W                                           # SVG units per mm
layer = (f'<g id="notes" inkscape:groupmode="layer" inkscape:label="Notes" '
         f'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" transform="scale({scale:.5f})">\n'
         + "\n".join(notes) + "\n</g>\n")
finished = folder / "old_river_channels_finished.svg"
finished.write_text(svg.replace("</svg>", layer + "</svg>"), encoding="utf-8")

# ---------------------------------------------------------------- Inkscape writes the PDF for print and the PNG
for kind, extra, target in (("pdf", [], folder / "old_river_channels.pdf"),
                            ("png", ["--export-dpi=110", "--export-background=white"], OUT / "14-finished.png")):
    subprocess.run([str(INKSCAPE), str(finished), f"--export-type={kind}", *extra, f"--export-filename={target}"],
                   check=True, capture_output=True)
    print(kind, target, f"{target.stat().st_size / 1e6:.1f} MB")
