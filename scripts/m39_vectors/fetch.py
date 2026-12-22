"""Fetch one day of surface currents from Copernicus Marine ARCO Zarr stores.

Writes three two-band GeoTIFFs (band 1 = first component, band 2 = second):

- glorys_uv.tif: GLORYS12 uo, vo (eastward, northward), EPSG:4326, 80S-30S.
- arctic_native_vxvy.tif: ARC MFC TOPAZ vxo, vyo on the model's own polar
  stereographic grid. Components are along the grid's x and y axes
  (standard_name sea_water_x_velocity / sea_water_y_velocity).
- arctic_latlon_uv.tif: the same day from Copernicus's lat/lon version of
  that product, where the same variable names carry eastward/northward
  components (standard_name eastward_sea_water_velocity, regrid_method
  bilinear).

Reads with osgeo.gdal multidim on ZARR:"/vsicurl/...".
"""
import sys
from datetime import datetime, timezone

import numpy as np
from osgeo import gdal, osr

gdal.UseExceptions()
gdal.SetConfigOption("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
gdal.SetConfigOption("CPL_LOG", "/dev/null")
gdal.PushErrorHandler("CPLQuietErrorHandler")

ARCO = "https://s3.waw3-1.cloudferro.com"
GLORYS = (f"{ARCO}/mdl-arco-time-025/arco/GLOBAL_MULTIYEAR_PHY_001_030/"
          "cmems_mod_glo_phy_my_0.083deg_P1D-m_202311/timeChunked.zarr")
ARC = f"{ARCO}/mdl-arco-time-008/arco/ARCTIC_ANALYSISFORECAST_PHY_002_001/"
ARC_NATIVE = ARC + "cmems_mod_arc_phy_anfc_6km_detided_P1D-m_202311--ext--originalGrid/timeChunked.zarr"
ARC_LATLON = ARC + "cmems_mod_arc_phy_anfc_6km_detided_P1D-m_202311/timeChunked.zarr"
# The native store's variables name a grid_mapping "stereographic" that the
# store does not hold; the CRS is the one in the product's STAC record.
ARC_CRS = "+proj=stere +lon_0=-45 +lat_0=90 +k=1 +R=6378273 +no_defs"

DAY = datetime(2025, 1, 15, tzinfo=timezone.utc)


def root(url):
    ds = gdal.OpenEx(f'ZARR:"/vsicurl/{url}"', gdal.OF_MULTIDIM_RASTER)
    return ds, ds.GetRootGroup()


def tindex(rg, seconds_per_unit, epoch):
    t = rg.OpenMDArray("time").ReadAsArray()
    want = (DAY - epoch).total_seconds() / seconds_per_unit
    i = int(np.argmin(np.abs(t - want)))
    assert abs(t[i] - want) < 1e-6, (t[i], want)
    return i


def read(rg, name, start, count):
    a = rg.OpenMDArray(name)
    v = a.ReadAsArray(array_start_idx=start, count=count).astype("float64")
    nd = a.GetNoDataValueAsDouble()
    if nd is not None:
        v[v == nd] = np.nan
    v *= a.GetScale() or 1.0
    v += a.GetOffset() or 0.0
    return np.squeeze(v)


def write(path, u, v, gt, wkt, names):
    d = gdal.GetDriverByName("GTiff").Create(
        path, u.shape[1], u.shape[0], 2, gdal.GDT_Float32,
        ["COMPRESS=DEFLATE", "PREDICTOR=3", "TILED=YES"])
    d.SetGeoTransform(gt)
    d.SetProjection(wkt)
    for b, (arr, nm) in enumerate(zip((u, v), names), start=1):
        band = d.GetRasterBand(b)
        band.SetNoDataValue(float("nan"))
        band.SetDescription(nm)
        band.WriteArray(arr.astype("float32"))
    d.SetMetadataItem("TIME", DAY.strftime("%Y-%m-%d"))
    d = None
    print("wrote", path, u.shape)


def wkt_of(defn):
    s = osr.SpatialReference()
    s.SetFromUserInput(defn)
    return s.ExportToWkt()


def glorys():
    _, rg = root(GLORYS)
    it = tindex(rg, 3600.0, datetime(1950, 1, 1, tzinfo=timezone.utc))
    lat = rg.OpenMDArray("latitude").ReadAsArray()
    lon = rg.OpenMDArray("longitude").ReadAsArray()
    ny = int(np.searchsorted(lat, -30.0 + 1e-6))      # rows 80S..30S
    start, count = [it, 49, 0, 0], [1, 1, ny, lon.size]  # elevation 49 = 0.49 m
    u = read(rg, "uo", start, count)[::-1]
    v = read(rg, "vo", start, count)[::-1]
    d = 1.0 / 12.0
    gt = (lon[0] - d / 2, d, 0.0, lat[ny - 1] + d / 2, 0.0, -d)
    write("glorys_uv.tif", u, v, gt, wkt_of("EPSG:4326"), ("uo", "vo"))


def arctic():
    _, rg = root(ARC_NATIVE)
    it = tindex(rg, 1.0, datetime(1970, 1, 1, tzinfo=timezone.utc))
    x = rg.OpenMDArray("x").ReadAsArray().astype("float64") * 1e5   # "100 km"
    y = rg.OpenMDArray("y").ReadAsArray().astype("float64") * 1e5
    nz = rg.OpenMDArray("elevation").GetDimensions()[0].GetSize()
    start, count = [it, nz - 1, 0, 0], [1, 1, y.size, x.size]
    vx = read(rg, "vxo", start, count)
    vy = read(rg, "vyo", start, count)
    lon = rg.OpenMDArray("longitude").ReadAsArray().astype("float64")
    lat = rg.OpenMDArray("latitude").ReadAsArray().astype("float64")
    # Check the STAC CRS against the store's own longitude/latitude.
    s = osr.SpatialReference(); s.SetFromUserInput(ARC_CRS)
    g = s.CloneGeogCS()
    for o in (s, g):
        o.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    ct = osr.CoordinateTransformation(s, g)
    xx, yy = np.meshgrid(x, y)
    pts = np.array(ct.TransformPoints(np.c_[xx.ravel(), yy.ravel()]))
    dlon = (pts[:, 0] - lon.ravel() + 180) % 360 - 180
    dlat = pts[:, 1] - lat.ravel()
    print("arctic CRS check: max |dlon| %.2e deg, max |dlat| %.2e deg"
          % (np.abs(dlon).max(), np.abs(dlat).max()))
    dx = x[1] - x[0]
    dy = y[1] - y[0]
    assert dy > 0
    gt = (x[0] - dx / 2, dx, 0.0, y[-1] + dy / 2, 0.0, -dy)
    write("arctic_native_vxvy.tif", vx[::-1], vy[::-1], gt, wkt_of(ARC_CRS), ("vxo", "vyo"))
    np.savez_compressed("arctic_native_lonlat.npz", lon=lon[::-1], lat=lat[::-1])

    _, rg = root(ARC_LATLON)
    it = tindex(rg, 1.0, datetime(1970, 1, 1, tzinfo=timezone.utc))
    la = rg.OpenMDArray("latitude").ReadAsArray()
    lo = rg.OpenMDArray("longitude").ReadAsArray()
    nz = rg.OpenMDArray("elevation").GetDimensions()[0].GetSize()
    start, count = [it, nz - 1, 0, 0], [1, 1, la.size, lo.size]
    u = read(rg, "vxo", start, count)
    v = read(rg, "vyo", start, count)
    print("arctic latlon lat %.4f..%.4f (%d), lon %.4f..%.4f (%d)"
          % (la[0], la[-1], la.size, lo[0], lo[-1], lo.size))
    dla, dlo = la[1] - la[0], lo[1] - lo[0]
    if dla > 0:
        u, v = u[::-1], v[::-1]
    gt = (lo[0] - dlo / 2, dlo, 0.0, la.max() + abs(dla) / 2, 0.0, -abs(dla))
    write("arctic_latlon_uv.tif", u, v, gt, wkt_of("EPSG:4326"), ("vxo", "vyo"))


if __name__ == "__main__":
    which = sys.argv[1:] or ["glorys", "arctic"]
    for w in which:
        globals()[w]()
