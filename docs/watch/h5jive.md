# Watch: H5Jive (HDF5 and NetCDF desktop explorer)

Status: tracking note, 2026-12-20, for H5Jive 0.3.1 (released
2026-12-18) at commit `80ab870` (2026-12-19) of
[vrtulka23/h5jive](https://github.com/vrtulka23/h5jive). Checked at the
monthly landscape refresh with [rewrites.md](rewrites.md) and
[roteiro.md](roteiro.md).
Author: one GitHub account, `vrtulka23`. 208 commits between 2026-11-09
and 2026-12-19, about 101,000 lines of Rust. An `AGENTS.md` at the root
sets layering, notice, path and settings rules for coding agents, which
together with the pace suggests the code is mostly agent-written.
Licence: MIT for the software; the bundled GOME-2 sample is EUMETSAT
Core data under CC BY 4.0 with its own attribution notice.
Sources: the repository (README, `AGENTS.md`, `Cargo.toml` files,
`contracts/`, `conformance/`, `docs/src/`, `examples/satellite/`, parts
of `crates/data-source/src`). The project website
(vrtulka23.github.io/h5jive) could not be reached from the cloud
session, so it was not read.
Context: [m20](../m20-movement-crates.md) (rwarp, controlledburn,
bigcurve), [m23](../m23-byte-ref-harvesting.md),
[m27](../m27-oracle-harness.md), [m36](../m36-visualizer-primitives.md),
[roteiro.md](roteiro.md).

## 1. Summary

1. **H5Jive is a native desktop viewer, not a library.** It browses
   local HDF5 and NetCDF files, shows metadata and statistics, and draws
   tables, 1D profiles, 2D slices, 3D projections and geolocated
   satellite swaths on a flat map or a globe. Two products can be shown
   side by side in any view. A third mode, Plugin Lab, hosts in-tree
   Rust tools that reuse its file access and views. The UI is Dear ImGui
   (dear-imgui-rs, git dependency) on wgpu and winit; it also runs over
   SSH X11 forwarding.
2. **It has no remote or byte-reference layer.** Files are opened by
   local path only. There is no object store, HTTP range or VSI-style
   access, and no chunk-address output. Nothing in it competes with or
   feeds refharvest, wxy-refs or byterefs today.
3. **Its I/O stack mixes C and pure Rust.** `crates/data-source` (the
   only crate allowed to touch format libraries) depends on
   `hdf5-metno` and `netcdf` (libhdf5 and netcdf-c) and also on
   `netcdf-reader` 0.9 from roteiro-gis/netcdf-rust (pure Rust). This is
   a second downstream user of the roteiro reader, which adds weight to
   using it as a refharvest oracle (roteiro.md item 2).
4. **The CRS layer is narrow on purpose.** `crs.rs` parses CF
   `grid_mapping` for Transverse Mercator and UTM only, with proj4rs
   pinned at 0.3.1. No datum shifts, no PROJ database. Swaths are drawn
   from their own latitude and longitude arrays.
5. **Two parts are worth borrowing as ideas, not code:** its
   conformance catalog format (section 3) and its swath footprint
   contract plus the GOME-2 sample (section 4).

## 2. What it is not, for wxylib

- Not a dependency candidate. It is an application with a GUI stack,
  linked C libraries and local-file assumptions. Its data crate exposes
  path-based operations for the app, not a reusable array API.
- Not a format reader to adopt. Where it reads without C it uses the
  roteiro crates, which [roteiro.md](roteiro.md) already tracks.
- Not a browser viewer. Its views are a reference for what a scientific
  explorer shows (statistics, distributions, swath animation, mirrored
  comparison), which is useful input to m36, but the wxylib viewers are
  web pages built on `rwarp::view`.

## 3. Conformance catalogs and the oracle harness

`conformance/` holds versioned JSON catalogs, listed in `registry.json`
(`schema_version: 1`, format in `conformance/FORMAT.md`). Each catalog
names a target (CF 1.13, an HDF5 backend scope, a NetCDF model scope, or
a self-defined scientific contract), pins its sources by URL and
sha256, and lists requirements. Each requirement has a stable id, a
statement, a level, a status (`planned`, `in_progress`, `implemented`,
`not_applicable` with a written justification), the implementation
files, and the ids of executable checks. A check is an argv command plus
the named tests it must run and an adapter that parses the output. A run
that passes with zero, filtered or ignored tests fails. Independent
checks call outside tools (h5dump, h5diff, ncdump, the IOOS compliance
checker) on files the code wrote.

The wxylib oracle harness (oracle-case/0, [m27](../m27-oracle-harness.md))
already separates questions (`cases.json`) from per-version GDAL answers.
What it lacks is the layer above: which requirement each case is
evidence for, and which code implements it. Three ideas carry over:

1. **A requirement layer over oracle cases.** A small registry that maps
   a requirement statement (for example "nearest resampling floors the
   source index", "kerchunk refs read byte-identical to GDAL") to the
   crates that implement it and the oracle cases or tests that check it.
   It would turn the scattered "N of M vs GDAL" counts in design notes
   into one table that a reader can audit.
2. **Zero tests is a failure.** The harness should refuse a run whose
   filter selected no case, so a renamed case cannot silently pass.
3. **Pinned sources with hashes.** Catalog entries record the URL,
   sha256 and retrieval date of each standard or reference document.
   The same applies to the GDAL source revision behind each answer set.

None of this needs code from H5Jive. It is a format change in
wxylib/fixtures and the `oracle-case` crate, best done when the next
oracle work touches them.

## 4. Swath footprints and the GOME-2 sample

`contracts/geospatial.md` states that a displayed sample, its tooltip
and its map location refer to the same source index. Where corner bounds
exist, filled footprints use them; where they do not, projected interval
bounds or a format-enabled midpoint deduction may supply them;
otherwise points are drawn "without inventing footprints". This is the
same stance as [m11](../m11-quiet-operations.md) quiet operations and the non-affine coverage work:
state which geometry a cell has, and do not make one up.

`examples/satellite/gome2_band3_20130106_gome.nc` (6.8 MB, CC BY 4.0)
is a Metop-B GOME-2 Level 1B extract: 625 scan lines by 32 ground
pixels with pixel corner bounds, scan direction, per-pixel time,
sub-satellite position and viewing angles, plus 64 radiance channels.
That is a real curvilinear swath with published cell corners, which the
non-affine coverage fixtures (index-space burn vs world-space clip) and
bigcurve densify do not yet have. A trimmed copy with the attribution
notice could serve as a fixture for:

- controlledburn-rs coverage on cells given by corners rather than by a
  centre lattice, checked against corner polygons clipped in world space;
- rwarp geolocation warps from a swath, with the corners as an
  independent check of where each source pixel lands;
- a scan-direction case (forward and back scans interleaved), which
  breaks the assumption that neighbouring rows are neighbouring ground.

## 5. Recommendation

Track, do not adopt. Revisit at the monthly refresh.

- Add the requirement-layer and zero-tests ideas (section 3) to the
  oracle harness backlog in m27; no work until the harness is next
  touched.
- Consider the GOME-2 swath as a non-affine fixture (section 4) when the
  next coverage or geolocation test round starts, keeping the EUMETSAT
  attribution with the file.
- Note H5Jive as a second consumer of roteiro `netcdf-reader` in
  [roteiro.md](roteiro.md) at its next update.

## 6. Watch points

- Any remote access (object store, HTTP ranges) or chunk-address export
  would make it relevant to byte-reference work.
- A split of `crates/data-source` into a published crate.
- Growth of the CRS module beyond Transverse Mercator, and whether it
  moves to a fuller pure-Rust CRS crate (terrio-crs, projicio).
- Whether the conformance catalog format is adopted outside H5Jive.
