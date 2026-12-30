# Watch: terrio and RustGIS (opengeos)

Status: living tracking note, started 2026-10-24. Updated by a check twice
a week (Wednesdays and Sundays, from 2026-10-29); newest entry first in
section 4. terrio is tracked as observation, not a race: its design
decisions and features are logged where they meet wxylib's stance and
plans, and wxylib's own contributors now contribute to it.
Context: [04 landscape](../04-landscape.md), sections 5.2 (terrio's CRS
engine) and 11 (pure-Rust GDAL alternatives).

Both projects come from Qiusheng Wu's opengeos org and are moving fast,
mostly through agent-written, squash-merged PRs. They are the closest
pure-Rust overlap with wxylib's scope, so this note tracks them more often
than the monthly landscape refresh does.

## 1. What each one is

| | terrio | RustGIS |
|---|---|---|
| Repo | [opengeos/terrio](https://github.com/opengeos/terrio), docs at [terrio.opengeos.org](https://terrio.opengeos.org) | [opengeos/RustGIS](https://github.com/opengeos/RustGIS), [rustgis.app](https://rustgis.app) |
| What | Pure-Rust geospatial data I/O and GDAL-style operations: rasters, vectors, point clouds | Desktop GIS (egui) with a web build, CLI, Python, an AI assistant and an MCP server |
| License | MIT | Apache-2.0 |
| Builds on | Whitebox Next Gen (`wbraster`, `wbvector`, `wbprojection`), `tiff`, `gribberish`, `geo`, arrow/parquet, netcdf-reader, hdf5-reader; GDAL as an optional backend | `geo`, `terrio-crs` 0.2.4 for CRS since 2026-11-14 (proj4rs dropped, #2041, #2066), egui; GeoLibre and Whitebox tools through `rustgis-geolibre`. Depends on terrio-crs, not on terrio itself |
| CRS | `terrio-crs`, its own engine as a separate crate, no PROJ (doc 04, 5.2; coverage of wxylib's cases in [crs-coverage.md](crs-coverage.md)) | `proj4rs` |
| Surfaces | Rust crates, CLI, Python (rasterio-style `terrio.rio`, xarray), terrio-js (wasm, threads, memory64), MCP server | Desktop app, web app, CLI, Python, MCP server |

## 2. Signals to track

1. **Releases.** The cadence and what each release adds (crates.io
   `terrio`, `terrio-cli`; RustGIS GitHub releases).
2. **terrio's conformance table** (`docs/conformance.md`), especially the
   coordinate transformation and datum grid rows. These are the numbers
   behind the CRS-backend question.
3. **terrio-crs** (split out 2026-10-25): releases, the rust-proj-capability
   columns, and [crs-coverage.md](crs-coverage.md)'s table of wxylib's own
   cases, rerun at each check against terrio main.
4. **Overlap with wxylib's plan.** Virtual rasters (VRT), mosaics and
   catalogues, multidimensional arrays, warp, Zarr and GeoZarr, wasm
   builds.
5. **Reuse direction.** Does either project start using the shared spine
   (zarrs, async-tiff, object_store, proj-core)? So far neither does.
6. **Downloads and reverse dependencies**, as a check on adoption beyond
   opengeos.
7. **Design decisions that meet wxylib's stance**: virtual-first versus
   materialising, GDAL as oracle versus GDAL as backend, CLI-reflects-API,
   remote I/O (VSI) design, and the tensor and table views of data.
8. **Contributors**, including wxylib's own, and which areas they work on.

## 3. What would change a wxylib decision

- A standalone terrio CRS crate that scores well in rust-proj-capability
  would become the leading pure-Rust backend behind the CRS trait (doc 04,
  LS4 and section 5.2).
- terrio's VRT, mosaic and multidimensional work overlaps the planned
  virtual scheme (doc 03, S7) and the m-series notes. Where it matches
  GDAL, its test cases are worth borrowing.
- If terrio moved onto zarrs or async-tiff, it would become a possible
  partner rather than a parallel stack.

## 4. Log

### 2026-12-30 (terrio 0.16.0 and 0.16.1, terrio-crs 0.6.0 and 0.6.1)

terrio 0.16.0 (2026-12-28) and 0.16.1 (2026-12-29, a security fix for
error messages that quote a hostile service's reply) are on crates.io,
with terrio-crs 0.6.0 and 0.6.1; 52 commits since the 2026-12-27 entry,
from Qiusheng Wu (21), Nicolas Karasiak (10), Mavrick Fitzgerald (5) and
others; none from Michael. RustGIS v0.14.0.
- **GDAL 3.13 by default:** where GDAL 3.12 and 3.13 differ, terrio now
  follows 3.13 (bilinear and cubic downsampling warps give other values);
  `--kernel-version 3.12` or `TERRIO_GDAL_COMPAT=3.12` restores the old
  results. rwarp's oracles track GDAL 3.14dev, so a terrio-vs-rwarp
  comparison should pin the kernel version on both sides.
- **Mosaics:** warp and VRT read each mosaic source only where it lies
  (#2493, #2494), the per-source window step m29's placements describe.
- **Zarr:** `to_raster` keeps xarray-style dimension names (`DIMENSION_NAMES`
  option); appends along a dimension as `to_zarr(append_dim=)` does;
  `open_rasterio` takes a WarpedVRT and warps chunks lazily.
- **CLI-reflects-API:** `--json-usage` says whether each command writes an
  output.
- **CRS:** terrio-crs 0.6.1 adds `Transformer::best_operation_grids_3d_at`
  (grids a height conversion needs at a point) and picks the geoid model as
  PROJ does (#2451); PROJ operations given as a CRS are refused (#2483).
  The wxylib cases are unchanged: terrio-crs main 34/35 with or without
  the fallback.
- **docs/conformance.md** was refreshed (#2497): warp and resampled-read
  matrix 4,814 exact of 5,650 (836 close), VRT interoperability 469 of
  512, PROJJSON CRS definitions 16 of 28 exact (12 close), datum shift
  grids and geoids 23,962 of 23,975.
- No move onto zarrs, async-tiff, object_store or the proj crates. No
  trigger fired.

### 2026-12-27 (no release; terrio-js/zarr grows)

No terrio or terrio-crs release since 0.15.0 / 0.5.0; 126 commits since
the 2026-12-23 entry, from Nicolas Karasiak (66), Qiusheng Wu (20), Angel
Luis Robles Fernandez (14), Andrew Gene Brown (13) and others; none from
Michael.
- **Browser Zarr:** terrio-js/zarr gains dimensions and coordinates
  (#2390), overviews (#2391) and opening an Icechunk repository by its
  link (#2392), and drops the CRS engine from that bundle again (0.8 MB
  in place of 5.8 MB, #2393). This is the closest outside match yet to the
  m31 planner's browser Zarr reads; it has no view-to-chunk planner.
- **Warp:** a matrix compares every resampler with GDAL (#2397); band
  scale/offset and metadata kept as GDAL does (#2300, #2400); area
  resamplers fixed on rotated grids (#2406). translate accepts south-up,
  mirrored and rotated rasters and VRTs of them (#2410).
- **Zarr:** GDAL-style `ZARR:"store":/array:3:0` position selectors
  (#2384); EOPF Sentinel-2 grids take their root group's CRS (#2383);
  exact 64-bit integer nodata across GeoTIFF, netCDF and Zarr (#2423).
- **CRS:** refactors only (#2311, #2319, #2323, #2326) and a Van der
  Grinten precision fix (#2382). The wxylib cases are unchanged:
  terrio-crs main 34/35 with or without the fallback.
- No change to docs/conformance.md and no move onto zarrs, async-tiff,
  object_store or the proj crates. RustGIS v0.13.0 (2026-12-27), a
  version and roadmap release. No trigger fired.

### 2026-12-23 (no release; terrio-crs on EPSG v13.108)

No terrio or terrio-crs release since 0.15.0 / 0.5.0; 148 commits since
the 2026-12-20 entry, from Nicolas Karasiak (95), Angel Luis Robles
Fernandez (20), Qiusheng Wu (11), Andrew Gene Brown (9) and others; none
from Michael.
- **CRS:** 44 more PROJ projections computed natively instead of through
  the wbprojection fallback (#2219); EPSG v13.108 (PROJ 9.9.1) tables,
  corpus and reference points (#2264, #2271); point height used in datum
  shifts between compound CRSs (#2277). The wxylib cases are unchanged:
  terrio-crs main 34/35 with or without the fallback, the miss still
  3031-projjson ("unsupported member 'meridian'").
- **Measurement:** daily exact tables of requests, bytes and round trips
  for remote reads (#2217), peak memory (#2221, #2222) and threaded timings
  against GDAL (#2220), with a dashboard and one issue per regression
  (#2214, #2223). The remote-read table is the same kind of record wxylib
  keeps for its planner; worth comparing case lists when one is written.
- **xarray:** open_stac fetches chunks ahead in dask's read order (#2228,
  #2240, #2242, #2246).
- No change to docs/conformance.md and no move onto zarrs, async-tiff,
  object_store or the proj crates. RustGIS: no release after v0.12.0.
  No trigger fired.

### 2026-12-20 (terrio 0.15.0, terrio-crs 0.5.0)

terrio 0.15.0 and terrio-crs 0.5.0 are on crates.io (2026-12-19); 109
commits since the 2026-12-16 entry, from Nicolas Karasiak (76), Qiusheng
Wu (17) and others; none from Michael.
- **Release:** in the Rust API, WebP, the wbprojection CRS fallback
  (`crs-fallback`) and the planar vector operations (`geo`, `rstar`,
  `spade`; `vector-ops`, #2062) are now opt-in cargo features, so a lean
  terrio build no longer pulls them in. terrio-crs 0.5.0 adds
  `SpatialRef::axes` and `vertical_axis` (#2084). wxylib's CRS cases rerun
  on main, with and without the fallback: same verdicts, still 34 of 35.
- **Meets wxylib:** remote writes of COGs, large GeoTIFFs and GeoParquet
  straight to S3 and Azure, in parts (#2055, #2060, #2073); xarray
  `to_raster` writes into chunks of an existing Zarr store (`region=`,
  #2075), appends along a dimension (#2088) and keeps dimension names
  (#2095); `open_rasterio` reads a WarpedVRT lazily (#2108). The R
  bindings grew (wk-compatible vectors, `tr_validate_cog`, terrio
  names; #2096, #2114, #2120). `docs/conformance.md` unchanged.
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **RustGIS:** no release after v0.11.0; 268 commits.

### 2026-12-16 (terrio 0.14.2, terrio-crs 0.4.0; Icechunk read in place; R bindings)

terrio 0.14.1 and 0.14.2 (2026-12-16) and terrio-crs 0.4.0 (2026-12-14)
are on crates.io; 131 commits since the 2026-12-13 entry, from Nicolas
Karasiak (87), Qiusheng Wu (24), Andrew Gene Brown (8) and others; none
from Michael.
- **Virtual-first meets terrio:** Icechunk repositories, local, on a
  server or on an object store, are read in place at the last commit of
  main (#1995). It is terrio's own reader, not the `icechunk` crate, so
  the "move onto shared crates" signal has not fired, but wxylib's
  GHRSST and BRAN Icechunk builds are now a cross-check target for it.
- **GeoZarr writes:** every multiscales level can go in its own child
  group (`MULTISCALES_LAYOUT=LEVEL_GROUPS`, #1934), the layout of the
  multiscales convention and EOPF products, with pyramids written in
  bounded memory (#1940), Zarr v3 shards (`SHARD_SIZE`, #1932) and
  direct writes to S3 or Azure (#1982).
- **R bindings:** initial R bindings for raster and vector I/O and core
  operations (#1950, #1978), from Andrew Gene Brown. Relevant to m26's
  gated R route: an R package on a Rust GIS stack now exists outside
  wxylib.
- **terrio-crs 0.4.0:** semantic CRS equality as GDAL's `OSRIsSameEx`,
  WebAssembly reads of the EPSG table in 128 KiB chunks, geographic
  `transform_bounds` across the antimeridian, `axis_info` (#1959).
  wxylib's CRS cases rerun on main, with and without the fallback: same
  verdicts, still 34 of 35. `docs/conformance.md` now separates current
  checks from historical results (#1824); its CRS and grid rows are
  unchanged.
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **RustGIS:** v0.11.0 (2026-12-13), now pinned to terrio-crs by git
  revision again.

### 2026-12-13 (terrio 0.13.1; a ratcheted GDAL 3.13.3 conformance gate)

terrio 0.13.1 and terrio-crs 0.3.3 are on crates.io (2026-12-10; npm
terrio-crs 0.3.3 the same day); 148 commits since the 2026-12-09 entry,
from Nicolas Karasiak (71), Qiusheng Wu (57) and others; none from
Michael.
- **GDAL as oracle, enforced:** CI now runs a ratcheted conformance gate
  against GDAL 3.13.3 and PROJ 9.9.0, with path-scoped subsets on pull
  requests (#1745), a shared GDAL/OGR full-property oracle (#1747) and
  differential CRS, warp and vector fuzz suites (#1750). The same pattern
  as wxylib's oracle harness (m27), with a ratchet wxylib does not have:
  a result may improve but not regress. Worth borrowing for
  `oracle-case`.
- **terrio-crs:** 0.3.3 closes grid races and documents where it departs
  from GDAL (#1752). wxylib's CRS cases rerun on main, with and without
  the fallback: same verdicts, still 34 of 35.
- **Meets wxylib:** a reusable nearest-neighbour warp plan (#1790);
  remote Zarr readers of one chunk send one request (#1793), a small
  shard is read in one round (#1787), coordinate arrays fetched together
  and kept (#1786); Zarr writes Blosc and LZ4 as GDAL does (#1769); COG
  translation under a 256 MiB memory limit (#1798, #1813).
  `docs/conformance.md` unchanged.
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **RustGIS:** no release after v0.10.0; 248 commits; still on
  terrio-crs 0.3.0.

### 2026-12-09 (terrio 0.13.0; terrio-crs on npm as a standalone wasm module)

terrio 0.13.0 is on crates.io (2026-12-09; terrio-crs stays 0.3.2); 29
commits since the 2026-12-06 entry, from Qiusheng Wu (15), Nicolas
Karasiak (7) and others; none from Michael.
- **terrio-crs on npm (#1574):** `terrio-crs` 0.3.2 is now published to
  npm (2026-12-09) as the CRS engine alone compiled to WebAssembly, with
  the fallback projection engine, EPSG/ESRI/IAU tables, datum grids that
  can be registered, and the catalog as plain JSON (about 9.6 MB
  unpacked). It shares its bindings with terrio-js (#1583). This bears on
  gate 4 decision 3 (browser CRS: proj-wasm behind rwarp-wasm's JS
  callbacks): the same callbacks could take terrio-crs's wasm instead,
  giving the browser the engine that scores 34 of 35 on wxylib's cases in
  Rust. Worth a measured comparison with proj-wasm (size, start time,
  cases) before the web pages pick one; no decision taken here.
- **terrio-crs cases:** rerun on main, with and without the fallback:
  same verdicts, still 34 of 35.
- **Meets wxylib:** terrio-js reads Zarr shards in the native reader's
  requests (#1595); Zarr writes take the ZLIB, GZIP and ZSTD level
  options (#1578); `terrio.convert` streams a raster to a GeoTIFF or COG
  (#1565); faster multi-band warp kernels (#1602); the wbraster
  dependency removed (#1567). `docs/conformance.md` unchanged.
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **RustGIS:** no release after v0.10.0; 125 commits.

### 2026-12-06 (terrio 0.12.0, terrio-crs 0.3.2, RustGIS v0.10.0)

terrio 0.12.0 and terrio-crs 0.3.2 are on crates.io (2026-12-06); 41
commits since the 2026-12-02 entry, from Qiusheng Wu (29) and Nicolas
Karasiak (12); none from Michael.
- **terrio-crs:** 0.3.2 adds PROJJSON for Robinson and declared ESRI
  identifiers (#1441). wxylib's CRS cases rerun on main, with and without
  the fallback: same verdicts, still 34 of 35.
- **Meets wxylib:** Zarr writes honour GDAL's `COMPRESS` creation option;
  `unscale` of a VRT applies the VRT's declared scale and offset, as GDAL
  does; `translate` copies dataset metadata as `gdal_translate` does;
  the performance matrix now also times terrio's Rust API and its
  WebAssembly modules against geotiff.js, zarrita and hyparquet in Node
  (#1527, #1528), which is the browser read comparison wxylib's web pages
  would want. `docs/conformance.md` unchanged.
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **RustGIS:** v0.10.0 (2026-12-06), still on terrio-crs 0.3.0; COG
  windows read in the web app (#3928), Zarr 2 `fixedscaleoffset` (#3897).

### 2026-12-02 (terrio 0.11.0, terrio-crs 0.3.1, RustGIS v0.9.0)

terrio 0.11.0 and terrio-crs 0.3.1 are on crates.io (2026-11-30); 59
commits since the 2026-11-29 entry, from Nicolas Karasiak (25), Qiusheng
Wu (14), Rafael Barbedo and others; none from Michael.
- **Release:** 0.11.0 ships the warp progress and cancel callback, now
  also in Python and JavaScript (#1428), a native worker budget for Rust
  applications (#1417), `lookup_crs(authority, code)` and GCP residuals;
  breaking changes are mostly CLI and Python (multi-value options, COGs of
  three JPEG Byte bands written as YCbCr as GDAL does).
- **terrio-crs:** 0.3.1 is fixes (heights through a prime meridian
  rotation, coordinate bits kept through null operations, PROJJSON for
  Robinson). wxylib's CRS cases rerun on main, with and without the
  fallback: same verdicts, still 34 of 35.
- **Meets wxylib:** VRT bands read their descriptions, metadata domains,
  scale, offset and unit (#1470), as do `.aux.xml` sidecars (#1472); warp
  with source and destination alpha bands matching GDAL (#1445); GDAL
  `.ovr` sidecars read for every raster format (#1453); incremental
  NetCDF-4 writes and append (#1443); the GDAL performance matrix now
  covers netCDF, HDF5, GRIB2, JPEG 2000 and reads through S3 clients.
  `docs/conformance.md` unchanged.
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **RustGIS:** v0.9.0 (2026-11-30), on terrio-crs 0.3.0; since then
  mostly layout and labelling work.

### 2026-11-29 (no releases; warp progress and cancel, VRT nodata fix)

No terrio release after 0.10.0 (crates.io: terrio 0.10.0, terrio-crs
0.3.0); 60 commits since the 2026-11-25 entry, from Nicolas Karasiak (29),
Qiusheng Wu (18) and others; none from Michael.
- **terrio-crs:** the open items of #1012 closed as PROJ 9.9.0 and GDAL
  read them (#1308, #1350), ballpark vertical names (#1362), bounded grid
  downloads and decoding (#1344). wxylib's CRS cases rerun on main, with
  and without the fallback: same verdicts, still 34 of 35.
- **Meets wxylib:** a `WarpOptions.progress` callback that can cancel a
  warp (#1397), the progress/cancel handle m09 sec 6 lists as missing
  infrastructure; VRT resampled reads honour source nodata and masks
  (#1406); sharded Zarr windows read only their inner chunks (#1367);
  remote readers share requests in flight (#1389); the GDAL performance
  matrix now covers warp, rasterize, zonal, polygonize, contour and
  writes, on real Sentinel-2 COGs (#1330, #1360, #1365, #1366).
  `docs/conformance.md` unchanged.
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **RustGIS:** no release after v0.8.0; 268 commits, mostly UI and
  analysis (raster mosaics on their own thread with Cancel, #2936).

### 2026-11-25 (terrio 0.10.0 and terrio-crs 0.3.0; RustGIS on the release)

terrio 0.10.0 and terrio-crs 0.3.0 are on crates.io (2026-11-25); 78
commits since the 2026-11-22 entry, from Nicolas Karasiak (23), Dominik
Strebel (16), Qiusheng Wu (15) and others; none from Michael.
- **terrio-crs 0.3.0:** a semver bump over 0.2.4 that gathers the CRS
  model work (#1058), EPSG v13.102 (PROJ 9.9.0), `to_proj4_gdal`,
  `has_non_ballpark_operation`, the grids a transformation needs, and
  geographic 3D, geocentric and compound CRSs transformed as PROJ does
  (#1282, #1301). One change touches GDAL-oracle comparisons: a
  deprecated EPSG code now keeps its own definition, as PROJ gives it,
  where GDAL substitutes its replacement by default; GDAL's way is
  `SpatialRef::from_epsg_non_deprecated` (#1040). wxylib's CRS cases
  rerun on main (0.3.0), with and without the fallback: same verdicts,
  still 34 of 35, grid unchanged. core's `terrio-crs` feature still asks
  for 0.2.4, so it stays there until someone bumps it.
- **Meets wxylib:** a performance matrix of GeoTIFF, Zarr and GeoParquet
  reads timed against GDAL, run on pull requests (#1262, #1271), which is
  GDAL as oracle for speed as well as values; the source window cached
  per region and destination grid in warp (#1207); a remote window's
  tile rows fetched in one round of requests (#1241); COGs that keep
  supplied overview pixels (#1268); `terrio-js/geoparquet` at 0.91 MB
  Brotli (#1246). `docs/conformance.md` unchanged.
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **RustGIS:** no release after v0.8.0; 139 commits. It now takes
  terrio-crs 0.3.0 from crates.io instead of a git pin (#2933); tool
  outputs, grids and exports default to the project CRS (#2776).

### 2026-11-22 (RustGIS v0.8.0; terrio-crs rebuilds its CRS model)

No terrio release after 0.9.0 (crates.io: terrio 0.9.0, terrio-crs
0.2.4); 81 commits since the 2026-11-18 entry, from Dominik Strebel (32),
Nicolas Karasiak (28), Guillermo Morales Sanchez, Qiusheng Wu (6),
Benoit Tapia and others; none from Michael.
- **terrio-crs:** most of the work is #1058, one CRS model read once from
  the WKT tree, which now gives each CRS's PROJ string and its own
  refusals (steps 2 to 6d), with identification as PROJ 9.9.0 does it
  (#1119); many WKT 1 and WKT 2 methods and axis dialects read and written
  as PROJ does (Krovak, LCC, Mercator_1SP, Hotine variant A); a code with
  its own TOWGS84 kept in its own datum (#1187, #1195). wxylib's CRS cases
  rerun on main, with and without the fallback, and with proj4rs 0.3.1
  (2026-11-16): same verdicts as before, still 34 of 35 for terrio-crs
  and 24 of 35 for proj4rs, so the grid is unchanged.
- **Meets wxylib:** STACIT mosaics read at reduced size from their items'
  overviews as GDAL does (#1182), eight remote items at a time (#1179);
  warp reuse pieces: `RegionWarp::set_dst_gt` re-targets one warp to
  another destination grid (#1198), an RPC transformer shared by several
  warps (#1199), overview levels of GCP/RPC sources (#1200), and the 3.12
  kernel scale for a full-turn chunk across the meridian (#1141); xarray
  zonal statistics of cubes indexed by zone geometries (#1068);
  `terrio-js/cog` opens a COG from the first bytes of its first block
  (#1137). `docs/conformance.md` unchanged.
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **RustGIS:** v0.8.0 (2026-11-22), 218 commits since v0.7.0; terrio-crs
  pinned by git revision (2026-11-18). Layers now hold coordinates in
  their own projected system, with a project CRS that new maps start in,
  and analysis tools work from it (#2032 C2a to C3a); COGs with a header
  past 2 GiB read in place (#2629); cloud-free STAC cube summaries
  (#2596).

### 2026-11-18 (terrio-crs moves its references to PROJ 9.9.0; RustGIS v0.7.0)

No terrio release after 0.9.0 (crates.io: terrio 0.9.0, terrio-crs
0.2.4); 56 commits since the 2026-11-15 entry, from Dominik Strebel (29),
Nicolas Karasiak (21), Roozbeh Valavi and dependabot; none from Qiusheng
Wu or Michael.
- **terrio-crs:** EPSG v13.102 tables and test references on PROJ 9.9.0
  (#1077, #1078); `SpatialRef::to_proj4_gdal`, the PROJ string GDAL
  exports with its `+towgs84` (#1098, also in Python, JS and the CLI,
  #1111); a list of the grids a point's transformation needs and where to
  get them (#1075); isea computed as PROJ 9.9.0 does (#1097); the
  Transverse Mercator Zoned Grid System (#1096); a WKT keyword table from
  the OGC 18-010r11 BNF (#1109). wxylib's CRS cases rerun on main, with
  and without the fallback: same verdicts, still 34 of 35.
- **Meets wxylib:** zonal statistics written as a cube to Zarr with CF
  geometries (#1071), the shape wxylib's zonal output and the m21
  conservative work both point at; a `periodic_longitude` warp option for
  sources not continuous across 180 (#1099); `terrio-js/cog` at 0.30 MB
  Brotli without JPEG XL (#1054). `docs/conformance.md` unchanged.
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **RustGIS:** v0.7.0 (2026-11-15); 119 commits since. WKT and GeoTIFF
  keys now read and written through terrio-crs (#2322), coordinate
  systems listed from terrio-crs's PROJ 9.9.0 catalog (#2409), Zarr
  windows that follow the time slider (#2298) and point series that read
  one chunk per shard (#2268).

### 2026-11-15 (terrio 0.9.0; RustGIS moves onto terrio-crs)

terrio 0.9.0 and `terrio-crs` 0.2.4 released 2026-11-14 (crates.io
2026-11-15); 124 commits since the 2026-11-11 entry.
- **RustGIS adopts terrio-crs.** RustGIS transforms coordinates with
  terrio-crs (#2041), reads ellipsoids through it and drops proj4rs
  (#2066), and pins terrio-crs 0.2.4 from crates.io (#2151). This is the
  first outside user of the standalone CRS crate that grew out of
  opengeos/terrio#266.
- **terrio-crs 0.2.4 (meets wxylib):** reads and writes GeoTIFF GeoKeys
  without the terrio crate (`SpatialRef::from_geokeys`, `to_geokeys`,
  #981). That is the GeoKeys-to-CRS piece doc 04 (G1) lists as missing for
  GeoTIFF georeferencing on async-tiff, now in a standalone pure-Rust
  crate. Also `to_proj4` written as PROJ 9.8.1 writes it (#958), strict
  WKT 1 (#974), a `Transformer::inverse()`, Eckert IV and Natural Earth in
  the default build (#988), and a run of WKT and PROJ-string readings
  checked against PROJ (#1022-#1029). The polar stereographic pole fix
  (#734) is in this release, so wxy-warp's `crs.rs` pole workaround can
  now be retried against 0.2.4.
- **0.9.0 (meets wxylib):** an npm module `terrio-js/zarr` that reads Zarr
  arrays over HTTP and nothing else; stalled Zarr requests cancelled after
  a chunk fails (#1013); MBTiles read in place; remote reads that request
  a window's separate byte runs together.
- **wxylib's own CRS cases:** rerun on terrio-crs main (0.2.4 plus
  #1022-#1036), with and without the fallback: same verdicts, still 34 of
  35 (the PROJJSON `meridian` member for EPSG:3031 is still refused).
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **Contributors:** Qiusheng Wu 82, Dominik Strebel 19, Nicolas Karasiak
  16, Guillermo Morales Sanchez 4, Andrew Gene Brown 3; no PR from
  Michael.
- **RustGIS:** no release after v0.6.0; 302 commits from more than 12
  authors (Mavrick Fitzgerald 79, Qiusheng Wu 64). Zarr grids placed by
  `spatial:transform` and `proj:code` (#2117), Zarr windows that read only
  their chunks inside shards (#1951), LERC GeoTIFF and COG reads (#1984),
  Copernicus Data Space COGs with sign-in (#2134), and a polygon looping
  round a pole reported instead of dropped (#2088).

### 2026-11-11 (terrio 0.8.0; a polar stereographic pole fix wxylib can use)

terrio 0.8.0 released 2026-11-08 with `terrio-crs` 0.2.3; 86 commits
since the 2026-11-08 entry.
- **0.8.0 (meets wxylib):** remote Zarr opens through v2 consolidated
  metadata, keeps shard indexes and coalesces nearby inner chunks;
  JavaScript `openUrl` reads remote Zarr v2 and v3 by window (#683), a
  browser Zarr reader next to the m31 planner's viewer; `translate
  --overview AUTO-n` keeps the full-resolution size; the JSON usage
  catalog (schema 0.1.1) records argument repeatability (CLI reflects
  API); external overviews beside read-only GeoTIFFs.
- **Since 0.8.0, terrio-crs:** an ellipsoidal polar stereographic CRS now
  projects its own pole to the false origin and refuses the opposite one
  (#734; EPSG:3413, 3031, 32661 and the rest, variants A and B). This is
  the case wxy-warp's `crs.rs` works around ("terrio-crs 0.2.2 refuses a
  point exactly at a pole"). Pickup: once a release carries #734, retry
  without the workaround. Also polar Lambert azimuthal disk limits
  (#822), polar stereographic variant C (#803), non-finite inverse inputs
  refused (#845), grid reads confined to set search paths (#781).
- **Warp and VRT:** a VRT's reduced resolution read from its sources'
  overviews (#796), fractional source windows within SrcRect and DstRect
  (#750), area methods take the source inside edge pixels on any grid
  (#756); Guillermo Morales Sanchez wrote 34 of the 86, mostly warp.
- **wxylib's own CRS cases:** rerun on terrio-crs main (`29fd6e7`), with
  and without the fallback: same verdicts, still 34 of 35.
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **Contributors:** Guillermo Morales Sanchez 34, Qiusheng Wu 25, Nicolas
  Karasiak 16 (Zarr: 32 requests in flight, 8 x 8 Blosc bit unshuffle),
  Bowen C, Ben Dyson, Timo Millenaar; no PR from Michael.
- **RustGIS:** v0.6.0 (2026-11-08); 115 commits from 12 authors; WKT1
  angles read in the geographic unit (#1705), interpolation output in a
  projected CRS (#1747), raster reprojection on several threads (#1794);
  still proj4rs 0.3.

### 2026-11-08 (no release; a fast-growing contributor base)

No terrio release after 0.7.0 (crates.io: terrio 0.7.0, terrio-crs
0.2.2); 82 commits since the 2026-11-04 entry.
- **Contributors:** Qiusheng Wu wrote 45 of the 82; 8 others wrote the
  rest, among them Nicolas Karasiak (11; batched remote Zarr band reads,
  shard index cache, 1 MiB requests, #682), Guillermo Morales Sanchez (7;
  `sum` warp fixes and in-place WarpedVRT source windows, #671-#673),
  William Mark Katzenmeyer, Roozbeh Valavi (external `.ovr` overview
  choice as RasterIO does, #617; CRS picker list, #619), Ben Dyson,
  Eduardo Lacerda (faster floating-point predictor, #651) and Andrew Gene
  Brown (repeatability and conflicts in the JSON usage schema, #633).
- **Meets wxylib:** overview handling (`-ovr AUTO-n` keeps output size,
  #657; translate reads by window from the `-ovr` overview, #644),
  netCDF-4 compound attributes in multidim (#609), VRT and windowed reads
  streamed to COG by strips (#562), and a run of input hardening (bounded
  header sizes, hostile SQLite and MIF inputs, credentialed STAC assets).
- **terrio-crs:** grid parsing hardened, a registry listing and GML axis
  order (#616, #619, #627, #681). wxylib's CRS cases rerun on main
  (`1072b45`), with and without the fallback: same verdicts, still 34 of
  35. `docs/conformance.md` unchanged.
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **RustGIS:** no release after v0.5.0 (2026-10-31); 119 commits from 12
  authors (Qiusheng Wu 28, then Jose Gregorio Rincon Albarracin, Dominik
  Strebel, Mavrick Fitzgerald). Reads sinusoidal, Robinson, orthographic
  and Mercator variant A (#1463), still on proj4rs 0.3; GeoTIFF export of
  tile layers and map views (#1561, #1566); antimeridian seams told apart
  from full turns in ring area (#1632).

### 2026-11-04 (fractional zonal coverage in terrio; RustGIS on proj4rs 0.3)

terrio released 0.6.1 (2026-11-01) and 0.7.0 (2026-11-03), with
`terrio-crs` 0.2.2; 64 commits since the 2026-11-01 entry.
- **Zonal statistics with coverage fractions (#516).** The gap noted on
  2026-10-28 (`all_touched` only) is closed: fractional coverage and
  weighting rasters, with exactextract's coverage-weighted median adapted,
  checked against GDAL 3.13.3 and exactextract 0.3.0 within documented
  tolerances. The coverage is exact polygon-cell intersection in affine
  pixel space, computed by clipping each boundary cell with `geo`'s
  boolean operations (an R-tree of edges), not by an edge traversal as in
  exactextract and controlledburn-rs. `sum` resampling is now area
  weighted (#551).
- **GDAL as oracle:** `TERRIO_GDAL_COMPAT` (`3.12` or `3.13`, default
  3.12) selects which GDAL version's behaviour to reproduce (#541). That
  is the same question wxylib met when 3.13 changed the warp kernel scale
  rule; wxylib's oracles track 3.14dev.
- **Reads:** windows read into other sizes from overviews, as GDAL's
  RasterIO does (#523). New vector sources: OGC API Features (native and
  wasm, #522), WFS (#498), ArcGIS feature services (#476, #487), XLSX.
- **Other:** a render op with `terrio preview` and `terrio view` (#515),
  cumulative viewshed (#514), grouped SQL aggregates (#507), and the
  two-point oblique Mercator in terrio-crs.
- **wxylib's own CRS cases:** rerun on terrio-crs main (655a532), with and
  without the fallback: same verdicts, still 34 of 35.
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **Contributors:** Qiusheng Wu wrote 51 of the 64; also William Mark
  Katzenmeyer, Nicolas Karasiak and Jose Gregorio Rincon Albarracin (new
  to terrio), Roozbeh Valavi, Guillermo Morales Sanchez and Alejandra
  Duque. No Michael Sumner PRs in this window.

RustGIS: no release since v0.5.0; 104 commits. It moved to `proj4rs` 0.3
(#1199), its first CRS engine change in this note. Also a COG window
opened by URL as a raster layer (#1210), Project Raster and the
georeferencer's warp on several cores (#1382), and rasters too large for
memory reported as errors (#1370). Still no terrio dependency.

### 2026-11-01 (terrio 0.6.0 and terrio-crs 0.2.0; multidimensional mosaics)

terrio released 0.6.0 on 2026-10-31 (`terrio`, `terrio-cli`), with
`terrio-crs` 0.2.0 the same day; 75 commits since the 2026-10-28 evening
entry.
- **wxylib's own CRS cases:** rerun on terrio-crs main (709e42b), with and
  without the fallback. Same verdicts, still 34 of 35; values moved only
  in the last digit. The PROJJSON `meridian` miss remains.
- **Overlap with wxylib's plan (section 3, second trigger):** lazy
  multidimensional mosaics (#373) align arrays on dimension coordinates
  without reading payloads, with gaps, last-input priority and CF grid
  mapping, across Rust, CLI, Python and JS. That is the mosaic half of
  doc 03's S7 virtual scheme; its coordinate-tolerance cases are worth
  borrowing.
- **CLI reflects API:** a versioned JSON command catalog (#461) and
  `terrio ui`, browser forms generated for every command (#474), are the
  operation-registry pattern of m09. A pipeline layer composes operations
  and reads saved GDALG definitions (#428).
- **Warp and reads:** warp now matches GDAL exactly on the cases in #253
  (#472); dataset masks survive conversion and warp (#437); windows read
  as f32/f64 with nodata as NaN (#425), a tensor-friendly view; retile
  layouts (#440); seek-optimised ZIP archives under `vsi` (#404).
- **Stance:** licensing hygiene. GEOS-derived geometry was replaced by JTS
  ports (#402), a GPL-derived sort was removed (#414), and the licence is
  declared MIT AND MPL-2.0 (#435); GEOS, JTS and GeoRust are credited
  (#377). Default builds have no C dependencies (#444).
- **Reach:** docs moved to terrio.dev; Homebrew, conda-forge, a Pyodide
  wheel with JupyterLite notebooks, and a GHCR Docker image.
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **Contributors:** Qiusheng Wu wrote 59 of the 75; also Mavrick
  Fitzgerald (licensing), Roozbeh Valavi (masks, float reads), Guillermo
  Morales Sanchez (read-path hardening, fuzzing; new), Nixon MAGESE (KML
  and KMZ; new) and William Mark Katzenmeyer (HEC-RAS geometry). No
  Michael Sumner PRs in this window.

RustGIS: v0.5.0 released 2026-10-31; 117 commits since the last check
(Dominik Strebel and Mavrick Fitzgerald lead). Still `proj4rs` 0.2 and no
terrio dependency. Relevant: one view in any projection with an EPSG code
for WMS (#1183), lon/lat grids stored as 0 to 360 drawn all the way round
(#1112), raster-DEM hillshade and colour relief (#1215).

### 2026-10-28, evening (DGGS projections in terrio-crs; RustGIS rechecked)

terrio (12 commits since the morning entry, no new crates.io release):
- **CRS:** three projections behind discrete global grids, all contributed
  by Michael Sumner: the quadrilateralized spherical cube (#359), HEALPix
  and rHEALPix (#367), and the Icosahedral Snyder Equal Area projection
  (#371). These are the projections under DGGS cell layouts, which
  gate 1 placed in wxylib as an implicit mesh, later.
- **wxylib's own CRS cases:** rerun on terrio-crs main (3c3706b); results
  byte-identical, still 34 of 35. The PROJJSON `meridian` miss remains.
- **Overlap with wxylib's plan:** `terrio validate-cog`, a GDAL-free port
  of rio-cogeo's validator (#362); TIFF chunk metadata cached per image
  level (#360); PMTiles and MBTiles pyramids and DEM colour relief streamed
  in bounded memory (#368, #363).
- **Stance:** the acknowledgements now credit GDAL and its developers
  (#370).
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.

RustGIS (first recheck since 2026-10-25): no release since v0.4.0
(2026-10-24), but 159 commits from 15 authors since then (Dominik
Strebel, Qiusheng Wu, Daniel Hofbauer, Mavrick Fitzgerald and Li-Sheng
Chou lead). Still on `proj4rs` 0.2 and `geo`, with no terrio dependency.
Points of overlap: GeoTIFFs read in place from URLs without a file name
(#1052), a Data Cubes pane with a catalogue (#683), WMS and WMTS time
dimensions on a time slider (#1100, #1106), and vector export to PMTiles
(#1006).

### 2026-10-28 (terrio fills most CRS gaps; contributors widen)

terrio (about 60 commits since 2026-10-25, no new crates.io release; still
`terrio` 0.5.0 and `terrio-crs` 0.1.0):
- **CRS:** geocentric CRSs (#286), PROJJSON parsing (#287) and writing
  (#311), IAU planetary codes (#293), native tpers and nsper (#294), the
  general oblique transformation `ob_tran` (#349) and the interrupted
  Goode homolosine (#343), both contributed by Michael Sumner, and a batch
  of CRS correctness fixes against GDAL and PROJ (#296). Work on all four
  gap areas tracked in #269 to #272 has landed on main.
- **wxylib's own CRS cases:** [crs-coverage.md](crs-coverage.md) runs 35
  cases. terrio-crs main is exact on 34, against 16 for proj4rs 0.1.10
  (what core uses) and 24 for proj4rs 0.3.0. The miss is PROJJSON for
  polar CRSs (the axis `meridian` member).
- **Overlap with wxylib's plan:**
  - remote I/O: `terrio vsi` list, copy, delete, move and sync (#302),
    streamed signed S3 uploads (#345), and cheaper remote reads (#341).
    This is the VSI ground of m09, built in-house rather than on
    object_store;
  - an optional `ndarray` view of rasters (#320), which meets the tensor
    view in the tensors-and-tables framing;
  - GeoZarr read and write (`spatial:`, `proj:`, `multiscales`, Zarr v2
    and v3) is documented in `docs/formats.md`, alongside `wxy-geozarr`;
  - raster management (overviews, create, edit, update; #304), blending
    (#346), gdal_grid and ogrlineref (#305), and windowed reads of raw
    rasters such as SRTM HGT (#342).
- **Reuse:** still no zarrs, async-tiff, object_store or proj crate.
- **Contributors:** 10 authors in the history now. Since 2026-10-25:
  Ben Dyson (CRS correctness, PROJJSON writing, GeoTIFF fixes), William
  Mark Katzenmeyer (NAVD88 geoids, point cloud heights, hexbin), Michael
  Sumner (ob_tran, igh), Roozbeh Valavi (ndarray), Alejandra Duque Ropero
  (warp nodata, shapefile rings), Mazdak Ghasemi (geoid warnings), with
  Qiusheng Wu writing about two thirds.

RustGIS: not rechecked this time.

### 2026-10-25 (trigger fired: standalone CRS crate)

terrio:
- **Section 3's first trigger fired.** After opengeos/terrio#266 (benchmark
  results and a request to split the CRS engine), the engine was extracted
  the same day as **`terrio-crs` 0.1.0** on crates.io (#274, #276, #282).
  It is MIT, builds for wasm32, and has two optional features:
  `wbprojection-fallback` (projections it does not implement natively) and
  `grid-transport` (PROJ CDN grids). terrio 0.5.0's own crate now depends on
  it, with both features on.
- **Benchmark** (rust-proj-capability, PRs #7 and #8, merged): CRS study
  71 of 93 exact natively and 74 with the fallback, against the frozen PROJ
  9.9.0 oracle. The best pure-Rust crate before was proj-core with 33.
  Projections suite: 40 of 54 exact with the fallback. The moll, wag4, wag5
  and ortho-inverse misses we reported were fixed upstream (#273). wintri
  stays as the documented `lat_1` default difference.
- **Footprint:** about 50 crates natively and 58 with the fallback (in the
  benchmark harness's tree), against 186 for terrio built without default
  features.
- **Gaps tracked upstream:** geocentric CRSs, PROJJSON, IAU codes and more
  projections (terrio #269 to #272).
- What it means for wxylib: terrio-crs is now the leading candidate for a
  pure-Rust backend behind the CRS trait (doc 04, LS4 and section 5.2). It
  would sit alongside proj4rs, not replace it yet. Trying it out belongs to
  core, so it was suggested to the planning thread; no wxylib decision has
  changed.
- Otherwise: no new release of `terrio` itself (still 0.5.0, 424
  downloads). The conformance page's CRS and grid rows are unchanged.
  terrio was archived on Zenodo, with a citation. New features: DWG and DXF
  vector interchange, footprint attributes, and CRS and precision options
  for zonal statistics and point sampling. It still does not use zarrs,
  async-tiff, object_store or any proj crate.
- Contributors: Qiusheng Wu wrote nearly all of the commits, with two
  drive-by contributors (COG overviews; an HDF5 fix for HEC-RAS files) and
  dependabot.

RustGIS:
- **v0.4.0** (2026-10-24). Since then: QGIS project and style import,
  ellipsoidal buffers and Spatial Join distances, raster-stack trends, a
  data-cube catalog, a PMTiles helper and Polish. It was also archived on
  Zenodo.
- It still uses `proj4rs` 0.2 (with `aeqd`) for CRS, not terrio-crs.
  Moving to terrio-crs would make it the first shared core between the two
  opengeos projects. Watch for that.

### 2026-10-24 (baseline catch-up since 0.3.2)

terrio:
- 0.3.2 (2026-10-20) to **0.5.0** (2026-10-24): releases 0.4.0, 0.4.1 and
  0.4.2 came in between, so five releases in five days. Commits went from
  121 to 202. The repo now holds about 136k lines of Rust, about 10.8k of
  them CRS code, and it has `AGENTS.md` for coding agents.
- **CRS:** CRS-to-CRS operations are now chosen as PROJ lists them,
  including chains through several intermediate datums. It added
  vertical-to-vertical transformations, point motion between coordinate
  epochs, grids read from the PROJ CDN by HTTP range requests, Robinson and
  ten more world projections ported from PROJ, ellipsoidal eqc, sinu, gnom
  and others, and a check of every PROJ projection as both a PROJ string
  and WKT. Its reference is now PROJ 9.8.1.
- **Conformance, as published:**

  | Row | Cases | Identical | Within tolerance | Different |
  |---|---:|---:|---:|---:|
  | Coordinate transformations | 19,017 | 19,002 | 13 | 2 |
  | Datum grids, geoids, epochs | 19,253 | 19,223 | 28 | 2 |

  At 0.3.2 the coordinate transformation rows (forward, inverse and CRS to
  CRS, 19,003 cases) had 74 within tolerance and 19 different, and the grid
  row had 115 and 29.
- **The CRS engine is still inside the `terrio` crate.** There is no
  standalone crate yet, and no stated plan for one in ROADMAP.md.
- **New scope that overlaps wxylib:**
  - richer VRTs, lazy pansharpened VRTs and indexed raster catalogs (GTI
    style);
  - "native multidimensional scientific array APIs" and Zarr arrays with
    more than three dimensions;
  - warping of scientific swaths with geolocation arrays (R3), RPC
    transformers, and overview selection when warping;
  - a pure-Rust GRIB1/GRIB2 driver (on `gribberish`, CCSDS only) and
    STACTA;
  - wasm threads, memory64 (over 4 GB) and a smaller core build.
- Also new: viewshed, contours, zonal statistics, vector SQL and topology,
  nodata filling, a rio command line, PDAL-style point cloud filters, and
  AUR and Fedora COPR packages. The roadmap says no prebuilt wheels will
  bundle GDAL. A "practical GDAL parity tracker" was marked complete on
  2026-10-24.
- **Reuse:** it added `geo`, `rstar` and `gribberish`. It still does not
  use zarrs, async-tiff, object_store or any proj crate.

RustGIS:
- v0.1.0 and v0.2.0 were covered by It's FOSS on 2026-10-13
  ([article](https://itsfoss.com/rustgis-open-source-gis-tool/)). The
  workspace is at 0.3.0, and issue and PR numbers passed 840 by
  2026-10-24.
- It is an egui desktop GIS with a web app, CLI, Python, an AI assistant
  pane and an MCP server. It offers over 1,000 GeoLibre and Whitebox tools
  through `opengeos/geolibre-rust`, and SQL through DuckDB Spatial.
- **It uses `proj4rs` 0.2 for CRS, not terrio's engine,** and it does not
  depend on terrio. The two opengeos projects do not share a CRS or I/O
  core yet.
- Relevance to wxylib: low for the core, and on the same theme as Mapsuke
  (doc 04, 10.4): agents driving a GIS through an MCP server and tools.
