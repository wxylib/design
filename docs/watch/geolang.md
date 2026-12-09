# Watch: GeoLang (projicio, geoplumb and a self-hosted GIS stack)

Status: assessment and tracking note, 2026-12-09. Checked at the monthly
landscape refresh (doc 04 section 15, rows 6 and 12), not more often.
Newest entry first in section 8.
Context: [04 landscape](../04-landscape.md) sections 5.2 (CRS) and 11
(pure-Rust GDAL alternatives); [crs-coverage.md](crs-coverage.md)
(wxylib's 35 CRS cases); [rewrites.md](rewrites.md) area B;
[roteiro.md](roteiro.md) (copc-rust);
[rust-proj-capability](https://github.com/mdsumner/rust-proj-capability)
(the CRS benchmark).

## 1. Summary

[GeoLang](https://github.com/GeoLang) is one author's self-hosted GIS
platform in Rust: a 3D Tiles server, a web viewer with a chat agent, a
versioned geodatabase on PostGIS, an OGC gateway, ETL, a pull-based
compute engine, raster and terrain analysis, geometry, point clouds,
routing, geocoding and more. 31 repositories, about 560k lines of Rust
and 140k of TypeScript, all pushed between 2026-11-30 and 2026-12-09.
Copyright Grok Image Compression Inc.; commits by one person plus a
release identity (copc-rust, a copy of roteiro-gis's, aside). The size, pace and commit trailers say it is
agent-built, the same pattern as terrio and the C-dependency ports.

Nearly everything is **AGPL-3.0**, which wxylib (MIT OR Apache-2.0)
cannot depend on or copy from. Two crates are **MPL-2.0** and matter:

1. **projicio** is a Rust port of PROJ 9.9.0 with the EPSG, ESRI, IGNF
   and IAU registries built in, no C, and a wasm32 build. On the
   benchmarks we already run it is the strongest pure-Rust CRS engine
   measured so far (section 3): 86 of 93 exact on the rust-proj-capability
   CRS study (the `proj` bindings also get 86, `proj-sys` 88, terrio-crs
   82 or 85), 51 of 54 projection setups, and 34 of wxylib's 35 cases,
   including PROJJSON input that no other pure-Rust engine reads. Its
   one real bug on our cases: `+proj=geos` without `+sweep=x` runs as
   Sweep X, so Himawari is 3.2 km off (section 3.4).
2. **geotiff-reader** is a range-reading TIFF/COG reader that builds for
   wasm, with sync I/O.

Verdicts, in order:

- **Pick up projicio as a third CRS backend candidate**, beside proj4rs
  and terrio-crs, behind a feature in the wxy-warp `crs` module, once the
  geos sweep fix lands (section 5). It closes the terrio-crs open items
  from crs-coverage.md section 7 (pole point, PROJJSON `meridian`, area
  of use in PROJJSON) and adds writers wxylib lacks: WKT and PROJJSON as
  `projinfo` writes them, CF grid mappings and GeoTIFF GeoKeys.
- **Add projicio to rust-proj-capability** as an engine in both suites.
  The adapters are written and were run for this note.
- **Watch geoplumb** (AGPL): a pull-based window engine whose planner,
  GDAL parity table and gdalwarp comparison overlap rwarp's plan and the
  m31 view-to-chunk planner. Ideas and test cases only.
- **Ignore the rest for code.** The platform services are outside
  wxylib's scope and their licence rules out reuse.

## 2. What it is

Checked from source at the commits in section 7. Lines are Rust unless
marked.

| Repo | What | Licence | Size | Overlap with wxylib |
|---|---|---|---:|---|
| [projicio](https://github.com/GeoLang/projicio) | PROJ 9.9.0 port: CRS model, WKT1/WKT2/PROJJSON/PROJ-string readers and writers, `identify`, operation search, 138 PROJ projection names (the PROJ watch in rust-proj-capability counts 167), Helmert and time-dependent operations, NTv1/NTv2/CTable2/GTX/GeoTIFF grids, TIN, CF grid mapping and GeoKey translation from GDAL. crates `projicio-core`, `-cli`, `-wasm`, `-epsg-format` 0.2.1 on crates.io (2026-12-08). History from 2026-05-19, 179 commits | MPL-2.0 (core also Apache-2.0, BSD-3-Clause, MIT for ported parts; EPSG data under the EPSG terms) | 123k | CRS backend (doc 04 sec 5.2; crs-coverage.md) |
| [geotiff-reader](https://github.com/GeoLang/geotiff-reader) | TIFF, BigTIFF, GeoTIFF, COG reader; byte-range reads; LZW, deflate, ZSTD, JPEG, WebP; predictors 2 and 3; GeoKeys, GDAL_NODATA, GDAL_METADATA, masks. crate `geolang-geotiff-reader` 0.1 | MPL-2.0 | 6k | async-tiff (our COG engine); oracles |
| [copc-rust](https://github.com/GeoLang/copc-rust) | A copy of roteiro-gis copc-rust 0.10.0 (its commits, its repository field) | as upstream | 14k | m08; tracked in [roteiro.md](roteiro.md) |
| proj4rs | A fork of 3liz/proj4rs (2026-08-19) | as upstream | | none beyond upstream |
| [geoplumb](https://github.com/GeoLang/geoplumb) | Pull-based compute graph: a request names a bbox and target resolution, each transform rewrites it upstream, chunks come back. Reprojection, terrain, contours, polygonize, viewshed, zonal, COG export, STAC composites, a tile server, Python bindings; uses zarrs, copc, projicio | AGPL-3.0 (two files MPL-2.0) | 56k | rwarp plan, m31 planner, m11, m27 oracle harness |
| [terrano](https://github.com/GeoLang/terrano) | Hillshade, slope, aspect (Horn), contours with chunk-consistent edges, viewshed, D8 hydrology, map algebra | AGPL-3.0 | 11k | doc 04 terrain rows; none in wxylib |
| [topoi](https://github.com/GeoLang/topoi) | Geometry: predicates, buffers, hulls, Delaunay/Voronoi, overlay via i_overlay, grids; wasm | AGPL-3.0 | 9k | controlledburn-rs only at the edges |
| [nubis](https://github.com/GeoLang/nubis) | Point clouds: LAS 1.2 I/O, ground filter (PMF), thinning, IDW, kriging | AGPL-3.0 | 6k | m08 (thin) |
| tiletopia, viewtopia, jung | 3D Tiles server (112k), viewer with Cesium/MapLibre/agent (TypeScript, 138k), cartographic rendering (21k) | AGPL-3.0 | | m03 at most |
| ptolemy, fenestra, geogit, agora, collecta | Versioned geodatabase on PostGIS, OGC API gateway, version control for data, live shared maps, field collection | AGPL-3.0 | 9k-64k | none |
| geodukt, fluvius, verne, panoptes | ETL from TOML manifests, moving-object streams, data extraction, segmentation to GeoJSON | AGPL-3.0 | 5k-23k | none |
| itinera, geokode, interiora, terravista | Routing, geocoding, indoor positioning, Android map SDK | AGPL-3.0 | 4k-9k | none |
| geolang, sibyl, platform-crates, infrastructure, GeoLang.github.io, .github, renovate-config | Agent tool service (Python), agent loop, shared crates, Terraform, website | AGPL-3.0 | | none |

## 3. projicio measured

All runs on 2026-12-09 with projicio-core 0.2.1 from crates.io, no grids
registered, release build. "Exact" is within 1 mm both ways.

### 3.1 rust-proj-capability CRS study (93 fixtures, PROJ 9.9.0)

`Transform::new` is `proj_create_crs_to_crs` plus
`normalize_for_visualization`, the same call the `proj` column makes, so
the adapter feeds each definition as given. Other columns are the
benchmark's published results.

| engine | exact | close | off | unresolved | refused like PROJ |
|---|---:|---:|---:|---:|---:|
| proj-sys (C PROJ) | 88 | 0 | 0 | 0 | 5 |
| proj (bindings) | 86 | 1 | 1 | 0 | 5 |
| **projicio 0.2.1** | **86** | 1 | 1 | 0 | 5 |
| terrio-crs 0.2.0 + fallback | 85 | 1 | 1 | 1 | 5 |
| terrio-crs 0.2.0 | 82 | 1 | 1 | 4 | 5 |
| proj4rs 0.2.1 with bound strings | 46 | 2 | 12 | 27 | 5 |
| proj-core 0.11.0 | 33 | 0 | 4 | 39 | 5 |

projicio resolves every fixture. Its two misses:

- `method-geos`: off 3.19 km (section 3.4).
- `form-2264-ftus` (OGC:CRS84 to EPSG:2264): close, 0.81 m. projicio
  picks a NAD83 to WGS 84 (ITRF00) Helmert where PROJ 9.9.0 with no grids
  picks the null "NAD83 to WGS 84 (1)". It is not in projicio's
  `deliberate_differences.tsv`.

It is exact on the two cases where the `proj` bindings slip
(`pair-4979-4978` and the ITRF2014 to GDA2020 epoch case).

### 3.2 rust-proj-capability projections suite (54 setups, PROJ 9.10.0)

51 exact, 1 close, 2 off, none unsupported. For comparison in the same
run: terrio-crs 46 exact (5 with gaps), proj4rs main 38 exact
(14 unsupported).

- `geos`: off, worst 30.7 km over the disc (section 3.4).
- `wintri`: off 3,637 km at longitude -180 only, identical to terrio-crs.
  The reference is PROJ 9.10.0; PROJ rewrote Aitoff and Winkel Tripel in
  July 2026 (the benchmark's PROJ watch), and projicio ports 9.9.0, so
  this is most likely the edge convention changing upstream, not a
  projicio bug. Not checked further.
- `eqearth`: close on the inverse (5e-8 deg), better than the other
  engines (7e-6 deg).

### 3.3 wxylib's 35 cases (crs-coverage.md)

34 exact. The one miss is `geos-himawari` (3.19 km, the same bug).
It passes `3031-projjson`, which no engine in that table passed before
(terrio-crs refuses the axis `meridian` member). Full grid in
[crs-coverage.md](crs-coverage.md) section 8.

Two of the terrio-crs open items from crs-coverage.md section 7, checked
directly:

- EPSG:4326 `(lon, -90)` to EPSG:3031 gives exactly `(0, 0)` for every
  longitude tried (0, 147, -180). wxy-warp's two-longitude pole
  workaround would not be needed.
- `to_projjson()` writes the area of use as `bbox`.

### 3.4 The geos sweep bug

`+proj=geos` with `+sweep=y`, or with no `sweep`, runs as Sweep X: all
three forms give the same point, the Sweep X value. Recomputing PROJ's
geos forward by hand reproduces both PROJ values, and projicio's
`geos.rs` has the same formulas, so the fault is earlier. In
`iso19111/proj_string.rs`, `method_by_name` falls back to the first
`geos` mapping when no auxiliary matches, and the first is "Geostationary
Satellite (Sweep X)". PROJ's `buildProjectedCRS` has an explicit `geos`
branch (Sweep X only for `sweep=x`, otherwise Sweep Y); projicio ports
the matching branches for `omerc` and `somerc` but not this one.
GOES strings carry `+sweep=x` and are exact; Himawari, Meteosat and any
default `geos` string are wrong. A report is drafted, not filed.

### 3.5 Cost

- **Dependencies:** 30 crates in projicio-core's normal tree (terrio-crs
  is 76 in wxy-warp's, proj4rs 39). It pulls `geolang-geotiff-reader`
  for GeoTIFF grids.
- **Embedded data:** 5.7 MB under `data/` (EPSG/ESRI/IGNF registry
  `epsg.bin` 2.6 MB, name tables).
- **wasm:** a `cdylib` that builds one EPSG:4326 to EPSG:3031 transform
  is 8.6 MB (2.1 MB gzipped) with `opt-level = "z"` and LTO. Too large to
  replace proj4rs in the browser pages; a fit for server and CLI builds.
- **Speed:** `Transform::new("EPSG:4326", "EPSG:3031")` takes 9 ms; one
  forward point takes about 123 ns. The crs-coverage.md section 7 timing
  (about 2 M round trips a second for proj4rs and terrio-crs) is the
  comparison to make in core, not here.

### 3.6 How it is built and validated

projicio is a file-by-file port: each source file names the PROJ (or
GDAL) file it adapts, and the licences of the ported code are carried in
`LICENSES/`. Its `tools/proofs` compare it with `projinfo`, `cs2cs`, `cct`
and GDAL over the whole registry (18 proofs: 7,095 CRSs byte for byte in
PROJJSON, 8,004 in four WKT dialects, 5,396 projected CRSs within 1 mm,
1,494 datum operations, GeoKeys for 12,637 CRSs, CF grid mappings for
5,907), and it runs PROJ's `gie` files and the IOGP GIGS series. Where it
chooses to differ from PROJ it lists the case and the reason. None of
these covered sweep-Y `geos`, which is why an outside benchmark found it
in its first run.

This is the conformance-table pattern doc 04 section 11 asks for, applied
to a whole library. It is the most thorough validation of any rewrite in
[rewrites.md](rewrites.md).

## 4. The rest of the org against wxylib

- **geoplumb.** Its planner finds a reprojected source window as GDAL's
  `ComputeSourceWindow` does (21 points per edge, a 23 by 23 grid on
  failure, an error when fewer than five points transform), and leaves an
  output pixel nodata when its centre does not transform. That is rwarp's
  W3 part, written again. `docs/gdal-parity.md` is a parity table per
  operator against named GDAL commands and versions (reprojection within
  0.67 mm of gdalwarp 3.13.3, and 6.9 m off 3.12.4, which it reports as a
  failure). Its speed table is honest: warp 8.5 s against gdalwarp 2.5 s,
  hillshade 10.3 s against 0.4 s. Watch, for test cases and for its
  window-at-resolution request shape next to m31; no code reuse (AGPL).
- **geotiff-reader.** Overlaps async-tiff and roteiro's geotiff-reader.
  Its synchronous range-source trait and lack of `object_store` put it in
  the same place as roteiro's crates: a possible oracle, not an engine.
- **terrano, topoi, nubis.** Small, readable and AGPL. Nothing wxylib
  needs; terrano's chunk-consistent contour vertices are an idea worth
  remembering if contours ever come up.
- **copc-rust.** Not GeoLang's work; follow it in roteiro.md.
- **Platform services** (tiletopia, viewtopia, ptolemy, fenestra and the
  rest): outside wxylib's scope.

## 5. What wxylib could do

Ranked; each is small and reversible.

1. **Run projicio in rust-proj-capability.** Adapters for both suites
   (about 90 lines) are ready as a patch; the benchmark owner adds them.
2. **Report the geos sweep bug** upstream (draft ready; contact stays
   with the benchmark owner).
3. **A projicio column in the core CRS trial.** Add `CrsBackend::Projicio`
   behind a `projicio` feature in wxy-warp, run `tests/crs_backends.rs`
   and the GDAL oracle suites, time it beside terrio-crs, and gate on the
   geos fix. proj4rs stays the wasm and default engine.
4. **Use its writers where wxylib has none.** With projicio behind the
   feature, `wxy warp` could record a PROJ-string target as `proj:wkt2`
   or `proj:projjson`, and the CF `grid_mapping` and GeoKey translations
   would give wxy-geozarr and the m17 store contract a checked path
   between CF, GeoTIFF and GeoZarr CRS forms. These are GDAL-checked in
   projicio's proofs.
5. **Borrow test cases.** projicio's `deliberate_differences.tsv` and
   `known_divergences.tsv` and geoplumb's parity table are lists of hard
   cases with reasons; worth reading when the oracle harness grows a CRS
   section.

Not worth doing: depending on any AGPL crate, or treating geoplumb as a
model for wxylib's structure (it is one large crate tied to its
platform).

## 6. What it costs to follow

MPL-2.0 is file-level copyleft: using projicio-core unmodified as a
dependency of an MIT/Apache crate is fine; changes to its files would be
MPL. The crate is one day old on crates.io, by one author, and grew from
0.1 to 0.2.1 in a day; pin it exactly and rerun the three tables at each
bump. Because it ports PROJ 9.9.0, it will trail PROJ master (the
`wintri` row is likely an example).

## 7. Reproduce

- **CRS study and projections suite.** In rust-proj-capability, add
  `projicio-core = "=0.2.1"` with a `c-projicio` feature and an
  `adapters/projicio_ad.rs` module to `engines/rust-crs`, and an engine to
  `engines/rust-projections/src/engines.rs`; then
  `capability-harness -c projicio suites/crs/crs.json` and
  `projections-engines -e projicio suites/projections/reference.json`,
  judged with `report/projections.py`.
- **wxylib's 35 cases.** `scripts/crs_coverage/harness` has a `pj`
  feature; `cargo build --release --no-default-features --features pj`,
  then `crsreq cases.json > r-pj.jsonl` and `python3 judge.py`.
- Commits read: projicio dd27478, geoplumb fb33498, geotiff-reader
  b1218ad, copc-rust 51ebd35; the other repositories at their default
  branch heads on 2026-12-09.

## 8. Log

- **2026-12-09.** Note started. Org surveyed from source; projicio run
  through rust-proj-capability (both suites) and crs-coverage.md's 35
  cases; geos sweep bug found and traced.
