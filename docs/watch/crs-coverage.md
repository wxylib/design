# CRS coverage: terrio-crs against proj4rs for wxylib's cases

Status: measured 2026-10-28; core trial added 2026-11-05 (section 7);
projicio column added 2026-12-09 (section 8).
A watch note, not a decision. Changing the
CRS backend in core belongs to the planning track.

## 1. Question

wxylib's warp, points and zonal commands reach CRSs through rwarp's
`proj4rs` backend (core pinned proj4rs 0.1.10 with `crs-definitions` when
this was measured; it is on 0.3.0 since rwarp 0.3). That
accepts `EPSG:NNNN` codes and PROJ strings only. The question here is which
of the CRS cases wxylib actually meets would be covered if
[`terrio-crs`](https://crates.io/crates/terrio-crs) sat behind the same
trait instead, or alongside it.

## 2. Cases

35 cases, chosen from what wxylib's data, docs and design notes use:

- **EPSG, polar:** Antarctic and Arctic polar stereographic (3031, 3412,
  3413, 3976, 9354).
- **EPSG, other:** Australian Albers and Lambert (3577, 3112), UTM 55S,
  Web Mercator, EASE-Grid 2.0 (6933).
- **Datum steps:** GDA94 to GDA2020, and NAD83 to NAD27 UTM.
- **PROJ strings:** polar and oblique laea and aeqd, polar stere and gnom,
  CF rotated pole (`ob_tran`), ortho, geostationary satellites (Himawari,
  GOES), MODIS sinusoidal, world maps (moll, eqearth, robin, igh, eqc),
  and perspective views (tpers, nsper).
- **Input forms:** EPSG:3031 as WKT2, WKT1 and PROJJSON, `OGC:CRS84` as
  the source, and `ESRI:102020`.

The oracle is PROJ 9.8.1 through pyproj 3.8.0, with the network off and no
extra grids. Each case is one point forward and PROJ's result back.
"Exact" means within 1 mm both ways.

## 3. Results

| case | group | proj4rs 0.1.10 | proj4rs 0.3.0 | terrio-crs 0.1.0 | terrio-crs main | terrio-crs main+fallback |
|---|---|---|---|---|---|---|
| 3031 | epsg-polar | exact | exact | exact | exact | exact |
| 3412 | epsg-polar | exact | exact | exact | exact | exact |
| 3413 | epsg-polar | exact | exact | exact | exact | exact |
| 3976 | epsg-polar | exact | exact | exact | exact | exact |
| 9354 | epsg-polar | exact | no | exact | exact | exact |
| 3577 | epsg-other | exact | exact | exact | exact | exact |
| 32755 | epsg-other | exact | exact | exact | exact | exact |
| 3857 | epsg-other | exact | exact | exact | exact | exact |
| 6933 | epsg-other | no | exact | exact | exact | exact |
| 3112 | epsg-other | exact | exact | exact | exact | exact |
| 4283-7844 | datum | OFF 1.51 m inv 1.51 m | OFF 1.51 m inv 1.51 m | exact | exact | exact |
| 4269-26711 | datum | no | no | exact | exact | exact |
| laea-south | proj-polar | no | exact | exact | exact | exact |
| laea-north | proj-polar | exact | exact | exact | exact | exact |
| aeqd-south | proj-polar | exact | exact | exact | exact | exact |
| aeqd-oblique | proj-local | exact | exact | exact | exact | exact |
| stere-south | proj-polar | exact | exact | exact | exact | exact |
| ob_tran-cordex | proj-rotated | no | no | exact | exact | exact |
| ortho | proj-local | no | exact | exact | exact | exact |
| geos-himawari | proj-sat | exact | exact | exact | exact | exact |
| geos-goes | proj-sat | exact | exact | exact | exact | exact |
| sinu-modis | proj-world | no | exact | exact | exact | exact |
| moll | proj-world | exact | exact | exact | exact | exact |
| eqearth | proj-world | no | exact | exact | exact | exact |
| robin | proj-world | no | exact | exact | exact | exact |
| igh | proj-world | no | no | no | exact | exact |
| eqc | proj-world | OFF 2.38e+04 m inv 2.38e+04 m | OFF 2.38e+04 m inv 2.38e+04 m | exact | exact | exact |
| gnom-south | proj-polar | no | exact | exact | exact | exact |
| tpers | proj-local | no | exact | no | exact | exact |
| nsper | proj-local | no | exact | no | exact | exact |
| 3031-wkt2 | form | no | no | exact | exact | exact |
| 3031-projjson | form | no | no | no | no | no |
| 3031-crs84 | form | no | no | exact | exact | exact |
| 102020-esri | form | no | no | exact | exact | exact |
| 3031-wkt1 | form | no | no | exact | exact | exact |

| engine | exact | off | refused |
|---|---:|---:|---:|
| proj4rs 0.1.10 (what core uses) | 16 | 2 | 17 |
| proj4rs 0.3.0 | 24 | 2 | 9 |
| terrio-crs 0.1.0 (crates.io) | 31 | 0 | 4 |
| terrio-crs main (9ca108f, 2026-10-28) | 34 | 0 | 1 |

The fallback feature changes nothing on these cases at main.

## 4. What terrio-crs would have covered

Compared with what core uses today (proj4rs 0.1.10), terrio-crs main adds:

- **Input forms wxylib already meets:** WKT1, WKT2, `OGC:CRS84` and ESRI
  codes. GeoZarr's `proj:wkt2`, CF's `crs_wkt` and GeoTIFF-derived WKT
  would resolve without a lookup table of our own. The CLI help says WKT2
  and PROJJSON wait on a PROJ-backed CRS; terrio-crs would provide WKT2
  without PROJ, and PROJJSON once the fix below lands.
- **Datum steps:** GDA94 to GDA2020 is exact (proj4rs is 1.5 m off,
  because it hubs through WGS84), and NAD83 to NAD27 resolves where
  proj4rs needs a grid it does not have.
- **Projections proj4rs 0.1.10 lacks:** polar laea at exactly
  `lat_0=-90`, CF rotated pole (`ob_tran`), ortho, sinu, eqearth, robin,
  igh, gnom, tpers and nsper, EASE-Grid 2.0, and ellipsoidal eqc (proj4rs
  is 24 km off at 42S).
- **Output:** `to_projjson()` and `to_wkt()`. Today `wxy-geozarr` refuses
  to write a CRS given as a PROJ string, because it has no `proj:` form for
  it; these would supply one.

proj4rs 0.3.0 closes much of the projection gap (polar laea, ortho, sinu,
eqearth, robin, gnom, tpers, nsper, EASE-Grid 2.0). It still takes no WKT,
PROJJSON or ESRI input, has no `ob_tran` or igh, and still hubs datums
through WGS84. Its move to `crs-definitions` 0.6 also loses EPSG:9354
(IBCSO polar stereographic), which 0.1.10 resolved.

The one case nothing passed: PROJJSON for EPSG:3031. terrio-crs main
refuses the axis `meridian` member that PROJ writes for polar CRSs
("unsupported PROJJSON: unsupported member 'meridian'"). That is a small,
specific fix to offer upstream.

## 5. What it costs

- **Footprint:** about 50 crates natively (58 with the fallback), against a few for
  proj4rs. terrio-crs embeds EPSG and ESRI tables.
- **A second engine:** rwarp's backend trait takes one implementation;
  wxylib would choose per build or per CRS. Keeping proj4rs as the small
  default and terrio-crs as the full one is the obvious split.
- **Pace:** terrio-crs main moved from 31 to 34 of these 35 cases in
  three days. Pin by revision and rerun this table at each check.

## 6. Reproduce

`scripts/crs_coverage/`: `make_cases.py` writes `cases.json` with PROJ's
answers; `harness/` is a Rust binary with a cargo feature per engine
(`p01`, `p03`, `tc`, `tc-fb`; terrio-crs main via a path or git override,
in a separate build because features unify); `judge.py` prints the grid
above from the `r-*.jsonl` result files.

## 7. Trial in core (2026-11-05)

wxy-warp now has a `crs` module that builds rwarp's `CrsTransform` from
either engine, and a `terrio-crs` cargo feature (off by default; also on
wxy-cli) that switches warp, points and zonal to terrio-crs 0.2.2. The
choice is made at build time, not by global state. `crs_pair_with` builds
either engine in one build, so the two can be compared side by side.
proj4rs stays the default, because it is small (39 crates in wxy-warp's
tree, against 76 with terrio-crs and 84 with its wbprojection fallback)
and because rwarp and the wasm builds use it.

What the trial measured:

- **This table, through wxy-warp.** `tests/crs_backends.rs` runs the 35
  cases above (cases.json copied to `tests/data`) through each compiled
  engine and gates each one on the cases it is known to pass. proj4rs
  0.3.0 gets 24 exact; terrio-crs 0.2.2 gets 34 exact, and the one miss
  is still the PROJJSON axis `meridian` member.
- **GDAL's own oracles.** The warp, points and zonal suites (GDAL
  3.14dev fixtures, wxylib/fixtures e203c85) pass on both engines, once
  two terrio-crs behaviours are handled in wxy-warp:
  1. **A point exactly at a pole is refused.** EPSG:4326 (lon, -90) to
     EPSG:3031 fails for every longitude, where PROJ gives (0, 0). On its
     own this failed 9 polar-to-4326 warp oracles (up to 36425 of 259200
     cells) and the polar point reads. wxy-warp works around it by
     approaching the pole from two opposite longitudes, 1e-10 degrees
     short, and taking the midpoint, which keeps a pole that sits on a
     cell edge on that edge. This is an upstream fix candidate; the
     workaround should go when it lands.
  2. **A WKT it cannot use parses.** `GEOGCRS["x"]` (no datum) is kept by
     `SpatialRef::parse_literal` and refused only when a `Transformer` is
     built. wxy-warp builds a transform to WGS 84 when it checks a CRS, so
     a bad definition is still refused before any data is read.
- **Speed.** One million EPSG:4326 to EPSG:3031 round trips take about
  0.5 s with either engine in a release build (about 2 M a second each;
  the ignored `speed` test in `tests/crs_backends.rs`). A datum step
  costs more and is not measured yet.
- **New inputs end to end.** With the feature, `wxy points` and
  `wxy zonal` take WKT1, WKT2, PROJJSON, `ESRI:` and `OGC:CRS84`; `wxy
  warp` takes those the GeoZarr writer can record (`AUTH:CODE`, WKT2,
  PROJJSON).

Open from the trial:

- Report the pole refusal and the PROJJSON `meridian` member to terrio
  (contact stays with Michael; frame it as conformance work).
- A third small ask for the same report: a public area of use. terrio-crs
  0.2.2 holds each CRS's area of use (west, south, east, north in degrees)
  on its crate-private `Def`, but `SpatialRef` has no accessor for it, and
  `to_wkt()` and `to_projjson()` write no `BBOX`. A public
  `SpatialRef::area_of_use()` would let wxylib infer default warp output
  extents as GDAL does, without a table of its own.
- Let `wxy warp` record a PROJ-string target by writing terrio-crs's
  `to_wkt()` as `proj:wkt2`, which proj4rs cannot do.
- Decide whether terrio-crs becomes the native default, with proj4rs kept
  for wasm. That waits on the pole fix and a timing with datum steps.


## 8. projicio (2026-12-09)

[projicio](https://github.com/GeoLang/projicio) is a pure-Rust port of
PROJ 9.9.0 (MPL-2.0, crates.io `projicio-core` 0.2.1, 2026-12-08); see
[geolang.md](geolang.md). The harness has a `pj` feature for it, and its
results are in `r-pj.jsonl`, so `judge.py` now prints a sixth column.

| engine | exact | close | off | refused |
|---|---:|---:|---:|---:|
| projicio 0.2.1 | 34 | 0 | 1 | 0 |

- **3031-projjson: exact.** The first engine in this table to read
  PROJ's PROJJSON for a polar CRS, axis `meridian` included.
- **geos-himawari: off 3.19 km** (inverse 3.36 km). A `geos` PROJ string
  without `+sweep=x` runs as Sweep X; geos-goes, which has `+sweep=x`, is
  exact. Cause and report draft in geolang.md section 3.4.
- Every other case is exact, including the datum steps, `ob_tran`, igh,
  tpers, nsper, ESRI:102020 and the WKT forms.

Checked outside the table: EPSG:4326 `(lon, -90)` to EPSG:3031 gives
exactly `(0, 0)` (the terrio-crs pole workaround in section 7 would not be
needed), and `to_projjson()` writes the area of use as `bbox` (the third
terrio-crs ask in section 7). Trying projicio as a third `CrsBackend` in
wxy-warp is geolang.md section 5 item 3.
