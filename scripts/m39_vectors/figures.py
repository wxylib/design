"""Figures for the vector rotation note. Run after fetch.py and checks.py."""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
from osgeo import gdal

import uvrot
from checks import read, angdiff

gdal.UseExceptions()
gdal.PushErrorHandler("CPLQuietErrorHandler")
INK, INK2, LAND = "#191919", "#666666", "#e6e6e6"
SPEED = LinearSegmentedColormap.from_list(
    "speed", ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
SPEED.set_bad(LAND)
DIVERGE = LinearSegmentedColormap.from_list(
    "div", ["#0e3d7e", "#338ced", "#efefef", "#f18a59", "#a3241b"])
DIVERGE.set_bad(LAND)
plt.rcParams.update({"font.size": 9, "text.color": INK, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2,
                     "axes.edgecolor": "#cccccc"})


def extent(gt, shape):
    return [gt[0], gt[0] + gt[1] * shape[1], gt[3] + gt[5] * shape[0], gt[3]]


def quiver(ax, u, v, gt, step, scale, color=INK):
    X, Y = uvrot.target_centres(gt, u.shape[1], u.shape[0])
    s = (slice(step // 2, None, step), slice(step // 2, None, step))
    a, b = u[s], v[s]
    m = np.hypot(a, b) > 0.05
    ax.quiver(X[s][m], Y[s][m], a[m], b[m], color=color, scale=scale,
              width=0.0022, headwidth=3.5, headlength=4, headaxislength=3.5,
              pivot="middle")


def bare(ax):
    ax.set_xticks([]); ax.set_yticks([]); ax.set_aspect("equal")


def southern():
    u, v, gt, _ = read("glorys_plain_3031.tif")
    ru, rv, _, _ = read("glorys_rotated_3031.tif")
    sp = np.hypot(u, v)
    ext = extent(gt, u.shape)
    fig, axs = plt.subplots(1, 2, figsize=(10, 5.4), constrained_layout=True)
    for ax, (a, b), title in zip(axs, [(u, v), (ru, rv)],
                                 ["Plain reprojection: components left in east/north",
                                  "Rotated to the EPSG:3031 grid"]):
        im = ax.imshow(sp, extent=ext, cmap=SPEED, vmin=0, vmax=0.8)
        quiver(ax, a, b, gt, 34, 7)
        ax.set_title(title, loc="left")
        bare(ax)
    fig.colorbar(im, ax=axs, shrink=0.6, label="surface speed (m/s)")
    fig.suptitle("GLORYS12 surface currents, 2025-01-15, south of 30S in EPSG:3031. "
                 "The Antarctic Circumpolar Current runs east (clockwise here).",
                 x=0.01, ha="left", fontsize=9, color=INK2)
    fig.savefig("fig-southern-ocean.png", dpi=150)
    plt.close(fig)

    # Zoom: Drake Passage and the Scotia Sea, where the grid turns quickly
    x0, x1, y0, y1 = -3.6e6, -1.4e6, 0.6e6, 2.8e6
    c0 = int((x0 - gt[0]) / gt[1]); c1 = int((x1 - gt[0]) / gt[1])
    r0 = int((gt[3] - y1) / -gt[5]); r1 = int((gt[3] - y0) / -gt[5])
    win = (slice(r0, r1), slice(c0, c1))
    gtw = (gt[0] + c0 * gt[1], gt[1], 0, gt[3] + r0 * gt[5], 0, gt[5])
    fig, axs = plt.subplots(1, 2, figsize=(10, 5.2), constrained_layout=True)
    for ax, (a, b), title in zip(axs, [(u, v), (ru, rv)], ["Plain", "Rotated"]):
        ax.imshow(sp[win], extent=extent(gtw, sp[win].shape), cmap=SPEED, vmin=0, vmax=0.8)
        quiver(ax, a[win], b[win], gtw, 6, 12)
        ax.set_title(title, loc="left")
        bare(ax)
    fig.suptitle("Drake Passage, same data: arrows in the plain warp point along the "
                 "old east/north axes, not along the flow", x=0.01, ha="left",
                 fontsize=9, color=INK2)
    fig.savefig("fig-drake-passage.png", dpi=150)
    plt.close(fig)


def angle_map():
    u, v, gt, wkt = read("glorys_plain_3031.tif")
    a = uvrot.angle_field(gt, u.shape[1], u.shape[0], wkt, "EPSG:4326")
    a[np.isnan(u)] = np.nan
    fig, ax = plt.subplots(figsize=(5.4, 5), constrained_layout=True)
    im = ax.imshow(a, extent=extent(gt, u.shape), cmap=DIVERGE, vmin=-180, vmax=180)
    bare(ax)
    ax.set_title("Angle plain reprojection misses (degrees)", loc="left")
    fig.colorbar(im, ax=ax, shrink=0.8, ticks=[-180, -90, 0, 90, 180],
                 label="turn from source east to target +x")
    fig.savefig("fig-angle-3031.png", dpi=150)
    plt.close(fig)


def arctic():
    u0, v0, gt, _ = read("arctic_latlon_uv.tif")
    pu, pv, _, _ = read("arctic_plain_latlon.tif")
    ru, rv, _, _ = read("arctic_rotated_latlon.tif")
    m = ~np.isnan(u0) & ~np.isnan(pu) & (np.hypot(u0, v0) > 0.05)
    a0 = np.degrees(np.arctan2(v0, u0))
    dp = angdiff(np.degrees(np.arctan2(pv, pu)), a0)
    dr = angdiff(np.degrees(np.arctan2(rv, ru)), a0)
    # Show on the model's own polar grid: warp the difference rasters there.
    def to_native(arr, name):
        src = gdal.GetDriverByName("MEM").Create("", arr.shape[1], arr.shape[0], 1, gdal.GDT_Float32)
        src.SetGeoTransform(gt); src.SetProjection(uvrot.srs("EPSG:4326").ExportToWkt())
        b = src.GetRasterBand(1); b.SetNoDataValue(float("nan"))
        b.WriteArray(np.where(m, arr, np.nan).astype("float32"))
        nat = gdal.Open("arctic_native_vxvy.tif")
        g = nat.GetGeoTransform()
        out = gdal.Warp("", src, format="MEM", dstSRS=nat.GetProjection(),
                        outputBounds=[g[0], g[3] + g[5] * nat.RasterYSize,
                                      g[0] + g[1] * nat.RasterXSize, g[3]],
                        width=nat.RasterXSize, height=nat.RasterYSize, resampleAlg="near",
                        dstNodata=float("nan"))
        return out.ReadAsArray(), out.GetGeoTransform()
    npl, gtn = to_native(dp, "plain")
    nrt, _ = to_native(dr, "rot")
    ext = extent(gtn, npl.shape)
    fig = plt.figure(figsize=(11, 4.4), constrained_layout=True)
    gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 1.05])
    for i, (arr, title) in enumerate([(npl, "Plain warp minus Copernicus"),
                                      (nrt, "Rotated warp minus Copernicus")]):
        ax = fig.add_subplot(gs[i])
        im = ax.imshow(arr, extent=ext, cmap=DIVERGE, vmin=-180, vmax=180)
        bare(ax); ax.set_title(title, loc="left")
    fig.colorbar(im, ax=fig.axes[:2], shrink=0.75, ticks=[-180, -90, 0, 90, 180],
                 label="current direction difference (degrees)")
    ax = fig.add_subplot(gs[2])
    bins = np.linspace(-180, 180, 145)
    ax.hist(dp[m], bins=bins, color="#84b9f3", label="plain")
    ax.hist(dr[m], bins=bins, color="#0e3d7e", label="rotated")
    ax.set_yscale("log"); ax.set_xticks([-180, -90, 0, 90, 180])
    ax.set_xlabel("direction difference (degrees)"); ax.set_ylabel("cells (log)")
    ax.legend(frameon=False)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    c = json.load(open("checks.json"))["arctic_vs_copernicus_latlon"]
    ax.set_title("median %.1f vs %.2f degrees" % (c["plain"]["median_angle_diff_deg"],
                                                   c["rotated"]["median_angle_diff_deg"]),
                 loc="left")
    fig.suptitle("ARC MFC TOPAZ, 2025-01-15: native grid-relative vxo/vyo warped to "
                 "Copernicus's own lat/lon version of the product (speed > 0.05 m/s)",
                 x=0.01, ha="left", fontsize=9, color=INK2)
    fig.savefig("fig-arctic-check.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    southern()
    angle_map()
    arctic()
