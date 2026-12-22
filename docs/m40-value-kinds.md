# m40: Value kinds, the turn step and 3D currents

Status: musing, 2026-12-22. Follows m39 (vector components across a
warp). No library code yet: this note decides where things go first.
Checks come from `scripts/m40_value_kinds/` (two small Rust programs
against rwarp at 62e11dd, and the OPeNDAP queries behind sec 6).

## 1. Summary

m39 built the turn for `(u, v)` in wxy. That raises two placement
questions. Does the geometry of vectors belong in rwarp, the warp kernel
crate, or downstream in wxy? And with Bluelink's ocean reanalysis
(BRAN2023) publishing `u`, `v` and `w`, where do the 3D parts go without
stretching rwarp past its scope: a no-I/O 2D warper that knows
transformers and pixels, not what the bands mean.

The answer splits by what each part needs to know:

| Part | Needs to know | Home |
| --- | --- | --- |
| Turn a pair at each target cell | the transformer, and whether the pair is on pixel axes or east/north | rwarp |
| Keep a pair valid together | which bands go together | rwarp (exists: `BandNodata::AnyBand`) |
| Pole-safe vectors (3D Cartesian) | the source cells' lon/lat | rwarp |
| Directions in degrees, totals per cell | the value kind | rwarp (thin wrappers) |
| Which bands form a pair; their frame | CF names, store metadata | wxy |
| Staggering (B- and C-grid), colocation | each array's own coordinates | wxy |
| Changing vertical levels | layer edges, column by column | a separate column module |
| Sections, globe scenes, transports | the use | wxy, web pages, or the model's own grid |

rwarp stays 2D. A map projection moves and turns things horizontally and
leaves up as up, so `w` goes through a warp as an ordinary scalar, level
by level. The only 3D step inside rwarp is the pole case, and there the
third axis is a device for resampling horizontal vectors, not `w`.

Findings:

- rwarp already has the turn. `Transformer::jacobian` is defined, its
  docs name currents and wind, and nothing calls it; wxy's `Rotation`
  does its own finite differences through the CRS pair. Inverting the
  target-to-source pixel Jacobian at each target cell gives the image of
  the source axes on the target, and reproduces the closed-form turn
  (lon/lat to EPSG:3031) to 1.5e-6 degrees over 383 cells, with no CRS
  knowledge in the turn itself (sec 4).
- Joint validity needs `BandNodata::AnyBand`, rwarp's own mode, not
  GDAL's `UNIFIED_SRC_NODATA=YES`. Under `Unified`, a cell with `u` and
  no `v` resamples `v` with its nodata value mixed in (-2499 from
  -9999 and three ones) or NaN. `Partial` keeps both bands but from
  different supports, and nearest leaves half a vector. wxy warps each
  component as its own one-band warp and skips the turn where either is
  missing, which leaves an unturned `u` beside a missing `v` (sec 4.3).
- In BRAN2023, `u` and `v` share the U points (the north-east corners of
  the tracer cells, MOM5's B-grid), at the tracer cells' mid depths. `w`
  sits at the tracer points horizontally, on the bottom face of each
  tracer cell vertically. So the pair needs no colocation before the
  turn, while a 3D vector needs `u`, `v` averaged to the tracer columns
  and `w` averaged to cell centres (sec 6).
- BRAN names its components `sea_water_x_velocity` and
  `sea_water_y_velocity` (grid-relative), but the grid is regular
  lon/lat and the published grid angle `angle_C` is zero. A reader that
  trusts the standard name alone would ask for an angle variable it does
  not need; one that guesses east/north from the variable name would be
  right here and wrong for the Copernicus Arctic store in m39.
- BRAN's `w` is the dia-surface velocity through z* surfaces, packed to
  two significant digits, and diagnosed by the model from the divergence
  of the horizontal transport. Warping `u`, `v` and `w` separately breaks
  that balance. Warped currents are for display and comparison;
  transports and particle tracks belong on the model grid (sec 7).

## 2. What exists now

**rwarp** (0.5.1, main 62e11dd):

- `Transformer::jacobian(dst_to_src, x, y)`: a 2x2 matrix of the pixel
  transform at a point, central differences by default, overridable with
  an analytic form. Not called anywhere in the crate. The crate docs
  (lib.rs) sketch a future `warp_vector()` that would call it.
- `BandNodata` with four rules: `Partial` (GDAL's default), `Unified`
  (`UNIFIED_SRC_NODATA=YES`), `PerBand` (`NO`), and `AnyBand` (a source
  pixel is nodata if any band is; rwarp's own).
- `crs_pair` and `is_geographic_degrees` in `rwarp::crs`, and
  `GenImgProjTransformer` records whether each side is geographic.
- Geolocation and mesh transformers for curvilinear and unstructured
  sources, all behind the same `Transformer` trait.

**wxy** (core main be5f9e5, m39):

- `wxy_warp::vectors::Rotation`: per target cell, steps along the source
  frame's axes through the CRS pair, scales lon/lat steps to metres, and
  applies `|(u, v)| * M(u, v) / |M(u, v)|`.
- `wxy warp --v-array/--v-source --frame`: warps `u` and `v` as two
  separate one-band warps through one plan, then turns each slice.
- Refuses east/north components on a projected source and grid-relative
  components on a curvilinear source.

So the geometry is in the wrong layer and duplicated, and both refusals
are things rwarp can already answer (sec 4.4).

## 3. Value kinds

The kernels in rwarp (nearest, bilinear, cubic, lanczos, average, mode,
the conservative weights) assume a value does not depend on the frame it
is written in. Temperature is like that. Several common quantities are
not:

| Kind | Examples | What breaks under a plain warp | Encode per source pixel | Decode per target pixel |
| --- | --- | --- | --- | --- |
| scalar | temperature, salinity, `w`, elevation | nothing | none | none |
| vector | currents, wind, ice drift, stress | the axes turn across the map | none, or 3D Cartesian near a pole | turn; from Cartesian, project to the local tangent plane and turn |
| direction | wave direction, aspect, wind from | the axes turn, and 359 and 1 average to 180 | `(cos, sin)` as a unit vector | as vector, then `atan2` |
| total | rainfall per cell, population, transport through a cell | cell areas change | divide by source cell area | multiply by target cell area |

Each kind is a pair of per-pixel maps around the unchanged scalar
kernels: encode the source into some number of plain bands, warp those
bands together under `AnyBand`, decode at the target. Nothing inside a
kernel changes, which keeps rwarp's GDAL-parity tests meaningful for
every kind.

Totals are the conservative weights' territory (m21): an area-weighted
remap of a density is the right tool, and the encode/decode above is the
shortcut for point kernels. A direction is a unit vector in disguise, so
it turns too: wave direction "from north" on a polar target is wrong by
the same angle as a current.

## 4. The turn step in rwarp

### 4.1 From the Jacobian rwarp already has

At target pixel `p`, `J = jacobian(dst_to_src = true, p)` maps a small
step in target pixels to a step in source pixels. Its inverse `K` maps
source pixel steps to target pixel steps: column 0 is the image of one
source column step, column 1 of one source row step.

For a north-up lon/lat source, a column step is east and a row step is
south, so `K` gives the images of east and north on the target grid
directly. For a source whose components are grid-relative, the pixel
axes are the components' axes by definition. Either way, rwarp needs to
know only which of the two the pair is on.

The check (`cargo run --bin turn`): a BRAN-like 0.1 degree lon/lat
source, an EPSG:3031 target at 10 km, `GenImgProjTransformer` with its
default central differences. The image of east turns by minus the
longitude everywhere, as m39 derives; worst error 1.5e-6 degrees over
383 cells between 75S and 40S. East and north images stay orthogonal
(cosine below 2e-8).

Using the target-to-source direction matters beyond tidiness: it is the
direction every rwarp transformer provides cheaply, including
geolocation arrays and meshes, where the forward direction is a search.

### 4.2 When a metric is needed

For a conformal target (polar stereographic, Mercator, LCC, UTM) and an
orthogonal source frame (lon/lat east/north, or a model grid built
orthogonal), each column's direction is all that matters: normalise both
columns and the turn is a rotation. That is what the check above did,
with no metres anywhere.

A non-conformal side needs lengths. For a lon/lat target, target pixels
are not square on the ground, so the images are rescaled by metres per
pixel east (`N cos lat`) and north (`M`) before the turn, as wxy does
now. For a non-conformal projected target (equal-area azimuthal, equal
earth), the m39 rule (the arrow points along the motion on the target
map, speed kept) needs the two columns per metre of ground, which needs
the source's metres per pixel along each axis: from the ellipsoid for a
lon/lat source, from cell edge lengths for a model grid (MOM's `ds_*`
variables, ROMS `pm`/`pn`, or geodesic distances between geolocation
points). rwarp can derive the first and accept the second.

### 4.3 Joint validity

`cargo run --bin joint` warps a two-band 4x4 source, both bands 1, with
`v` missing at one cell, by half a pixel, and prints the two target
cells whose kernels see that cell:

| Rule | Bilinear, nodata -9999 | Bilinear, NaN | Nearest, nodata -9999 |
| --- | --- | --- | --- |
| `Partial` (GDAL default) | (1, 1) and (1, 1) | (1, 1) and (1, 1) | (1, -9999): half a vector |
| `Unified` (`UNIFIED_SRC_NODATA=YES`) | (1, -2499): nodata mixed in | (1, NaN) | (1, -9999) |
| `PerBand` | (1, 1) and (1, 1) | (1, 1) and (1, 1) | (1, -9999) |
| `AnyBand` (rwarp only) | no value, and (1, 1) | no value, and (1, 1) | no value |

`Unified` is the wrong rule for a pair: it is a whole-pixel test that
uses every band's value once any band is valid. `Partial` and `PerBand`
give each component its own support, which is harmless in smooth water
but leaves half-vectors next to a mask and gives `u` and `v` different
kernels at coasts. `AnyBand` drops the cell from both, and the one
target cell whose centre falls in it gets no value.

Two practical notes: a vector warp should be one two-band warp, not two
one-band warps, so the kernel weights are computed once and the
validity is shared; and with NaN as the source nodata and no
destination nodata set, rwarp writes 0 for "no value", which reads as
calm water. The vector entry point should set destination nodata to NaN
for floats.

### 4.4 Sketch

```rust
pub enum PairFrame { PixelAxes, EastNorth }

/// One 2x2 per target cell, from the transformer alone.
pub struct TurnField { m: Vec<[f64; 4]>, size: [usize; 2] }

impl TurnField {
    pub fn new(t: &impl Transformer, dst_size: [usize; 2], frame: PairFrame,
               metric: Metric) -> Self;
    /// Turn pixel-interleaved (u, v) in place; cells with either missing
    /// become missing in both.
    pub fn apply<T: Sample>(&self, uv: &mut [T], nodata: Option<f64>);
}

/// Warp a pair as two bands under AnyBand, then turn.
pub fn warp_pair<T: Sample>(t: &impl Transformer, src: &SourceBuffer<'_, T>,
                            dst_ncol: usize, dst_nrow: usize, frame: PairFrame,
                            opts: &WarpOptions) -> Vec<T>;
```

`Metric` is `Conformal` (directions only), `FromCrs` (rwarp works it out
from a `GenImgProjTransformer`'s geographic flags) or a caller's closure
for metres per pixel at a point. The turn field depends only on the
target grid and the transformer, so a 4D store pays for it once and
applies it per slice, as wxy does now. Like the approximate transformer,
it can be sampled on a coarser lattice and interpolated, since angles
vary smoothly away from poles.

What this lifts from wxy's refusals:

- **East/north components on a projected source**: needs the source
  pixel axes' bearing to north, which is the Jacobian of the source's
  own pixel-to-lon/lat transform. rwarp can build that from the source
  CRS with `crs_pair`.
- **Grid-relative components on a curvilinear source**: with a
  geolocation transformer, the source pixel axes are the model grid's
  axes, so the same inverted Jacobian gives the turn without the model's
  angle variable. The angle variable (ROMS `angle`, MOM `angle_C`, NEMO
  `gsint`/`gcost` style fields) stays useful as a check and where
  geolocation is coarse. This follows from the algebra above; not yet
  tested on a real curvilinear store.

wxy keeps `VectorFrame`, the CLI flags and the reading of metadata, and
`Rotation` becomes a thin call into rwarp.

## 5. The pole case

Resampling components in a fixed frame is right while that frame turns
little across a kernel's footprint. East and north turn by up to 180
degrees within a cell or two of a pole, so a kernel that averages `u`
from both sides of the pole averages opposite directions. m39's data
stopped at 80S, so this did not show.

The fix is a value-kind encode (sec 3): at each source cell, write the
east/north vector as Earth-centred Cartesian components

```text
X = -u sin(lon) - v sin(lat) cos(lon)
Y =  u cos(lon) - v sin(lat) sin(lon)
Z =  v cos(lat)
```

warp `X`, `Y`, `Z` as three scalar bands under `AnyBand`, and decode at
each target cell by projecting back onto its local east and north
(dropping the small radial part a chord average introduces) and then
turning. ESMF does this for its vector regridding. It needs the lon/lat
of every source cell, which rwarp has for CRS and geolocation sources,
and it costs one extra band. It can be the default for any source that
reaches within a few cells of a pole and a no-op choice elsewhere.

This is the only 3D arithmetic in rwarp, and it is about horizontal
vectors on a sphere. `w` is not part of it.

## 6. Worked example: Bluelink BRAN2023 u, v, w

BRAN2023 daily files on NCI THREDDS (`gb6/BRAN/BRAN2023/daily/`,
`ocean_{u,v,w}_YYYY_MM.nc`), checked over OPeNDAP
(`scripts/m40_value_kinds/bran_layout.sh`):

| Variable | Horizontal | Vertical | Storage | standard_name |
| --- | --- | --- | --- | --- |
| `u` | `xu_ocean`, `yu_ocean`: 0.1, 0.2, ... E; 74.9S to 75.0N | `st_ocean`: 2.5, 7.5, ... 4509 m (cell mid depths) | int16, scale 3.051851e-4, offset 0 | `sea_water_x_velocity` |
| `v` | same as `u` | same as `u` | same as `u` | `sea_water_y_velocity` |
| `w` | `xt_ocean`, `yt_ocean`: 0.05, 0.15, ... E; 74.95S to 74.95N | `sw_ocean`: 5, 10, ... 5000 m (cell bottoms) | float32, 2 significant digits | none; long_name "dia-surface velocity T-points" |
| `temp` etc. | tracer points (`xt`, `yt`) | `st_ocean` | | |

The global attributes say `grid_type "regular"`, and `angle_C` in
`static/grid_spec.nc` is 0 at every sampled point, so grid x is east.

What follows for each use:

- **A current map on a polar grid.** `u` and `v` share points and a
  scale factor, so they go through `warp_pair` as two int16 bands with
  frame `PixelAxes` (which is also east/north here), then turn. Their
  grid is the U grid, offset half a cell from the tracers: wxy must
  georeference each array from its own coordinates, not reuse the
  tracer grid. That is all "staggering" means for a single array.
- **A `w` map at one depth.** A scalar warp on the tracer grid at an
  `sw_ocean` level. Nothing turns. The levels are not the `st_ocean`
  levels, so a `w` map "at 100 m" and a current map "at 100 m" are
  different surfaces unless one is moved (sec 7).
- **Speed with `w`, or a 3D arrow field.** Needs one point per value:
  average the four U corners to each tracer column, and the two `w`
  faces (top and bottom) to each tracer cell centre, with the surface
  face taken from the free-surface rate or as zero. Colocation is a
  stencil over each array's own index space, before any warp. It is a
  wxy step, driven by the staggering metadata.
- **A vertical section.** Sample the column along a line, turn `(u, v)`
  to along-line and across-line with the line's bearing at each sample
  (a turn whose target axes are the line's, which `TurnField` can take
  as a closure), and keep `w` as is. The aspect of a section (metres
  down against kilometres along) exaggerates `w` by thousands, so a
  section view needs its own scale for it.
- **A globe scene.** The full 3x3 turn to scene x, y, z, with `w` along
  the local up. A view step in the web pages, built on the same Cartesian
  formula as sec 5 plus the radial component.
- **Transports, particles, budgets.** On the model's own grid. See sec 7.

A C-grid model (ROMS, NEMO, MOM6) differs in one respect: `u` and `v`
sit on different faces, so the pair must be colocated (to centres or
corners) before it can be turned. That makes colocation a precondition
of `warp_pair` there, and another reason it lives in wxy.

## 7. The vertical, and mass balance

**Changing levels** (one depth set to another, to and from
terrain-following layers, density surfaces) is a 1D job per column: an
interpolation for point values, a layer remap weighted by thickness for
cell means, which is the 1D case of conservative regridding. It runs
before or after the horizontal warp and is independent of it. It
deserves its own small module (a crate, or a module in wxy until it
earns one); before writing it, check for an existing Rust crate, per the
m09 guardrail.

BRAN's levels are z*: surfaces that stretch with the free surface by a
factor `(H + eta) / H`, a fraction of a per cent away from the coast, so
the nominal depths serve for display. On strongly sloping layers (ROMS
sigma over a shelf), the velocity through a layer mixes `u`, `v` and
`w`, and the conversion between "through the layer" and "vertical"
belongs in the column module, since it needs the layer slopes. For BRAN
the published `w` is already the through-surface velocity, and on z*
surfaces that is close to the vertical velocity relative to the moving
grid.

**Mass balance.** MOM computes `w` so that each tracer cell's inflow and
outflow balance. Any horizontal interpolation of `u` and `v`, and any
separate interpolation of `w`, breaks that discrete balance: on the
target grid, water appears and disappears. That is harmless for maps and
comparisons and wrong for transports through a section, heat budgets and
particle tracks, which should run on the native B-grid (or remap
transports per face with conservative weights, not velocities). The
value kind "total" covers some of this; a full divergence-free remap is
out of scope for rwarp.

## 8. Where each piece lives

| Piece | rwarp | column module | wxy | web |
| --- | --- | --- | --- | --- |
| `TurnField`, `warp_pair`, `PairFrame` | yes | | calls it | wasm binding (replaces `turnUv`) |
| Metric for non-conformal sides | `FromCrs`, closure | | supplies model edge lengths | |
| Cartesian pole path | yes | | flag | |
| Direction and total kinds | encode/decode wrappers | | picks the kind | |
| Pair and frame from metadata (`standard_name`, grid angle check) | | | yes | |
| Staggering and colocation stencils | | | yes | |
| Level changes, through-layer velocity | | yes | calls it | |
| Along/across turn for sections | `TurnField` with axes closure | | section step | section page |
| 3x3 globe turn | | | | yes |

The gdal-uvwarp plugin (m39 sec 7) maps onto the same split: its
`reproject-uv` is `warp_pair`, and a `VECTOR_BANDS` warp option in GDAL
would be the band-role half of the value kind.

## 9. Order of work

1. rwarp: `TurnField` from the inverted Jacobian, `warp_pair` under
   `AnyBand` with NaN destination nodata, conformal and `FromCrs`
   metrics; tests against wxy's `Rotation` and the m39 Copernicus
   oracle numbers. Michael owns rwarp releases.
2. wxy: `Rotation` onto rwarp; one two-band warp for a pair; lift the
   projected east/north refusal.
3. rwarp: the Cartesian pole path; a test with a lon/lat source crossing
   a pole onto EPSG:3031.
4. wxy: pair and frame from metadata, with BRAN2023 as the first
   store (`x_velocity` plus zero angle reads as east/north), then the
   Copernicus Arctic store (grid-relative, no `grid_mapping`).
5. Curvilinear grid-relative through a geolocation transformer, checked
   against the model's angle variable (a ROMS or NEMO store).
6. Colocation stencils and the column module, when a section or 3D view
   asks for them.

## 10. Open questions

- Should `warp_pair` pick the Cartesian path automatically near a pole,
  or always take an explicit choice?
- Is "direction" worth its own entry point, or a documented recipe over
  `warp_pair`?
- Does the column module start inside wxy, or as its own crate from the
  first commit?
- BRAN2023's u, v and w are not in the byte-reference store yet (it
  covers `temp`). Extending it to the three velocity files would make
  the worked example runnable end to end.
