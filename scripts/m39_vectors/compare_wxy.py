"""wxy warp --v-source --frame against the Python reference (uvrot.py)."""
import json, sys
import numpy as np, zarr
import uvrot
from checks import read, angdiff

def z(path, name):
    a = np.squeeze(zarr.open_array(f"{path}/{name}", mode="r")[:]).astype("float64")
    return a

def stats(a, b, ref_u, ref_v):
    m = ~np.isnan(a) & ~np.isnan(ref_u) & (np.hypot(ref_u, ref_v) > 0.05)
    d = np.hypot(a - ref_u, b - ref_v)[m]
    e = np.abs(angdiff(np.degrees(np.arctan2(b, a)), np.degrees(np.arctan2(ref_v, ref_u))))[m]
    return dict(cells=int(m.sum()), max_vector_diff=float(d.max()),
                rms_vector_diff=float(np.sqrt(np.mean(d ** 2))),
                max_angle_diff_deg=float(e.max()), median_angle_diff_deg=float(np.median(e)))

out = {}
gt = (-6.5e6, 10000.0, 0.0, 6.5e6, 0.0, -10000.0)
u, v = z("so.zarr", "u"), z("so.zarr", "v")
pu, pv = z("so_plain.zarr", "u"), z("so_plain.zarr", "v")
ru, rv = uvrot.rotate_warped(pu, pv, gt, "EPSG:3031", "EPSG:4326")
out["southern_rotation_only"] = stats(u, v, ru, rv)
gu, gv, ggt, _ = read("glorys_rotated_3031.tif")
assert np.allclose(ggt, gt)
out["southern_vs_gdal_warp_plus_reference"] = stats(u, v, gu, gv)

au, av = z("arctic.zarr", "u"), z("arctic.zarr", "v")
cu, cv, cgt, _ = read("arctic_latlon_uv.tif")
out["arctic_vs_copernicus_latlon"] = stats(au, av, cu, cv)
pu, pv, _, _ = read("arctic_rotated_latlon.tif")
out["arctic_vs_gdal_warp_plus_reference"] = stats(au, av, pu, pv)
print(json.dumps(out, indent=1))
json.dump(out, open("compare_wxy.json", "w"), indent=1)
