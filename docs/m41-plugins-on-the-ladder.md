# m41: Four GDAL plugins on the ladder

Status: musing, 2026-12-26. Places the gdal-plugins family (gdal-burn,
gdal-blockinfo, gdal-uvwarp, gdal-ragged) against doc 02. One check, in
`scripts/m41_plugins/`, runs two of the plugins together. Nothing in
wxylib changes. The five wording changes of sec 4 are applied to doc 02
(provisional, pending review).

![The four plugins on the doc 02 separations](img/m41-plugins.svg)

## 1. Summary

- **The plugins.** Four out-of-tree GDAL plugins, each in its own
  repository and listed on one home page
  ([osgeo-upstream/gdal-plugins](https://github.com/mdsumner/osgeo-upstream/tree/main/gdal-plugins)).
  The home page names their common thread as "the forms raster data
  takes when it isn't a plain grid of pixels: runs, byte ranges, vector
  components, numbered cells". Each of those forms already has a place
  in doc 02.
- **They do not all sit on rungs.** Doc 02 sec 2 keeps four things
  apart: index mapping (the rung), frame, storage, and location on the
  cell. Sec 3 makes the rung the organising axis, and the other three
  get less space. The plugins spread across all four: gdal-ragged is
  about the rung, gdal-uvwarp the frame, gdal-blockinfo storage, and
  gdal-burn a move between rungs that is kept as an object. Each one
  confirms that its separation earns its place.
- **What they confirm.** m35's split of R4 into row schemes and DGGS
  (gdal-ragged's own discussion gets there independently); doc 02 sec 5's
  sentence that a chunk grid is itself an R1 mapping (gdal-blockinfo);
  m39/m40's claim that a frame move changes some values and not only
  positions (gdal-uvwarp); and the doc 02 claim that rasterize is a move
  from R6 to R1 (gdal-burn).
- **Where the wording falls short.** "Ragged" is a storage form, not a
  rung, and doc 02 does not name storage forms. A move kept as a sparse
  matrix has no name in doc 02. Value kinds (m40) belong next to
  location as a property of a variable, and they apply to L3 bins as
  much as to warps. And the ladder applies a second time, to chunks.
- **The check.** gdal-ragged's polygon view fed to gdal-burn puts L3 bin
  totals on a grid four times finer than the bins with the total kept
  to 6e-10 and no empty cells. Rasterizing the bin centres keeps the
  total but leaves 96 % of cells empty. Summing the raster view counts
  the total pi/2 times over. This removes the "use cells larger than
  the bins" limit in gdal-ragged's README, and it is the same object
  as m21's conservative weights.

## 2. The four plugins

| Plugin | Adds | Separation (doc 02 sec 2) | Move on the ladder |
|---|---|---|---|
| gdal-ragged | `L3BIN` driver: vector (one feature per bin) and raster views of NASA L3 bin files | index mapping: R4 row scheme | R4 to R6 (centre or outline), R4 to R1 (lookup by pixel centre) |
| gdal-burn | `BURN` driver and `gdal driver burn` commands: sparse coverage tables of features on a grid | index mapping, with the move kept | R6 to R1, stored as `W[feature, cell]` |
| gdal-blockinfo | `gdal mdim block-info`, `gdal raster block-info`: blocks as a byte-reference table | storage | the ladder applied to chunks (sec 3.3) |
| gdal-uvwarp | `gdal raster reproject-uv`, `rotate-uv` | frame, and value kind | R1 to R1 between frames, with the values turned |

Commits read: gdal-ragged 5edd1b5, gdal-burn 49c2f0b, gdal-blockinfo
9bf00be, gdal-uvwarp f4a9e05, osgeo-upstream 2c6314e (all 2026-12-26).
gdal-ragged's [issue 1](https://github.com/hypertidy/gdal-ragged/issues/1)
and `DISCUSSION.md` ask where the pilot should go; sec 5 reads those
questions against the ladder.

## 3. Plugin by plugin

### 3.1 gdal-ragged: a row scheme with two exits

L3 bins are R4: a bin number and `NUMROWS` give the position, and nothing
else is stored. gdal-ragged's `rowgrid.hpp` is exactly what doc 02 calls a
`CellScheme`, written without GDAL or files: cell to row by binary search
over the first cell of each row, cell to bounds by arithmetic.

Its discussion piece reaches m35's conclusion by another road. L3 bins
number their cells but do not nest (the polar row has 3 bins at any
resolution), so they are a global grid and not a DGGRS. m35 calls this a
row scheme and places it in R4 beside DGGS, separated by hierarchy and
identity. The two documents agree; the pilot is the first code on either
side.

The two views are two moves off R4:

- **Vector view** (one feature per bin): R4 to R6. `GEOMETRY=POINT`
  materialises the centre, `POLYGON` the outline. Doc 02 sec 3 already
  says "L3 bins are R4 in storage and R6 when materialised as
  rectangles".
- **Raster view**: R4 to R1 by lookup at the pixel centre, which is a
  nearest-neighbour resampling with no interpolation. The grid has one
  line per bin row and `2 * NUMROWS` columns, so a bin covers
  `1 / cos(lat)` pixels: 1 at the equator, 2 at 60 S, 120 in the polar
  row of a 180-row grid.

The discussion's 2 x 2 table (ragged rows or not, cells found by number
or positions stored) is doc 02's separations seen from the plugin side.
Its columns are the rung (R4 against R1 or R6); its rows are storage. CF
ragged arrays for Argo profiles and ship tracks are R6 features stored
ragged. Reduced Gaussian grids stored by row are R4 stored ragged. So
"ragged" names a storage form and should not name a rung (sec 4, G2).

### 3.2 gdal-burn: a move kept as an object

gdal-burn rasterizes features onto a grid, but it does not write a raster.
It writes the matrix `W[feature, cell]` (coverage fractions for polygons,
lengths for lines, counts for points) as tiled Parquet tables, and makes a
raster only when asked (`materialize`, or the BURN driver's raster view).
Zonal statistics are `(W v) / (W 1)`.

On the ladder that is the R6-to-R1 move of doc 02 sec 3 ("an R6 polygon
becomes an R1 field (centre-in) or an R1 coverage fraction (exact)"), with
the move itself kept. The same object appears elsewhere in this design:

- rwarp's conservative weights (m21) are `W[source cell, target cell]`
  for R1 or R2 to R1;
- mesh to grid (m21 example E5, m35 sec 3) is `W[face, cell]` for R5 to
  R1, burned face by face with controlledburn;
- the check below is `W[bin, cell]` for R4 to R1, through R6 outlines.

The runs and stretches layouts are also storage forms of a sparse R1
field: run-length rows, CSR fibres. Burns of rotated or south-up grids are
done in index space, so any affine (R1) works whatever the frame; the
README's next step, rectilinear and curvilinear grids, is the R2 and R3
case measured in the non-affine coverage experiment.

**Check.** A synthetic L3 bin file with 180 rows (41,252 bins, all
present, `weights = 1`, sums a smooth field between 1 and 3) put on a
global 0.25 degree grid three ways (GDAL 3.13.4):

| Route | Total kept | Empty cells | Note |
|---|---|---|---|
| bin centres, `gdal_rasterize -add` | yes, exactly | 96.0 % | each bin lands in one cell |
| raster view, summed | no: 1.571 times (pi/2) | 0 % | each bin counted once per pixel it covers |
| bin outlines burned, weights `fraction * cell_area / bin_area` | yes, relative error 5.7e-10 | 0 % | 86.2 % of cells lie inside one bin and get its exact share; the rest straddle a bin edge |

The burn's fractions are planar in degrees. For lon/lat boxes on a
lon/lat grid that differs from spherical area only through `cos(lat)`
across one bin row, which is small for real bin sizes; on a projected
target the bins would go through bigcurve first. Nothing here needs a
new crate: it is gdal-ragged and gdal-burn as they stand, joined by
three lines of arithmetic.

### 3.3 gdal-blockinfo: the ladder, applied to chunks

gdal-blockinfo lists the raw blocks of a raster or multidimensional array
as rows of `dim_0 .. dim_{n-1}, present, path, offset, size, info`. That
is a byterefs-shaped table (m32), from `GetRawBlockInfo()` and the GTiff
`TIFF` metadata domain.

Doc 02 sec 5 says it in one sentence: "regular chunking is itself an R1
mapping, from chunk index to element index". The plugin makes the
consequence plain. The same ladder places chunks:

- regular Zarr or COG tiles: R1 from chunk index to element index;
- Zarr's rectilinear chunk grids (m10's REMA case): R2;
- COPC and EPT octree nodes (m08): an R4 chunk scheme, keyed by position;
- a block table: a feature table (R6-like) on the chunk domain, one row
  per chunk with its bytes as attributes.

On an mdim VRT mosaic the rows carry global block coordinates and each
source's path, which are m29's placements: one command gives the
placement table of a whole collection. The plugin sits on the storage
separation and shows that storage has its own ladder (sec 4, G5).

### 3.4 gdal-uvwarp: a frame move that changes values

gdal-uvwarp is covered in m39 sec 7. On the ladder it moves nothing:
R1 to R1. What changes is the frame, which doc 02 already allows ("moves
along this axis, or between frames at the same rung"). The plugin shows
that a frame move is not only a change of positions. For vector values
the components turn; m40 extends that to directions and totals. Its band
metadata (`VECTOR_COMPONENT=u|v`, `VECTOR_FRAME`) is doc 02's
`components` field (DM5) written as GDAL band metadata.

## 4. Gaps and wording

None of these needs a type change in `wxy-domain`. All are wording in
doc 02, and G1 was already proposed by m35.

**G1. Two kinds within R4.** Doc 02's R4 row reads "DGGS (H3, S2,
HEALPix, ISEA), L3 bins". Apply m35's wording: *row schemes* (reduced
Gaussian, L3 bins: rows, no hierarchy, no global id) and *DGGS*
(hierarchy by arithmetic, global ids). gdal-ragged is now a working row
scheme to point at.

**G2. Name the storage forms.** Doc 02 sec 2 lists storage ("six
numbers, 1D vectors or 2D arrays") as a separation, then leaves it. The
plugins add forms that are neither rungs nor formats: ragged rows with a
row index (L3 `BinIndex`, reduced Gaussian `pl`, CF ragged arrays), runs
and CSR fibres (burn), sparse subsets of a scheme (L3 files hold only
the bins that saw data), and chunk byte ranges. One short paragraph
under sec 2 item 3, saying that "ragged", "sparse" and "run-length"
describe storage and can occur at any rung, would stop them being read
as rungs.

**G3. A move kept as an object.** Doc 02 sec 3 says that normalise,
warp, rasterize, polygonize, extract and mesh to grid are moves along
the axis. It does not say that a move can be kept: a sparse matrix
between a source domain and a target domain, written once and applied
to many fields. gdal-burn's tables, rwarp's conservative weights and the
mesh-to-grid weights are the same object at different rungs. A sentence
in sec 3 and a row in sec 4's Collection examples ("a burn: two domains
and a sparse weight Field on their product") would cover it. Whether it
deserves a shared table layout across burn and regrid weights is open
(sec 6).

**G4. Value kind beside location.** Doc 02 sec 2 item 4 is "location on
the cell", a property of a variable. m40's value kinds (scalar, vector,
direction, total) are the same sort of property, and the plugins show
them outside warping. L3 sums and weights are totals: the raster view
breaks them in exactly the way m40's table says a warp does ("cell
areas change"), by pi/2 in the check above. gdalwarp's `-r average` on
sums and weights and then a division, which gdal-ragged's README
recommends, is m40's encode and decode for totals done by hand. Item 4
could read "location on the cell and value kind".

**G5. The ladder applies to chunks.** Promote doc 02 sec 5's sentence
to a short paragraph: chunk grids sit on the same rungs (R1 regular, R2
rectilinear chunks, R4 position-keyed octrees), and a byte-reference
table is a feature table on the chunk domain. m31's view planner already
works at this level for R1 chunk grids.

## 5. Reading gdal-ragged issue 1 against the ladder

This is how the ladder answers the issue's questions. It is input for
whoever replies there, not a reply.

1. **Scheme, table mapping, or neither?** They are different
   separations, so both can be small. The scheme (DISCUSSION option B)
   is the rung: a `CellScheme` per family (row schemes now, DGGS later),
   with no files. The table mapping (option A) is a mapping attached to
   any table's cell column, independent of format. Ragged profiles and
   tracks (option C) share only storage, so the discussion's view that
   they are a separate project matches the ladder.
2. **DGGAL from the start?** For DGGS proper (hierarchy, global ids),
   one interface to many systems fits. Row schemes are a few lines of
   arithmetic, and m35's landscape names cdshealpix, h3o and a5 as
   single-system crates.
3. **What marks a cell column?** The scheme name and its parameters,
   plus the frame: the same two things doc 02 keeps for every mapping.
   For row schemes the resolution must be stated, as DISCUSSION says;
   a largest cell number is only a lower bound. m35 sec 5 adds a stated
   cell order and, for DGGS, ids rather than polygons.
4. **Vector, raster, or both?** Both, as different moves for different
   jobs: accumulating goes through R6 (and, finer than the bins, through
   a burn as in sec 3.2); looking goes through the R1 lookup.
5. **Where do sums become means?** Sums and weights are totals; a mean
   is the decode step. Keeping sums through any accumulation and
   dividing last is what m40 recommends for totals, and `VALUES=MEAN`
   is a fine view for looking. Band ratios such as chlorophyll come
   after the division, so after accumulation.

## 6. Open

- Whether the G1 to G5 wording, applied to doc 02 provisionally, stands.
- Whether burn tables and conservative regrid weights should share one
  layout (the burn format is a draft before 1.0, and rwarp's weights
  have none yet).
- Whether the ragged-to-burn route belongs in gdal-ragged's next steps
  (`gdal driver l3bin grid`) or stays two commands. It is a question for
  that repository, not for wxylib.
