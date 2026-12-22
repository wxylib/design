"""gdal raster reproject-uv (the plugin) against the Python reference on
the same GDAL warp, and against Copernicus's lat/lon product."""
import json
import numpy as np
from checks import read, angdiff

def stats(a, b, ref_u, ref_v):
    m = ~np.isnan(a) & ~np.isnan(ref_u) & (np.hypot(ref_u, ref_v) > 0.05)
    d = np.hypot(a - ref_u, b - ref_v)[m]
    e = np.abs(angdiff(np.degrees(np.arctan2(b, a)), np.degrees(np.arctan2(ref_v, ref_u))))[m]
    return dict(cells=int(m.sum()), max_vector_diff=float(d.max()),
                rms_vector_diff=float(np.sqrt(np.mean(d ** 2))),
                max_angle_diff_deg=float(e.max()), median_angle_diff_deg=float(np.median(e)))

out = {}
a = read("plug_3031.tif"); b = read("glorys_rotated_3031.tif")
out["southern_vs_reference"] = stats(a[0], a[1], b[0], b[1])
a = read("plug_arctic.tif"); b = read("arctic_rotated_latlon.tif"); c = read("arctic_latlon_uv.tif")
out["arctic_vs_reference"] = stats(a[0], a[1], b[0], b[1])
out["arctic_vs_copernicus_latlon"] = stats(a[0], a[1], c[0], c[1])
print(json.dumps(out, indent=1))
json.dump(out, open("compare_plugin.json", "w"), indent=1)
