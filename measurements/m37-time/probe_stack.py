"""What cftime, xarray, Zarr and GDAL do with CF time. Writes stack.json.

Run with the conda-forge stack: python -I probe_stack.py <workdir>
"""
import json, os, sys, warnings
import numpy as np, pandas as pd, cftime, xarray as xr, zarr
from osgeo import gdal

gdal.UseExceptions()
wd = sys.argv[1]
os.makedirs(wd, exist_ok=True)
R = {"versions": {"cftime": cftime.__version__, "xarray": xr.__version__,
                  "zarr": zarr.__version__, "numpy": np.__version__,
                  "pandas": pd.__version__, "gdal": gdal.__version__}}

def attempt(f):
    try:
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            v = f()
        return {"ok": v, "warnings": [str(x.message)[:160] for x in w]}
    except Exception as e:  # noqa
        return {"error": f"{type(e).__name__}: {str(e)[:200]}"}

def iso(ds):
    return [str(x) for x in ds]

# 1. cftime: units that are not fixed multiples of a second
c = {}
c["days_2020-02-28_standard"] = attempt(lambda: iso(cftime.num2date([1], "days since 2020-02-28 23:10:00", "standard")))
c["days_2020-02-28_noleap"] = attempt(lambda: iso(cftime.num2date([1], "days since 2020-02-28 23:10:00", "noleap")))
c["months_360_day"] = attempt(lambda: iso(cftime.num2date([0, 1, 2, 13], "months since 2000-01-30", "360_day")))
c["months_standard"] = attempt(lambda: iso(cftime.num2date([0, 1, 2], "months since 2000-01-01", "standard")))
c["years_noleap"] = attempt(lambda: iso(cftime.num2date([0, 1], "years since 2000-01-01", "noleap")))
c["date2num_months_360"] = attempt(lambda: float(cftime.date2num(cftime.Datetime360Day(2001, 2, 30), "months since 2000-01-30", "360_day")))
c["utc_calendar"] = attempt(lambda: iso(cftime.num2date([0], "seconds since 2016-12-31 23:59:59", "utc")))
c["tai_calendar"] = attempt(lambda: iso(cftime.num2date([0], "seconds since 2000-01-01", "tai")))
c["none_calendar"] = attempt(lambda: iso(cftime.num2date([0, 1], "days since 0001-07-15", "none")))
c["explicit_calendar"] = attempt(lambda: iso(cftime.num2date([0], "days since 0001-01-01", "126 kyr B.P.")))
R["cftime"] = c

# 2. xarray decoding of on-disk CF encodings
def ds_with(units, cal, vals):
    t = xr.Variable("time", np.asarray(vals), {"units": units, "calendar": cal})
    return xr.Dataset({"x": ("time", np.arange(len(vals), dtype="f4"))}, coords={"time": t})

x = {}
def dec(units, cal, vals, **kw):
    d = xr.decode_cf(ds_with(units, cal, vals), **kw)
    t = d.time
    return {"dtype": str(t.dtype), "index": type(t.to_index()).__name__, "values": [str(v) for v in t.values[:3]]}
x["days_standard"] = attempt(lambda: dec("days since 1970-01-01", "standard", [0, 31, 59]))
x["days_noleap"] = attempt(lambda: dec("days since 1970-01-01", "noleap", [0, 31, 59]))
x["days_360_day"] = attempt(lambda: dec("days since 1970-01-01", "360_day", [0, 30, 60]))
x["months_standard"] = attempt(lambda: dec("months since 1970-01-01", "standard", [0, 1, 2]))
x["months_360_day"] = attempt(lambda: dec("months since 1970-01-01", "360_day", [0, 1, 2]))
x["years_standard"] = attempt(lambda: dec("years since 1970-01-01", "standard", [0, 1, 2]))
x["days_year_1500_standard"] = attempt(lambda: dec("days since 1500-01-01", "standard", [0, 1]))
x["days_utc"] = attempt(lambda: dec("seconds since 2016-12-31 23:59:59", "utc", [0, 1, 2]))
# encoding chosen when xarray writes datetime64 and cftime coordinates
def enc(t):
    d = xr.Dataset({"x": ("time", np.arange(len(t), dtype="f4"))}, coords={"time": t})
    e = xr.conventions.encode_dataset_coordinates(d)
    v = xr.conventions.cf_encoder(d.variables, d.attrs)[0]["time"]
    return {"dtype": str(v.dtype), "attrs": {k: str(a) for k, a in v.attrs.items()}, "values": v.values[:3].tolist()}
x["encode_monthly_datetime64"] = attempt(lambda: enc(pd.date_range("2000-01-01", periods=3, freq="MS")))
x["encode_daily_noleap"] = attempt(lambda: enc(xr.date_range("2000-01-01", periods=3, freq="D", calendar="noleap", use_cftime=True)))
x["encode_monthly_360"] = attempt(lambda: enc(xr.date_range("2000-01-01", periods=3, freq="MS", calendar="360_day", use_cftime=True)))
R["xarray"] = x

# 3. Zarr v3 store written by xarray, and the numpy.datetime64 data type
z = {}
monthly = xr.Dataset({"x": ("time", np.arange(3, dtype="f4"))},
                     coords={"time": pd.date_range("2000-01-01", periods=3, freq="MS")})
p1 = os.path.join(wd, "monthly_xarray.zarr")
monthly.to_zarr(p1, mode="w", zarr_format=3, consolidated=False)
zj = json.load(open(os.path.join(p1, "time", "zarr.json")))
z["xarray_written_time"] = {"data_type": zj["data_type"], "attributes": zj.get("attributes")}
p2 = os.path.join(wd, "datetime64_native.zarr")
def native():
    g = zarr.open_group(p2, mode="w", zarr_format=3)
    a = g.create_array("time", shape=(3,), dtype="datetime64[D]", dimension_names=["time"])
    a[:] = np.array(["2000-01-01", "2000-02-01", "2000-03-01"], dtype="datetime64[D]")
    with open(os.path.join(p2, "time", "zarr.json")) as f:
        return json.load(f)["data_type"]
z["zarr_python_datetime64_data_type"] = attempt(native)
def xr_native():
    d = xr.open_zarr(p2, consolidated=False, zarr_format=3)
    return {"dtype": str(d.time.dtype), "values": [str(v) for v in d.time.values], "attrs": dict(d.time.attrs)}
z["xarray_reads_native_datetime64"] = attempt(xr_native)
R["zarr"] = z

# 4. GDAL: netCDF noleap file, multidim and classic views; Zarr stores
g = {}
nc = os.path.join(wd, "noleap.nc")
d = xr.Dataset({"x": (("time", "y", "xx"), np.zeros((3, 2, 2), "f4"))},
               coords={"time": xr.Variable("time", np.array([0, 31, 59], "i4"),
                                           {"units": "days since 2000-01-01", "calendar": "noleap"}),
                       "y": [0.5, 1.5], "xx": [0.5, 1.5]})
d2 = xr.decode_cf(d)
d2.to_netcdf(nc, engine="netcdf4", encoding={"time": {"units": "days since 2000-01-01", "calendar": "noleap", "dtype": "i4"}})
md = gdal.OpenEx(nc, gdal.OF_MULTIDIM_RASTER)
rg = md.GetRootGroup()
tv = rg.OpenMDArray("time")
g["mdim_time"] = {"unit": tv.GetUnit(), "dim_type": rg.GetDimensions()[[x.GetName() for x in rg.GetDimensions()].index("time")].GetType(),
                  "calendar_attr": tv.GetAttribute("calendar").Read() if tv.GetAttribute("calendar") else None,
                  "values": list(tv.ReadAsArray())}
def subset(spec):
    out = os.path.join(wd, "sub.nc")
    ds = gdal.MultiDimTranslate(out, nc, format="netCDF", arraySpecs=["x"], subsetSpecs=[spec])
    r = ds.GetRootGroup().OpenMDArray("time").ReadAsArray().tolist()
    ds = None
    return r
g["subset_numeric_31_59"] = attempt(lambda: subset("time(31,59)"))
g["subset_iso_2000-02-01"] = attempt(lambda: subset('time("2000-02-01")'))
cl = gdal.Open(nc)
md_items = cl.GetMetadata()
g["classic_metadata"] = {k: v for k, v in md_items.items() if "time" in k.lower()}
g["classic_band1"] = {k: v for k, v in cl.GetRasterBand(1).GetMetadata().items() if "time" in k.lower()}
def zopen(p):
    ds = gdal.OpenEx(p, gdal.OF_MULTIDIM_RASTER)
    t = ds.GetRootGroup().OpenMDArray("time")
    dims = ds.GetRootGroup().GetDimensions()
    typ = {x.GetName(): x.GetType() for x in dims}.get("time")
    si = t.GetStructuralInfo() if hasattr(t, "GetStructuralInfo") else None
    return {"dtype": gdal.GetDataTypeName(t.GetDataType().GetNumericDataType()),
            "unit": t.GetUnit(), "dim_type": typ, "structural_info": si,
            "values": [int(v) for v in t.ReadAsArray()]}
g["zarr_xarray_written"] = attempt(lambda: zopen(p1))
g["zarr_native_datetime64"] = attempt(lambda: zopen(p2))
R["gdal"] = g

json.dump(R, sys.stdout, indent=1, default=str)
print()
