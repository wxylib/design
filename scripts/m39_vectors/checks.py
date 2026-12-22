"""Checks of the rotation reference and of plain GDAL reprojection.

1. Analytic: uniform eastward flow on EPSG:4326 taken to EPSG:3031. East at
   longitude L points at map angle -L there (x = r sin L, y = r cos L), so
   the rotated field's angle must be -L; plain reprojection gives 0.
2. Copernicus's own lat/lon version of ARC MFC TOPAZ against the native
   grid-relative vxo/vyo warped to that lat/lon grid, plain and rotated.
3. Round trip GLORYS 4326 -> 3031 -> 4326, plain both ways and rotated
   both ways: both come back, so a round trip cannot find the error.
4. GLORYS in EPSG:3031: share of the Antarctic Circumpolar Current's
   speed that runs east (clockwise about the pole on this map).
"""
import json
import numpy as np
from osgeo import gdal

import uvrot

gdal.UseExceptions()
OUT = {}


def warp(src, dst, crs, **kw):
    gdal.Warp(dst, src, dstSRS=crs, resampleAlg=kw.pop("r", "bilinear"),
              dstNodata=float("nan"), multithread=True, **kw)
    return read(dst)


def read(path):
    d = gdal.Open(path)
    return (d.GetRasterBand(1).ReadAsArray().astype("float64"),
            d.GetRasterBand(2).ReadAsArray().astype("float64"),
            d.GetGeoTransform(), d.GetProjection())


def write_like(path, like, u, v):
    d = gdal.GetDriverByName("GTiff").CreateCopy(path, gdal.Open(like))
    d.GetRasterBand(1).WriteArray(u.astype("float32"))
    d.GetRasterBand(2).WriteArray(v.astype("float32"))
    d = None


def angdiff(a, b):
    return (a - b + 180) % 360 - 180


def check_analytic():
    d = gdal.GetDriverByName("GTiff").Create("east_4326.tif", 720, 100, 2, gdal.GDT_Float32)
    d.SetGeoTransform((-180, 0.5, 0, -30, 0, -0.5))
    d.SetProjection(uvrot.srs("EPSG:4326").ExportToWkt())
    d.GetRasterBand(1).Fill(1.0)
    d.GetRasterBand(2).Fill(0.0)
    d = None
    u, v, gt, wkt = warp("east_4326.tif", "east_3031.tif", "EPSG:3031",
                         xRes=50000, yRes=50000, outputBounds=[-5e6, -5e6, 5e6, 5e6])
    m = ~np.isnan(u)
    X, Y = uvrot.target_centres(gt, u.shape[1], u.shape[0])
    L = np.degrees(np.arctan2(X, Y))
    plain = np.degrees(np.arctan2(v, u))
    ru, rv = uvrot.rotate_warped(u, v, gt, wkt, "EPSG:4326")
    rot = np.degrees(np.arctan2(rv, ru))
    OUT["analytic"] = dict(
        cells=int(m.sum()),
        plain_max_angle_error_deg=float(np.abs(angdiff(plain, -L))[m].max()),
        rotated_max_angle_error_deg=float(np.abs(angdiff(rot, -L))[m].max()),
        rotated_max_speed_change=float(np.abs(np.hypot(ru, rv) - 1)[m].max()))


def check_arctic():
    u0, v0, gt, wkt = read("arctic_latlon_uv.tif")
    ny, nx = u0.shape
    bounds = [gt[0], gt[3] + gt[5] * ny, gt[0] + gt[1] * nx, gt[3]]
    u, v, gt1, _ = warp("arctic_native_vxvy.tif", "arctic_plain_latlon.tif", "EPSG:4326",
                        width=nx, height=ny, outputBounds=bounds)
    assert np.allclose(gt1, gt)
    src = gdal.Open("arctic_native_vxvy.tif").GetProjection()
    ru, rv = uvrot.rotate_warped(u, v, gt, wkt, src, src_frame="grid")
    write_like("arctic_rotated_latlon.tif", "arctic_plain_latlon.tif", ru, rv)
    lat = gt[3] + gt[5] * (np.arange(ny) + 0.5)
    m = ~np.isnan(u0) & ~np.isnan(u) & (np.hypot(u0, v0) > 0.05)
    a0 = np.degrees(np.arctan2(v0, u0))
    res = {}
    for name, (a, b) in dict(plain=(u, v), rotated=(ru, rv)).items():
        d = np.hypot(a - u0, b - v0)[m]
        e = np.abs(angdiff(np.degrees(np.arctan2(b, a)), a0))[m]
        res[name] = dict(rms_vector_diff_ms=float(np.sqrt(np.mean(d ** 2))),
                         median_angle_diff_deg=float(np.median(e)),
                         p95_angle_diff_deg=float(np.percentile(e, 95)),
                         share_within_5deg=float(np.mean(e < 5)))
    res["cells"] = int(m.sum())
    res["speed_rms_ms"] = float(np.sqrt(np.mean((u0 ** 2 + v0 ** 2)[m])))
    OUT["arctic_vs_copernicus_latlon"] = res


def check_roundtrip():
    u0, v0, gt0, wkt0 = read("glorys_uv.tif")
    ny, nx = u0.shape
    b0 = [gt0[0], gt0[3] + gt0[5] * ny, gt0[0] + gt0[1] * nx, gt0[3]]
    u, v, gt, wkt = warp("glorys_uv.tif", "glorys_plain_3031.tif", "EPSG:3031",
                         xRes=10000, yRes=10000, outputBounds=[-6.5e6, -6.5e6, 6.5e6, 6.5e6])
    ru, rv = uvrot.rotate_warped(u, v, gt, wkt, "EPSG:4326")
    write_like("glorys_rotated_3031.tif", "glorys_plain_3031.tif", ru, rv)
    pu, pv, gtb, _ = warp("glorys_plain_3031.tif", "glorys_plain_back.tif", "EPSG:4326",
                          width=nx, height=ny, outputBounds=b0)
    qu, qv, _, _ = warp("glorys_rotated_3031.tif", "glorys_rotated_back.tif", "EPSG:4326",
                        width=nx, height=ny, outputBounds=b0)
    qu, qv = uvrot.rotate_warped(qu, qv, gtb, wkt0, wkt, src_frame="grid")
    m = ~np.isnan(u0) & ~np.isnan(pu) & ~np.isnan(qu)
    rms = lambda a, b: float(np.sqrt(np.mean((np.hypot(a - u0, b - v0)[m]) ** 2)))
    OUT["roundtrip_glorys"] = dict(plain_both_ways_rms_ms=rms(pu, pv),
                                   rotated_both_ways_rms_ms=rms(qu, qv),
                                   cells=int(m.sum()))
    # Eastward share in 3031: azimuthal unit vector for clockwise motion
    X, Y = uvrot.target_centres(gt, u.shape[1], u.shape[0])
    r = np.hypot(X, Y)
    ax, ay = Y / r, -X / r                      # east at longitude L: (cos L, -sin L)
    acc = ~np.isnan(u) & (r > 2.6e6) & (r < 5.0e6)   # roughly 65S to 45S
    def east_share(a, b):
        s = np.hypot(a, b)
        return float(np.sum((a * ax + b * ay)[acc]) / np.sum(s[acc]))
    OUT["acc_east_share_3031"] = dict(plain=east_share(u, v), rotated=east_share(ru, rv),
                                      eastward_component_share=float(
                                          np.sum(u[acc]) / np.sum(np.hypot(u, v)[acc])))


if __name__ == "__main__":
    check_analytic()
    check_arctic()
    check_roundtrip()
    print(json.dumps(OUT, indent=1))
    json.dump(OUT, open("checks.json", "w"), indent=1)
