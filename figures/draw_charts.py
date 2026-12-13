"""Draw the charts of the chapters that have no notebook. Run from the repository with the Python of environment.yml:

  python figures/draw_charts.py            all
  python figures/draw_charts.py geoid <world_map.gpkg>      one chart. The file is the world map inside QGIS: it adds the
                                                            coastlines (folder resources/data of the QGIS installation)
"""
import os
import sys
from pathlib import Path

os.environ["GDAL_DISABLE_READDIR_ON_OPEN"] = "EMPTY_DIR"
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import rasterio  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from rasterio.windows import from_bounds  # noqa: E402
from say import LANG, OUT, say  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "sample-data"
plt.style.use(ROOT / "assets" / "map.mplstyle")
INK, SOFT, WATER, GROUND, TREES, RED = "#2b2320", "#75695f", "#4f86a6", "#8c5a3c", "#7d9a5f", "#c4553a"
GOOGLE = "GEM-15 v1.1, this dataset is produced by Google, CC BY 4.0. OSGeo Indonesia."


def sheet(width, height, title, under, credit, bottom=0.17, top=0.76, left=0.075, right=0.955):
    """A figure with the same margins everywhere: title and quiet line above, credit below, all from the left edge."""
    fig = plt.figure(figsize=(width, height), layout="none")
    edge = 0.5 / width
    fig.text(edge, 1 - 0.52 / height, say(title), fontsize=19, weight="bold", family=["Georgia", "DejaVu Serif"], va="top")
    fig.text(edge, 1 - 0.95 / height, say(under), fontsize=10.5, style="italic", color=SOFT, family=["Georgia", "DejaVu Serif"], va="top")
    fig.text(edge, 0.42 / height, say(credit), fontsize=7.5, color=SOFT, va="bottom")
    return fig, fig.add_axes([left, bottom, right - left, top - bottom])


def save(fig, name):
    fig.savefig(OUT / name, dpi=200, bbox_inches=None)
    plt.close(fig)
    print(name)


def row(name, y_km, west, east):
    """Heights along a west-east line, y_km above the lower edge of the map. Returns km from the left edge and heights."""
    with rasterio.open(DATA / name) as src:
        line = int(src.height - y_km * 1000 / src.res[0])
        z = src.read(1, window=((line, line + 1), (0, src.width)), masked=True).filled(np.nan)[0]
        x = (np.arange(src.width) + 0.5) * src.res[0] / 1000
    use = (x >= west) & (x <= east)
    return x[use], z[use]


def section():
    """Chapter 2: surface and ground along one line across the Taritatu."""
    y, west, east = 14.6, 6.4, 18.2
    x, ground = row("taritatu_dtm.tif", y, west, east)
    _, surface = row("taritatu_dsm.tif", y, west, east)
    fig, ax = sheet(10, 5.2, "Surface and ground height along a line", "The same 12 km across the Taritatu, seen as a surface and as the ground below it",
                    "Heights are drawn about 65 times larger than distances, so the trees look like towers. " + GOOGLE, bottom=0.235)
    low = 36
    wet = np.isnan(ground)
    ax.fill_between(x, ground, np.fmax(surface, ground), color=TREES, alpha=0.55, lw=0)
    ax.fill_between(x, low, ground, color="#d9c3a0", lw=0)
    ax.fill_between(x, low, 47, where=wet | np.r_[wet[1:], False] | np.r_[False, wet[:-1]], color=WATER, alpha=0.75, lw=0)
    ax.plot(x, surface, color="#55713b", lw=0.8)
    ax.plot(x, ground, color=GROUND, lw=1.5)
    ax.set(xlim=(west, east), ylim=(low, 92), ylabel=say("Metres above sea level"), xlabel=say("Kilometres from the left edge of the map"))
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return fig, ax, x, ground, surface


def draw_section():
    fig, ax, x, ground, surface = section()
    wet = np.isnan(ground)
    start = np.flatnonzero(wet & ~np.r_[False, wet[:-1]])
    end = np.flatnonzero(wet & ~np.r_[wet[1:], False])
    print("  water:", [(round(x[a], 1), round(x[b], 1)) for a, b in zip(start, end) if b - a > 12])
    d = surface - ground
    print("  trees: median", np.nanmedian(d), "highest", np.nanmax(d))
    save(fig, "02-section.png")


def geoid():
    """Chapter 2: the zero line of EGM2008, compared with the smooth ellipsoid that satellites use."""
    box = (94, -11.5, 142, 7.5)

    def read(name):
        with rasterio.open(f"https://cdn.proj.org/{name}") as src:
            return src.read(1, window=from_bounds(*box, src.transform), out_shape=(760, 1920), resampling=rasterio.enums.Resampling.cubic)

    new, old = read("us_nga_egm08_25.tif"), read("us_nga_egm96_15.tif")
    import geopandas as gpd
    land = gpd.read_file(sys.argv[2], layer="countries") if len(sys.argv) > 2 else None
    colours = LinearSegmentedColormap.from_list("geoid", ["#2f5d73", "#7fb0b5", "#f3ecd2", "#e0a866", "#a9543a", "#6e3b2e"])
    fig, ax = sheet(10, 6.0, "Geoid height in Indonesia", "How far sea level (EGM2008) lies above or below the smooth ellipsoid that satellites measure from",
                    "Geoid height of EGM2008, from the PROJ project (data: US National Geospatial-Intelligence Agency). Coastlines: the world map in "
                    "QGIS. OSGeo Indonesia.", bottom=0.225, top=0.79, left=0.05, right=0.95)
    image = ax.imshow(new, cmap=colours, vmin=-60, vmax=90, extent=[box[0], box[2], box[1], box[3]], interpolation="bilinear", aspect="auto")
    lon, lat = np.linspace(box[0], box[2], new.shape[1]), np.linspace(box[3], box[1], new.shape[0])
    lines = ax.contour(lon, lat, new, levels=range(-50, 90, 10), colors=INK, linewidths=0.35, alpha=0.6)
    ax.clabel(lines, lines.levels[::2], fontsize=6.5, fmt="%d")
    if land is not None:
        land.boundary.plot(ax=ax, color=INK, lw=0.7)
    for name, x, y, side in (("Banda Aceh", 95.32, 5.55, 1), ("Bojonegoro", 111.88, -7.15, 1), ("Taritatu", 139.17, -3.37, -1)):
        r, c = int((box[3] - y) / (box[3] - box[1]) * new.shape[0]), int((x - box[0]) / (box[2] - box[0]) * new.shape[1])
        ax.plot(x, y, "o", ms=6, mfc="#fffdf6", mec=INK, mew=1.2)
        ax.annotate(f"{name}: {new[r, c]:+.0f} m", (x, y), xytext=(8 * side, 7), textcoords="offset points", ha="left" if side > 0 else "right",
                    fontsize=9.5, weight="bold", family=["Georgia", "DejaVu Serif"],
                    bbox=dict(fc="#fffdf6", ec="none", alpha=0.85, pad=1.5))
        print(f"  {name}: EGM2008 {new[r, c]:.1f}, EGM96 {old[r, c]:.1f}, EGM2008 minus EGM96 {new[r, c] - old[r, c]:+.1f} m")
    d = new - old
    print(f"  in the box: EGM2008 {new.min():.0f} to {new.max():.0f} m; minus EGM96 {d.min():.1f} to {d.max():.1f} m; more than 1 m apart in {np.mean(abs(d) > 1):.0%}")
    ax.set(xlim=(box[0], box[2]), ylim=(box[1], box[3]), xlabel="", ylabel="")
    ax.set_xticks(range(95, 142, 10), [f"{v}°{'BT' if LANG == 'id' else 'E'}" for v in range(95, 142, 10)])
    ax.set_yticks([-10, -5, 0, 5], ["10°LS", "5°LS", "0°", "5°LU"] if LANG == "id" else ["10°S", "5°S", "0°", "5°N"])
    bar = fig.colorbar(image, cax=fig.add_axes([0.05, 0.135, 0.34, 0.022]), orientation="horizontal")
    bar.set_ticks([-60, -30, 0, 30, 60, 90], labels=["-60 m", "-30", "0", "+30", "+60", "+90"])
    save(fig, "02-geoid.png")


def houses():
    """Chapter 9: share of the land and share of the buildings by height. The numbers are printed by qgis/build_villages.py."""
    words = ["more than 2 m\nbelow", "1 to 2 m\nbelow", "0 to 1 m\nbelow", "0 to 1 m\nabove", "1 to 2 m\nabove", "more than 2 m\nabove"]
    land, built = np.array([5.0, 19.2, 37.5, 22.6, 8.8, 29.3]), np.array([280, 4278, 22095, 32920, 13907, 15960])
    fig, ax = sheet(10, 5.2, "Land and buildings by height class", "Share of the land and of the buildings around Bojonegoro, by height compared with the riverbanks",
                    "Buildings: © OpenStreetMap contributors, Overture Maps Foundation, ODbL. " + GOOGLE, bottom=0.21, top=0.77, left=0.05)
    x = np.arange(6)
    for shift, values, colour, name in ((-0.2, land / land.sum(), "#d9c3a0", "of the land"), (0.2, built / built.sum(), INK, "of the buildings")):
        ax.bar(x + shift, values * 100, 0.36, color=colour, label=say(name))
        for a, v in zip(x + shift, values * 100):
            ax.text(a, v + 0.7, f"{v:.0f}%" if v >= 0.5 else "<1%", ha="center", fontsize=8.5, color=INK)
    ax.set_xticks(x, [say(w) for w in words])
    ax.tick_params(axis="x", length=0)
    ax.set(yticks=[], ylim=(0, 41))
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.legend(frameon=False, loc="upper left", fontsize=9.5)
    save(fig, "09-share.png")


def valley():
    """Chapter 10: the floor of the dry valley, and the land beside it."""
    import geopandas as gpd
    line = gpd.read_file(DATA / "sadeng_valley.fgb").geometry.iloc[0]
    with rasterio.open(DATA / "sadeng_dtm.tif") as src:
        z = src.read(1, masked=True).filled(np.nan)
        d = np.arange(0, line.length, 60)
        cells = [src.index(*line.interpolate(v).coords[0]) for v in d]

    def around(reach, share):
        """A low or high value of the cells within `reach` cells of the line, smoothed over 600 m."""
        raw = np.array([np.nanpercentile(z[max(0, r - reach):r + reach + 1, max(0, c - reach):c + reach + 1], share) for r, c in cells])
        return np.array([np.median(raw[abs(d - v) < 300]) for v in d])

    floor, beside, km = around(5, 5), around(25, 85), d / 1000
    fig, ax = sheet(10, 5.2, "Profile of the dry valley floor", "The floor of the valley from the plain of Giritontro (left) to the beach of Sadeng (right)",
                    "The floor is the lowest 5% of the ground within 150 m of the line, smoothed over 600 m. " + GOOGLE, bottom=0.235)
    ax.fill_between(km, floor, beside, color="#e6d5b4", lw=0)
    ax.fill_between(km, 0, floor, color="#bf9a6b", lw=0)
    ax.plot(km, beside, color="#9c7a55", lw=1)
    ax.plot(km, floor, color=INK, lw=1.8)
    top = floor[:int(15000 / 60)].argmax()
    print(f"  highest floor {floor[top]:.0f} m at {km[top]:.1f} km; left end {floor[0]:.0f} m; right end {floor[-1]:.0f} m; length {km[-1]:.1f} km")
    for k in (14, 20, 25, 30):
        print(f"  at {k} km: floor {floor[int(k * 1000 / 60)]:.0f} m, land beside it {beside[int(k * 1000 / 60)]:.0f} m")
    ax.plot(km[top], floor[top], "o", ms=7, mfc=RED, mec=INK, zorder=5)
    serif = dict(fontsize=10.5, weight="bold", family=["Georgia", "DejaVu Serif"])
    ax.annotate(f"{say('highest point')}, {floor[top]:.0f} m", (km[top], floor[top]), (km[top] - 0.6, floor[top] + 62), ha="right",
                arrowprops=dict(arrowstyle="-", color=SOFT, lw=0.8), **serif)
    for a, b, words, high in ((km[top] - 1, 1.5, "water runs north", 95), (km[top] + 2.5, km[-1] - 4, "the valley falls to the south", 50)):
        ax.annotate("", (b, high), (a, high), arrowprops=dict(arrowstyle="-|>", color="#fffdf6", lw=2))
        ax.text((a + b) / 2, high - 8, say(words), ha="center", va="top", color="#fffdf6", **serif)
    ax.text(16.5, 250, say("the land beside the valley"), ha="center", color="#6b5138", style="italic", fontsize=9.5, family=["Georgia", "DejaVu Serif"])
    ax.set(xlim=(0, km[-1]), ylim=(0, 370), ylabel=say("Metres above sea level"), xlabel=say("Kilometres along the valley"))
    ax.spines[["top", "right"]].set_visible(False)
    save(fig, "10-valley.png")


CHARTS = {"valley": valley, "section": draw_section, "geoid": geoid, "houses": houses}
if __name__ == "__main__":
    for chart in sys.argv[1:2] or CHARTS:
        CHARTS[chart]()
