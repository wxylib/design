"""Synthetic full L3 bin file: N rows, every bin present, weights 1,
product 'dens' with sum = smooth field of the bin centre."""
import sys, h5py, numpy as np
N = int(sys.argv[2])
lat = (np.arange(N) + 0.5) * 180 / N - 90
num = np.trunc(2 * N * np.cos(np.radians(lat)) + 0.5).astype("u4")
base = np.concatenate([[1], 1 + np.cumsum(num)[:-1]]).astype("u4")
bins = np.concatenate([base[r] + np.arange(num[r], dtype="u4") for r in range(N)])
row = np.searchsorted(base, bins, "right") - 1
k = bins - base[row]
lon = -180 + 360 * (k + 0.5) / num[row]
bl = np.zeros(len(bins), [("bin_num", "<u4"), ("nobs", "<i2"), ("nscenes", "<i2"),
                          ("weights", "<f4"), ("time_rec", "<f4")])
bl["bin_num"] = bins; bl["nobs"] = 1; bl["nscenes"] = 1; bl["weights"] = 1
ix = np.zeros(N, [("start_num", "<u4"), ("begin", "<u4"), ("extent", "<u4"), ("max", "<u4")])
ix["start_num"], ix["begin"], ix["extent"], ix["max"] = base, base, num, num
f = 2 + np.sin(np.radians(3 * lon)) * np.cos(np.radians(2 * lat[row]))
with h5py.File(sys.argv[1], "w") as h:
    g = h.create_group("level-3_binned_data")
    g.create_dataset("BinList", data=bl); g.create_dataset("BinIndex", data=ix)
    d = np.zeros(len(bins), [("sum", "<f4"), ("sum_squared", "<f4")])
    d["sum"] = f; d["sum_squared"] = f * f
    g.create_dataset("dens", data=d)
print(len(bins), "bins; total", float(d["sum"].astype("f8").sum()))
