"""Numbers and figure for docs/m38-tasmanian-lidar.md.

Reads the Land Tasmania LiDAR coverage indexes and the municipality
boundaries from the cloud-native LIST mirror on Source Cooperative
(mdsumner/thelist-opendata, GeoParquet, EPSG:28355), and an overview of
the Tasmania 2 m DEM COG (alexgleith/tasmania-dem-2m) for shading. All
reads are HTTP, with GDAL's /vsicurl/.

Prints a table per project (year, tiles, area, nominal pulse density,
download route), union areas by capture era over land, and a size
estimate for the whole point holding; writes docs/img/m38-coverage.png.

Needs osgeo.gdal, numpy and matplotlib. In an image with GDAL and its
Python bindings already in a uv venv (gdal-r-ci's /opt/gdal-py):

    uv pip install --python /opt/gdal-py/bin/python matplotlib
    python scripts/m38_tas_lidar.py

Elsewhere, osgeo.gdal has no PyPI wheel; conda-forge `gdal` provides it.
"""

import collections
import os
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch
from osgeo import gdal, ogr

gdal.UseExceptions()
gdal.SetConfigOption("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")

MIRROR = "/vsicurl/https://data.source.coop/mdsumner/thelist-opendata/geoparquet"
ALL = f"{MIRROR}/lidar_index_all_projects/statewide/lidar_index_all_projects_statewide.parquet"
MUNI = f"{MIRROR}/municipality/statewide/municipality_statewide.parquet"
DEM = "/vsicurl/https://data.source.coop/alexgleith/tasmania-dem-2m/Tasmania_Statewide_2m_DEM_14-08-2021.tif"
OUT = os.path.join(os.path.dirname(__file__), "..", "docs", "img", "m38-coverage.png")

ERAS = [  # (label, first year, last year, colour)
    ("2008-2012", 2008, 2012, "#9ecae1"),
    ("2013-2016", 2013, 2016, "#4292c6"),
    ("2017-2020", 2017, 2020, "#f16913"),
    ("2021-2024", 2021, 2024, "#7f2704"),
]


def era_of(year):
    for e in ERAS:
        if e[1] <= year <= e[2]:
            return e
    raise ValueError(year)


def read_projects():
    ds = gdal.OpenEx(ALL, gdal.OF_VECTOR)
    lyr = ds.GetLayer(0)
    rows = []
    for f in lyr:
        ppm = re.match(r"\s*([0-9.]+)", f.GetField("PPM") or "")
        rows.append(dict(
            name=f.GetField("PROJ_NAME").strip(),
            year=int(f.GetField("YEAR")),
            area=f.GetField("AREA_SQ_KM") or 0.0,
            ppm=float(ppm.group(1)) if ppm else float("nan"),
            download=(f.GetField("DOWNLOAD") or "").strip(),
            geom=f.GetGeometryRef().Clone(),
        ))
    return rows


def union(geoms):
    out = ogr.Geometry(ogr.wkbMultiPolygon)
    for g in geoms:
        out = out.Union(g.MakeValid())
    return out


def land():
    ds = gdal.OpenEx(MUNI, gdal.OF_VECTOR)
    return union(f.GetGeometryRef().Clone() for f in ds.GetLayer(0))


def main():
    rows = read_projects()
    tas = land()
    land_km2 = tas.GetArea() / 1e6
    print(f"land area (29 LGAs): {land_km2:,.0f} km2")

    proj = collections.OrderedDict()
    for r in sorted(rows, key=lambda r: (r["year"], r["name"])):
        p = proj.setdefault(r["name"], dict(year=r["year"], n=0, area=0.0, ppm=set(), dl=set()))
        p["n"] += 1
        p["area"] += r["area"]
        p["ppm"].add(r["ppm"])
        p["dl"].add("elvis" if "fsdf" in r["download"] else "none listed")
    print("\nyear | project | polygons | km2 | pulses/m2 | download")
    for k, p in proj.items():
        ppm = "/".join(f"{v:g}" for v in sorted(p["ppm"]))
        print(f"{p['year']} | {k} | {p['n']} | {p['area']:,.0f} | {ppm} | {', '.join(sorted(p['dl']))}")

    print("\nunion over land, by era (km2, share of land)")
    all_u = union(r["geom"] for r in rows).Intersection(tas)
    for lab, y0, y1, _ in ERAS:
        u = union(r["geom"] for r in rows if y0 <= r["year"] <= y1).Intersection(tas)
        print(f"{lab}: {u.GetArea() / 1e6:,.0f} ({u.GetArea() / 1e6 / land_km2:.0%})")
    print(f"any year: {all_u.GetArea() / 1e6:,.0f} ({all_u.GetArea() / 1e6 / land_km2:.0%})")
    el = union(r["geom"] for r in rows if "fsdf" in r["download"]).Intersection(tas)
    print(f"listed on Elvis: {el.GetArea() / 1e6:,.0f} ({el.GetArea() / 1e6 / land_km2:.0%})")

    # Size: nominal pulses times a returns factor times bytes per point in LAZ.
    pulses = sum(r["area"] * 1e6 * r["ppm"] for r in rows if r["ppm"] == r["ppm"])
    print(f"\nnominal pulses, all projects: {pulses / 1e9:,.0f} billion")
    for returns, bpp in ((1.5, 5.0), (2.5, 7.0)):
        print(f"  x{returns} points per pulse, {bpp:g} bytes per LAZ point: "
              f"{pulses * returns * bpp / 1e12:,.1f} TB")

    figure(rows, tas, proj)


def figure(rows, tas, proj):
    # Shade from a coarse overview of the 2 m DEM (level 447 x 279 is too
    # coarse; ask GDAL for a 1600-wide read and let it pick the overview).
    ds = gdal.Open(DEM)
    xmin, ymin, xmax, ymax = 215000, 5150000, 650000, 5620000
    gt = ds.GetGeoTransform()
    xoff = int((xmin - gt[0]) / gt[1]); yoff = int((ymax - gt[3]) / gt[5])
    xs = int((xmax - xmin) / gt[1]); ys = int((ymax - ymin) / -gt[5])
    w = 1000; h = int(w * ys / xs)
    z = ds.GetRasterBand(1).ReadAsArray(xoff, yoff, xs, ys, buf_xsize=w, buf_ysize=h).astype("f8")
    z[z < -1000] = np.nan
    dy, dx = np.gradient(np.nan_to_num(z, nan=0.0), (ymax - ymin) / h, (xmax - xmin) / w)
    shade = (1 - np.hypot(dx, dy) * 6).clip(0.35, 1.0)
    shade[np.isnan(z)] = 1.0

    fig, (ax, bx) = plt.subplots(1, 2, figsize=(13, 6.6), gridspec_kw=dict(width_ratios=[1.05, 1]))
    ax.imshow(shade, cmap="Greys_r", vmin=0, vmax=1.15, extent=(xmin, xmax, ymin, ymax), alpha=0.9)
    for lab, y0, y1, col in ERAS:  # oldest first, so newer captures sit on top
        for r in rows:
            if y0 <= r["year"] <= y1:
                g = r["geom"]
                for i in range(g.GetGeometryCount()) if g.GetGeometryType() in (ogr.wkbMultiPolygon, ogr.wkbMultiPolygon25D) else [None]:
                    poly = g.GetGeometryRef(i) if i is not None else g
                    ring = np.array(poly.GetGeometryRef(0).GetPoints())[:, :2]
                    ax.fill(ring[:, 0], ring[:, 1], color=col, alpha=0.75, lw=0)
    for i in range(tas.GetGeometryCount()):
        ring = np.array(tas.GetGeometryRef(i).GetGeometryRef(0).GetPoints())[:, :2]
        ax.plot(ring[:, 0], ring[:, 1], color="0.25", lw=0.4)
    ax.set_xlim(xmin, xmax); ax.set_ylim(ymin, ymax); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title("Land Tasmania LiDAR index, all 228 project areas", fontsize=11)
    ax.legend(handles=[Patch(color=c, label=l) for l, _, _, c in ERAS], loc="lower left",
              title="capture", fontsize=9, frameon=True)

    years = range(2008, 2025)
    on = collections.Counter(); off = collections.Counter(); dens = collections.defaultdict(list)
    for r in rows:
        (on if "fsdf" in r["download"] else off)[r["year"]] += r["area"]
        dens[r["year"]].append((r["ppm"], r["area"]))
    bx.bar(list(years), [on[y] for y in years], color="#4292c6", label="index links to Elvis")
    bx.bar(list(years), [off[y] for y in years], bottom=[on[y] for y in years], color="#7f2704",
           label="no download listed")
    for y in years:
        if dens[y]:
            a = sum(w for _, w in dens[y]); m = sum(p * w for p, w in dens[y]) / a
            bx.text(y, on[y] + off[y] + 150, f"{m:.0f}", ha="center", fontsize=8, color="0.3")
    bx.set_xticks(list(range(2008, 2025, 2)))
    bx.set_ylim(0, max(on[y] + off[y] for y in years) * 1.08)
    bx.set_ylabel("project area, km2 (overlaps counted)")
    bx.set_title("Area by capture year; label = mean nominal pulses per m2", fontsize=11)
    bx.legend(fontsize=9, frameon=False)
    bx.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT, dpi=110)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
