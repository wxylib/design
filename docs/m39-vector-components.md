# m39: Vector components across a warp

Status: musing, 2026-12-22. Built alongside it: vector rotation in `wxy
warp` (wxylib/core), and gdal-uvwarp, a standalone GDAL plugin offered as
a discussion piece for GDAL's warper. Numbers and figures come from
`scripts/m39_vectors/` (one day of Copernicus Marine surface currents,
2025-01-15).

## 1. Summary

A vector field such as ocean currents or wind is stored as two scalar
arrays, `u` and `v`. Reprojecting it means moving each arrow to its new
place and also turning it to the new grid's axes. Data model decision
DM5 (doc 02) asks for `(u, v)` to be typed so that a warp can do the
right thing or refuse, and `Field.components` in wxy-domain holds the
slot, but nothing used it. This note works through the problem in a
GDAL context: what GDAL does today, what the turn is, how to check it
against real data from Copernicus Marine Zarr stores, and what a vector
aware warp could look like in wxy and in GDAL.

Findings:

- GDAL's warper (`gdal raster reproject`, `gdalwarp`, 3.12.4 checked)
  resamples `u` and `v` as unrelated scalars. Uniform eastward flow on
  lon/lat taken to EPSG:3031 comes out as `(1, 0)` at every cell: every
  arrow points at +x, though east there runs clockwise round the pole.
  The error is the local angle between the two frames, up to 180 degrees
  on a polar grid (figure 1).
- The fix is a turn at each target cell after the warp: the direction of
  the vector's image on the target map, with its length kept. For
  conformal source and target this is a pure rotation. The angle comes
  from finite differences of the CRS transform the warp already uses, so
  no projection formula is needed.
- Copernicus Marine gives a real oracle. ARC MFC TOPAZ is published both
  on its native polar stereographic grid, with grid-relative components,
  and on a lon/lat grid with east/north ones. Turning the native
  components while warping them to the lon/lat grid reproduces
  Copernicus's own product to a median 0.05 degrees (wxy) or 0.23
  degrees (GDAL warp plus the same turn). A plain warp is off by a
  median 57 degrees.
- What the two components mean is metadata no GDAL band carries. In the
  Copernicus stores the same variable names (`vxo`, `vyo`) are
  grid-relative in one dataset and east/north in the other; only the CF
  `standard_name` tells them apart.
- `wxy warp` now takes `--v-array`/`--v-source` and `--frame`, and
  matches an independent numpy reference to float32 rounding. The
  gdal-uvwarp plugin adds `gdal raster reproject-uv` and `gdal raster
  rotate-uv`, built on GDAL's own warp.

![Plain and rotated warp of GLORYS12 surface currents in the Drake Passage](img/m39-drake.png)

*Figure 1. GLORYS12 surface currents (Copernicus Marine ARCO Zarr) in
EPSG:3031, Drake Passage. Left: plain reprojection, arrows still in the
source's east/north axes. Right: turned to the target grid, arrows run
along the jets of the Antarctic Circumpolar Current shown by the speed
underneath.*

## 2. What GDAL and others do now

GDAL has no notion of a vector band. Nothing in `GDALWarpOptions` or its
warp options names one, and the check in section 5 shows the warper
leaving components unchanged. Users rotate before or after, by hand.

Elsewhere:

| tool | what it does |
| --- | --- |
| wgrib2 `-new_grid_winds earth\|grid` | regrids and sets the output wind orientation for the fields it recognises as vectors (UGRD/VGRD and others); notes that grid and earth relative differ on Lambert conformal, polar stereographic and rotated grids |
| cartopy `CRS.transform_vectors` | finite differences of the transform, keeps the vector's length; the method used here |
| ESMF 8.6+ vector regridding (ESMPy `vector_regrid` from 8.9) | regrids through 3D Cartesian components, more accurate near the poles |
| NCL, WRF/WPS `rotate_winds` | per-point rotation with a grid angle (`gridrot`, `COSALPHA`/`SINALPHA`) |
| GRIB2 | a resolution and component flag says whether u/v are earth or grid relative; which fields are vectors is still a convention |
| CF | standard names: `eastward_*`/`northward_*` versus `*_x_*`/`*_y_*` (`sea_water_x_velocity`), plus grid angle variables in model output |

## 3. Frames

Two frames cover nearly all data:

- **east-north**: `u` eastward, `v` northward, in physical units. Normal
  on lon/lat grids, and what CF's `eastward_sea_water_velocity` means.
- **grid**: `u` along the grid's +x axis, `v` along +y. Normal on
  projected model grids (polar stereographic ice and ocean models,
  Lambert conformal weather models), CF's `sea_water_x_velocity`.
  Meaningful as a physical vector only where the grid is conformal (the
  two axes perpendicular on the ground, at equal scale), which these
  grids are.

On a lon/lat grid the two are the same. A target's frame is its grid
axes, east-north when it is lon/lat.

The frame has to come from the data. In the Copernicus ARC MFC stores:

| dataset | variables | standard_name | grid |
| --- | --- | --- | --- |
| `..._P1D-m_202311--ext--originalGrid` | `vxo`, `vyo` | `sea_water_x_velocity` | polar stereographic, x/y in units of "100 km" |
| `..._P1D-m_202311` | `vxo`, `vyo` | `eastward_sea_water_velocity` | lon/lat, `regrid_method: bilinear` |

The native store's variables name a `grid_mapping` called `stereographic`
that the store does not hold. Its CRS is in the product's STAC record
(`+proj=stere +lon_0=-45 +lat_0=90 +k=1 +R=6378273`), which agrees with
the store's own 2D longitude and latitude to 8e-6 degrees. So a reader
that took the frame from the variable name would be wrong half the time,
and one that needed `grid_mapping` would not open the native grid at all.

## 4. The turn

Warp `u` and `v` as scalars onto the target grid, each still in its
source frame. Then at each target cell centre `p`:

1. transform `p` to the source (the warp has already done this);
2. step a small distance along each source frame axis (one metre for a
   projected source, 1e-5 degrees east and north for lon/lat) and
   transform the four stepped points to the target, giving the images of
   the source frame's two unit vectors on the target map; for a lon/lat
   source scale them to per metre (metres per radian east `N cos lat`,
   north `M`), for a lon/lat target write them in metres east and north;
3. with those images as the columns of `M`, replace `(u, v)` by
   `|(u, v)| * M(u, v) / |M(u, v)|`.

For conformal source and target, `M` is a rotation times a scale and the
result is the rotation by the local angle between the frames. For a
non-conformal target (Lambert azimuthal equal area, say), the arrow
still points along the motion on the target map and keeps its speed.

Order matters only near a pole. Resampling components in a fixed frame is
right where that frame turns little across a kernel's footprint. A
lon/lat source's east and north turn quickly within a cell or two of a
pole, so a target cell over the pole should instead resample 3D
Cartesian components (ESMF's method) and turn those. The data here stop
at 80S, and the Arctic case goes the other way (polar grid to lon/lat),
so neither needs it.

Cost: four transforms per target cell, once per target grid. The same
angles serve every time step and depth of a field, so in a streamed warp
of a 4D store the turn is a cheap pass per slice. GDAL's approximate
transformer idea applies too: the angle field is smooth, so it could be
interpolated between nodes.

![Angle a plain reprojection misses](img/m39-angle.png)

*Figure 2. The angle a plain reprojection gets wrong, east/north
components on lon/lat to EPSG:3031: minus the longitude, everywhere.*

## 5. Checks

| check | plain warp | turned |
| --- | --- | --- |
| Analytic: uniform east on EPSG:4326 to EPSG:3031, angle must be minus the longitude (38,500 cells) | max error 179.7 deg | max error 5.6e-9 deg, speed change 2e-16 |
| ARC MFC TOPAZ native `vxo, vyo` (grid) warped by GDAL to Copernicus's lon/lat grid, against Copernicus's lon/lat product (619,396 cells over 0.05 m/s) | median 56.6 deg, p95 166.7 deg, RMS diff 0.135 m/s, 2.4 % within 5 deg | median 0.23 deg, p95 1.59 deg, RMS diff 0.0028 m/s, 99.7 % within 5 deg |
| Same, warped by `wxy warp --frame grid` | | median 0.055 deg, max 5.6 deg, RMS diff 0.0007 m/s |
| `wxy warp --frame east-north` against the numpy reference applied to wxy's own plain warp (GLORYS12 to EPSG:3031, 1.15 M cells) | | max diff 1.2e-7 m/s, 3.2e-6 deg |
| gdal-uvwarp `reproject-uv` against the numpy reference applied to GDAL's plain warp (same) | | max diff 1.2e-7 m/s |
| Antarctic Circumpolar Current, 65S to 45S in EPSG:3031: share of the speed running east | 0.08 | 0.499 (the eastward component's share in the source: 0.499) |
| GLORYS12 4326 to 3031 and back, RMS diff from the original | 0.0303 m/s (plain both ways) | 0.0303 m/s (turned both ways) |

The Arctic rows show that Copernicus turns its components when it
regrids, and that the turn here agrees with theirs. What is left (0.05
to 0.23 degrees median) is resampling, not the turn: both apply the same
turn, and wxy's warp (rwarp kernels, following GDAL 3.14's per-chunk
scale rule) lands four times closer to Copernicus than GDAL 3.12.4's
warp of the same input. Why is not pinned down.

The last row is a warning about tests: a plain warp there and back
returns the original as well as a turned one does, because the two
errors cancel. Round trips cannot find a missing turn; a direction check
(analytic, or against a product that is known to be right) can.

![Arctic check against Copernicus's lon/lat product](img/m39-arctic.png)

*Figure 3. ARC MFC TOPAZ, native grid-relative components warped to
Copernicus's lon/lat grid, minus Copernicus's own lon/lat product, shown
on the native polar grid. Plain warp (left) is off by the grid's
convergence, which grows with longitude away from 45W; turned (middle)
agrees.*

![Southern Ocean overview](img/m39-southern.png)

*Figure 4. The whole Southern Ocean, plain and turned.*

## 6. In wxy

wxy-warp gains a `vectors` module: `VectorFrame` (`EastNorth`, `Grid`)
and `Rotation`, built from the source CRS, the frame and the target
`GridSpec` with the build's CRS engine (proj4rs or terrio-crs), applied
in place to warped slices of any signed or float type (packed integers
round, right when both components share a scale factor and have no
offset). `wxy warp` takes:

- `--v-array NAME` (second component in the same Zarr source) or
  `--v-source PATH` (in another source on the same grid, such as a
  second GeoTIFF), `--v-output NAME`;
- `--frame east-north|grid`;
- `--source-crs`, replacing what the source records: needed for the
  native Copernicus store and for GeoTIFFs with user-defined
  projections, and useful well beyond vectors.

Both components stream through one warp plan; the rotation is computed
once and applied to every slice. Refused, with a message: east/north
components on a projected source (needs the source's lon/lat; the
plugin does this), and grid-relative components on a curvilinear grid
(needs the grid's own angle variable, such as ROMS `angle`).

Not yet: reading the frame from CF `standard_name` (it would fill
`Field.components` and make `--frame` a check rather than an input),
staggered C-grid components (u and v at different points: a DM5
`Location` question before it is a warp question), the 3D Cartesian
path near poles, and the web viewers (an arrow or particle layer that
turns on the fly with the m31 planner's transform).

## 7. A GDAL plugin as a discussion piece

gdal-uvwarp is an out-of-tree plugin in the style of gdal-burn and
gdal-blockinfo. It declares two commands in GDAL's algorithm registry, so
`gdal raster`, Python's `gdal.Run` and R clients of GDAL algorithms reach
them with no binding:

```sh
gdal raster reproject-uv --frame east-north --dst-crs EPSG:3031 \
    --resolution 10000,10000 uv.tif uv_3031.tif
gdal raster rotate-uv --frame east-north --src-crs EPSG:4326 plain.tif uv_3031.tif
```

`reproject-uv` runs `GDALWarp()` on the two bands and then turns them;
`rotate-uv` turns components already on the target grid. Unlike wxy it
also takes east/north components on a projected source (through the
source's geographic CRS), and it uses each CRS's own ellipsoid for the
metres-per-degree step. Output bands carry `VECTOR_COMPONENT=u|v` and
`VECTOR_FRAME=grid|east-north`.

What it suggests for GDAL's warper:

1. **Band roles.** A way to say that two bands are the components of one
   vector, and in which frame: band metadata like the keys above, filled
   by the netCDF and Zarr drivers from CF `standard_name`, and by GRIB
   from its component flag.
2. **A warp option.** `-wo VECTOR_BANDS=1,2 -wo VECTOR_FRAME=grid`, with
   the turn done per target pixel inside the warp kernel's output step.
   The warper already transforms every target pixel to the source; two
   more transformed points per pixel, or per approximate-transformer
   node, give the angle.
3. **Pipeline steps.** `rotate-uv` fits best as a `gdal raster pipeline`
   step after `reproject`. GDAL 3.12's public headers have no pipeline
   step base class for a plugin to build on.

GDAL's policy on AI-written contributions (RFC 111) means the plugin is a
discussion piece, not an upstream patch; any GDAL change would be
written by a person.

## 8. Open questions

- Should wxy read the frame from `standard_name` and refuse when it is
  missing, or default to east-north on lon/lat sources and refuse
  elsewhere?
- How should GeoZarr output record the frame of written components: CF
  standard names on the two arrays, or a vector group attribute?
- Is the 3D Cartesian path worth building now (polar targets from
  lon/lat sources with cells over the pole), or only when a case needs
  it?
- Curvilinear model grids (ROMS, NEMO ORCA, MOM tripolar) publish grid
  angles in their own ways; which first?
