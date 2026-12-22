"""Reference rotation of vector components between frames, with osgeo.osr.

A vector field (u, v) is stored as two scalar arrays whose meaning depends
on a frame:

- "east-north": u eastward, v northward, in physical units (m/s). Usual for
  data on lat/lon grids (CF eastward_/northward_sea_water_velocity).
- "grid": u along the grid's +x axis, v along its +y axis (CF
  sea_water_x_velocity / sea_water_y_velocity), for a conformal projected
  grid, where the two axes are perpendicular on the ground.

To reproject such a field, warp u and v as scalars onto the target grid
(each is a component in a frame that varies smoothly), then at each target
cell centre turn the source-frame components into target-frame ones:

1. source "grid" -> east/north: rotation by the source grid's convergence
   at that place (the angle between grid north and true north);
2. east/north -> target "grid": the direction of the vector's image on the
   target map, from the target projection's Jacobian, keeping the vector's
   length. For a conformal target this is a pure rotation; for others it
   keeps the arrow pointing along the motion on the map.

The Jacobians come from finite differences of the coordinate operation
(as cartopy's CRS.transform_vectors does), so any CRS PROJ knows works.
"""
import numpy as np
from osgeo import osr

osr.UseExceptions()

FRAMES = ("east-north", "grid")


def srs(defn):
    s = osr.SpatialReference()
    s.SetFromUserInput(defn)
    s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return s


def _geog(s):
    g = s.CloneGeogCS()
    g.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return g


def _tx(ct, x, y):
    p = np.array(ct.TransformPoints(np.c_[np.ravel(x), np.ravel(y)]))
    return p[:, 0].reshape(np.shape(x)), p[:, 1].reshape(np.shape(x))


def radii(s):
    """Meridional (M) and prime-vertical (N) radii of curvature, as functions
    of latitude in degrees, for the ellipsoid of s."""
    a = s.GetSemiMajor()
    invf = s.GetInvFlattening()
    e2 = 0.0 if invf == 0 else (2 - 1 / invf) / invf
    def M(lat):
        sl = np.sin(np.radians(lat))
        return a * (1 - e2) / (1 - e2 * sl * sl) ** 1.5
    def N(lat):
        sl = np.sin(np.radians(lat))
        return a / np.sqrt(1 - e2 * sl * sl)
    return M, N


def en_jacobian(s, lon, lat, h=1e-4):
    """Map derivatives of projected CRS s per metre east and per metre north
    at (lon, lat) degrees: returns (ex, ey, nx, ny), arrays like lon.

    Central differences of h degrees, one-sided near the poles; geographic s
    gives map units of degrees."""
    g = _geog(s)
    fwd = osr.CoordinateTransformation(g, s)
    M, N = radii(s)
    lat = np.clip(lat, -90 + 2 * h, 90 - 2 * h)
    x0, y0 = _tx(fwd, lon - h, lat)
    x1, y1 = _tx(fwd, lon + h, lat)
    ke = 1.0 / (np.radians(2 * h) * N(lat) * np.cos(np.radians(lat)))
    ex, ey = (x1 - x0) * ke, (y1 - y0) * ke
    x0, y0 = _tx(fwd, lon, lat - h)
    x1, y1 = _tx(fwd, lon, lat + h)
    kn = 1.0 / (np.radians(2 * h) * M(lat))
    nx, ny = (x1 - x0) * kn, (y1 - y0) * kn
    if s.IsGeographic():
        # longitude wraps: keep the short way round
        ex = np.where(np.abs(ex) > 180 * ke, ex - np.sign(ex) * 360 * ke, ex)
    return ex, ey, nx, ny


def grid_to_en(s, lon, lat, u, v):
    """Grid-relative components of conformal projected CRS s at (lon, lat)
    to east/north. Also returns the conformality defect (0 for conformal):
    max of |1 - |n|/|e|| and |cos(angle between e and n)|."""
    ex, ey, nx, ny = en_jacobian(s, lon, lat)
    ln = np.hypot(nx, ny)
    le = np.hypot(ex, ey)
    defect = np.maximum(np.abs(1 - ln / le), np.abs(ex * nx + ey * ny) / (le * ln))
    # unit ground directions of east and north, written in grid axes
    eux, euy = ex / le, ey / le
    nux, nuy = nx / ln, ny / ln
    ue = u * eux + v * euy
    vn = u * nux + v * nuy
    return ue, vn, defect


def en_to_grid(s, lon, lat, ue, vn):
    """East/north components to the axes of projected CRS s, as the direction
    of the vector's image on the map, with the vector's length kept."""
    ex, ey, nx, ny = en_jacobian(s, lon, lat)
    wx = ue * ex + vn * nx
    wy = ue * ey + vn * ny
    speed = np.hypot(ue, vn)
    w = np.hypot(wx, wy)
    with np.errstate(invalid="ignore", divide="ignore"):
        k = np.where(w > 0, speed / w, 0.0)
    return wx * k, wy * k


def target_centres(gt, nx, ny):
    x = gt[0] + gt[1] * (np.arange(nx) + 0.5)
    y = gt[3] + gt[5] * (np.arange(ny) + 0.5)
    return np.meshgrid(x, y)


def rotate_warped(u, v, gt, dst_crs, src_crs, src_frame="east-north",
                  dst_frame=None):
    """Rotate components already resampled onto a target grid (gt, dst_crs)
    from src_frame (of src_crs) to dst_frame (of dst_crs). dst_frame
    defaults to east-north for a geographic target, grid otherwise."""
    t = srs(dst_crs)
    if dst_frame is None:
        dst_frame = "east-north" if t.IsGeographic() else "grid"
    X, Y = target_centres(gt, u.shape[1], u.shape[0])
    lon, lat = _tx(osr.CoordinateTransformation(t, _geog(t)), X, Y)
    if src_frame == "grid":
        s = srs(src_crs)
        if s.IsGeographic():
            ue, vn = u, v
        else:
            # lon/lat of t's datum, then the same place in s's geographic CRS
            sl, sp = _tx(osr.CoordinateTransformation(_geog(t), _geog(s)), lon, lat)
            ue, vn, _ = grid_to_en(s, sl, sp, u, v)
    else:
        ue, vn = u, v
    if dst_frame == "grid" and not t.IsGeographic():
        return en_to_grid(t, lon, lat, ue, vn)
    return ue, vn


def angle_field(gt, nx, ny, dst_crs, src_crs, src_frame="east-north"):
    """Angle (degrees, anticlockwise) by which a unit source-frame +u vector
    turns on the target grid: 0 where plain warping is already right."""
    one = np.ones((ny, nx))
    a, b = rotate_warped(one, 0 * one, gt, dst_crs, src_crs, src_frame)
    return np.degrees(np.arctan2(b, a))
