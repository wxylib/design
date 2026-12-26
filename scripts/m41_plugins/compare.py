import sys, numpy as np, pyarrow.parquet as pq
class T:
    def __init__(s,t): s.__dict__.update({c: t.column(c).to_numpy() for c in t.column_names})
    def __getitem__(s,k): return getattr(s,k)
def rd(p): return T(pq.read_table(p))
from osgeo import gdal, ogr
gdal.UseExceptions()
w = sys.argv[1]
nx, ny, res = 1440, 720, 0.25
# bin areas (planar degrees) and sums, by burn id -> fid
ds = ogr.Open(f"{w}/poly.gpkg"); lyr = ds.GetLayer(0)
fid, area, val = [], [], []
for f in lyr:
    fid.append(f.GetFID()); g = f.GetGeometryRef(); area.append(g.GetArea()); val.append(f.GetField("dens_sum"))
fid = np.array(fid); area = np.array(area); val = np.array(val)
feat = rd(f"{w}/bins.burn/features.parquet")
order = np.argsort(fid); pos = order[np.searchsorted(fid[order], feat["fid"])]
A = np.empty(len(feat["id"])); V = np.empty(len(feat["id"])); A[feat["id"]] = area[pos]; V[feat["id"]] = val[pos]
cell = res * res
out = np.zeros((ny, nx))
runs = rd(f"{w}/bins.burn/runs.parquet")
for r, c0, c1, i in zip(runs.row, runs.col_start, runs.col_end, runs.id):
    out[r, c0:c1] += V[i] * cell / A[i]
e = rd(f"{w}/bins.burn/edges.parquet")
np.add.at(out, (e.row, e.col), V[e.id] * e.fraction * cell / A[e.id])
pts = gdal.Open(f"{w}/pts.tif").ReadAsArray()
rv = gdal.Open(f"{w}/field.L3b.nc")
names = [rv.GetRasterBand(b).GetDescription() for b in range(1, rv.RasterCount + 1)]
b = names.index("dens_sum") + 1
view = rv.GetRasterBand(b).ReadAsArray().astype("f8")
tot = V.sum()
print("bands", names)
print(f"bin total          {tot:.4f}")
print(f"points -add total  {pts.sum():.4f}  empty cells {np.mean(pts == 0):.1%}  max cell {pts.max():.3f}")
print(f"raster view total  {np.nansum(view):.4f}  ratio {np.nansum(view)/tot:.3f}")
print(f"burn total         {out.sum():.4f}  rel err {abs(out.sum()-tot)/tot:.1e}  empty cells {np.mean(out == 0):.1%}")
# replication of the raster view per row: pixels per bin
N = 180; lat = (np.arange(N) + .5) * 180 / N - 90
num = np.trunc(2 * N * np.cos(np.radians(lat)) + .5)
print("pixels per bin: equator", 2 * N / num[N // 2], " 60S", round(2 * N / num[np.argmin(abs(lat + 60.5))], 2), " pole row", 2 * N / num[0])
# each cell holds its share of its bins' totals: scaled back by bin area it should give the field
y = 90 - (np.arange(ny) + .5) * res; x = -180 + (np.arange(nx) + .5) * res
X, Y = np.meshgrid(x, y)
r = np.floor((Y + 90) * N / 180).astype(int); nb = num[r]
k = np.floor((X + 180) * nb / 360); bx = -180 + 360 * (k + .5) / nb; by = lat[r]
f = 2 + np.sin(np.radians(3 * bx)) * np.cos(np.radians(2 * by))
rec = out / cell * (360 / nb)
# cells split between two bins mix both values; count cells inside one bin
one = (np.abs(rec - f) < 1e-4)
print(f"burn cells reproducing their bin value exactly: {one.mean():.1%}; rest straddle a bin edge")
