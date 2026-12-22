# Watch: GeoLibre (browser-first GIS, opengeos)

Status: tracking note, 2026-12-22, for GeoLibre 3.15.0 (released
2026-12-21) at commit `ac3b2de` of
[opengeos/GeoLibre](https://github.com/opengeos/GeoLibre), with
[opengeos/cog-tiler-wasm](https://github.com/opengeos/cog-tiler-wasm)
and [opengeos/geolibre-rust](https://github.com/opengeos/geolibre-rust)
read alongside. Checked at the twice-weekly opengeos check with
[opengeos.md](opengeos.md).
Authors: Qiusheng Wu and Daniel Hofbauer (CITATION.cff), plus a plugin
community. MIT. About 9,400 GitHub stars; 594 checked roadmap items;
a `CLAUDE.md` at the root sets rules for coding agents.
Sources: the repository (README, `docs/architecture.md`,
`docs/data-formats.md`, `docs/maplibre-renderer.md`, `docs/roadmap.md`,
`packages/map/src`, `packages/plugins/src/plugins`,
`apps/geolibre-desktop/src/lib` and `workers`), the cog-tiler-wasm
README and source, npm metadata for `maplibre-gl-raster`,
`cog-tiler-wasm`, `icechunk-js` and `terrio-crs`. The Pangeo Discourse
post "WebGIS Cloud-Native with GeoLibre" and gishub.org could not be
reached from the cloud session; the post was read only through search
summaries, which describe it as a teaching write-up of the zero-backend
pattern (COG, GeoParquet, PMTiles, FlatGeobuf, Zarr, COPC and STAC read
by HTTP range from object storage; projects as `.geolibre.json`; 1,000+
WebAssembly tools).
Context: [m01](../m01-downstream-ux.md) (downstream UX),
[m25](../m25-vrt-engine.md) (VRT engine),
[m31](../m31-view-chunk-planner.md) (view-to-chunk planner),
[m32](../m32-byterefs-position.md) (byterefs),
[m36](../m36-visualizer-primitives.md) (visualizer primitives),
[opengeos.md](opengeos.md) (terrio, terrio-crs, RustGIS).

## 1. Summary

1. **GeoLibre is an application, not a library.** One React app ships
   as a Tauri desktop app, a static web build, an Android app and a
   Jupyter widget. MapLibre, Mapbox, Cesium and the ArcGIS SDK can each
   draw the map behind one renderer-neutral store. It is close to the
   modular downstream GIS that m01 describes, built in TypeScript on
   existing JS libraries rather than on new modules.
2. **Its data layer is assembled from other projects.** Vector:
   DuckDB-WASM Spatial (and PGlite). COG: `maplibre-gl-raster` over
   Development Seed's `deck.gl-geotiff` and `deck.gl-raster`, plus
   `cog-tiler-wasm`. Zarr: `@carbonplan/zarr-layer` over zarrita, with
   Icechunk through `icechunk-js` (EarthyScience; reads virtual chunk
   containers) and kerchunk through an in-house store. NetCDF and HDF5:
   h5wasm. CRS: proj4js for transforms, with the EPSG/ESRI/IAU registry
   generated from `terrio-crs`. Processing: Whitebox Next Gen tools
   compiled to WASI (`geolibre-wasm`) and an optional Python sidecar.
3. **Nothing in it overlaps wxylib's Rust modules as a competitor.**
   GeoLibre has no warper of its own, no planner beyond per-tile boxes,
   no byte-reference producer and no conformance oracle. Its Rust pieces
   (cog-tiler-wasm, geolibre-rust) are thin layers over Whitebox crates.
4. **Its gaps are exactly where wxylib's browser work sits.** Three are
   concrete (section 3): rasters are not drawn on non-Mercator maps,
   COG tiles are read through one source box per tile, and remote HDF5
   is read by sequential synchronous range requests. rwarp-wasm,
   `rwarp::view` and harvested byte references answer each of them.
5. **The best route in is a plugin or an offer to cog-tiler-wasm, not
   a change to GeoLibre itself.** GeoLibre has a plugin marketplace and
   template, and cog-tiler-wasm's roadmap already says "move the warp
   into the Rust crate (proj4rs)".

## 2. What the stack does today

| Area | How GeoLibre does it | wxylib counterpart |
|---|---|---|
| COG display | `maplibre-gl-raster` 0.15 (deck.gl-geotiff 0.7, `@developmentseed/proj`, `@cogeotiff/core`), with classic VRT support; `cog-tiler-wasm` as a TiTiler-style protocol | `wxylib/web` cog.html (async-tiff + rwarp in wasm), zarr.html |
| COG tiling to Web Mercator | cog-tiler-wasm: tile to source window, overview pick, bilinear render. Sources in other CRSs are warped in JS: a 16 x 16 grid of proj4 samples per tile, interpolated per pixel; one source box from the grid's bounds; level from box width over tile width | rwarp kernels and approximate transformer; `rwarp::view` per-region plan |
| Overview choice | "Coarsest level still at least as fine as the tile" | `wxy_warp::choose_overview` (gdalwarp rule); nested-overview option from [pangeo-case-studies.md](pangeo-case-studies.md) for averaging |
| Zarr | carbonplan zarr-layer over zarrita; `multiscales` first level; lat/lon found by name or regex; Cesium path forwards a proj4 string for other EPSG codes | wxy-zarr, wxy-geozarr (`spatial:`, `proj:`, `multiscales`), zarr.html |
| Icechunk | icechunk-js, spec v1 and v2, one shared open per repository and branch | zarrs_icechunk, wxy-virtual |
| kerchunk | In-house JSON reader: inline, base64, `[url]` and `[url, offset, length]`; no Parquet references, no `templates` or `gen` | wxy-refs (flat Parquet table, kerchunk JSON and Parquet), byterefs/spec |
| Remote NetCDF and HDF5 | h5wasm on a lazy filesystem that reads by synchronous XHR in a worker; the docs cite about 20 s of sequential range requests for one band plane of a 1.1 GB cube; NetCDF-3 downloaded whole (up to 256 MB) | refharvest and the async-hdf5 level-parallel walk (BRAN harvest 690 s to 21 s), then chunk reads by reference |
| Map CRS | MapLibre 6.15 flat maps in any planar CRS: GeoJSON projected by proj4 in workers, WMS and ArcGIS export asked in the CRS; XYZ, vector tile and basemap layers dropped; NetCDF slices baked per map, "only roughly" right in polar grids; COG and Zarr layers not adapted | zarr.html draws COG and Zarr in EPSG:3031, orthographic and tilted perspective by plan |
| CRS data | proj4js transforms; registry and axis-order table generated from `terrio-crs` 0.4.0 (EPSG v13.102) | wxy-warp `crs` module with the `terrio-crs` feature (core PR #32) |
| Processing | Whitebox Next Gen via WASI (`geolibre-wasm`, 1,000+ tools), Python sidecar for conversion | not a wxylib aim |

## 3. Gaps that wxylib work already answers

### 3.1 Rasters on a non-Mercator map

GeoLibre's own documentation says MapLibre places tiles on the CRS grid
without reprojecting them, so in a polar or other projected map CRS the
COG, Zarr and tile layers are not drawn, and NetCDF slices line up only
roughly. That is the case zarr.html was built for: the GHRSST MUR
pyramid drawn in EPSG:3031 from 19 tiles (3.7 MB) where one source box
reads 54 tiles (7.6 MB), with rwarp resampling in wasm. A GeoLibre
plugin that reads `getMapCrs` / `onMapCrsChange` and draws a COG or
Zarr layer through rwarp-wasm into an image source would fill the gap
without touching GeoLibre's core, and would be a real downstream test
of rwarp-wasm outside wxylib's own pages.

### 3.2 One source box per tile

cog-tiler-wasm warps each Web Mercator tile from the bounds of a
16 x 16 grid of proj4 samples and picks the level from that box's width.
m31 measured this single-box rule at 5.6 times the bytes of a
per-region plan for a polar view of a global grid and 8.5 times across
the antimeridian, and found that limb tiles need per-pixel footprint
sampling. Per 256 px Mercator tile the cost is smaller than for a whole
polar view, but tiles that straddle 180 degrees or reach toward a pole
of a projected source hit the same cases. `rwarp::view` (planView in
rwarp-wasm) and rwarp's warp kernels are the "move the warp into Rust"
step on cog-tiler-wasm's roadmap, with GDAL oracle parity already
recorded. Its tests could share the `view-plan-cases/1` fixtures.

### 3.3 Remote HDF5 by synchronous reads

h5wasm over a lazy filesystem walks the file's B-trees one blocking
range request at a time. A harvested reference table (refharvest, or
any kerchunk/byterefs store) turns the same read into a known set of
parallel chunk requests. GeoLibre can already open kerchunk JSON, so
the cheapest proof is to point it at a kerchunk store over NetCDF-4
sources and compare with the h5wasm path on one of those files. The
store must use codecs zarrita knows: the GHRSST COG stores record an
`imagecodecs_delta` filter (TIFF predictor 2), which zarrita, like the
GDAL Zarr driver, does not read without a codec registered for it. Parquet references (wxy-refs' flat table,
kerchunk Parquet, byterefs) are not readable there yet; that is a small
addition to its kerchunk store and a natural place to show byterefs.

## 4. What wxylib can take from it

- **A downstream consumer list for rwarp-wasm.** GeoLibre, cog-tiler-wasm
  and maplibre-gl-raster sit in one family under opengeos, so one
  working integration reaches all three. Add them to the consumer
  lists in [visgl.md](visgl.md) and m31's offers.
- **The renderer-neutral store and per-engine capability flags** match
  m36's two-way contract: layers report which engines can draw them,
  and plugins declare an `engines` list. Worth citing in m36 as a
  working example.
- **Overview rule.** cog-tiler-wasm uses "coarsest still at least as
  fine" with bilinear sampling, which is right for display. The
  nested-overview point only matters for averaging and conservative
  methods, so no offer is needed there.
- **Its format breadth is a test corpus source.** The curated sample
  URLs in its plugins (source.coop NAIP VRT mosaic, bottom-up
  AlphaEarth embedding COGs with companion VRTs) are candidate fixtures
  for the VRT conformance corpus and the oracle harness.

## 5. What would change a wxylib decision

- cog-tiler-wasm moving its warp into Rust with its own kernels: then
  compare against rwarp on the oracle cases, as in
  [rewrites.md](rewrites.md).
- GeoLibre drawing COG or Zarr layers in a non-Mercator map CRS by
  another route: then 3.1 is no longer an opening.
- A Parquet reference reader landing in its kerchunk store: then test
  wxy-refs and byterefs output against it.
- `terrio-crs` replacing proj4js for transforms in GeoLibre: then the
  CRS backend question has one more large consumer on the same engine.

## 6. Possible next steps (not started)

1. A GeoLibre plugin, built from `geolibre-plugin-template`, that draws
   a COG or Zarr layer in the map CRS through rwarp-wasm and planView.
   Small, outside GeoLibre's core, and a demo for both projects.
2. A short comparison page or note: cog-tiler-wasm and rwarp-wasm on
   the same COG and tiles (bytes read, values against GDAL), using the
   m31 cases.
3. Open a kerchunk store over NetCDF-4 files in GeoLibre's web build
   and record load time against the h5wasm path on one source file.

Any outreach is for Michael to make, framed as ecosystem and
conformance work alongside his terrio collaboration.
