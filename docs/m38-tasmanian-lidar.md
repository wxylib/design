# m38: Tasmanian lidar, where it is and how to reach it

Status: musing, 2026-12-08; pilot project and home decided (section 8). A survey of lidar holdings for Tasmania, how
each can be read, whether it can be re-hosted, and a staged plan. Nothing
is built from it; the pilot in section 7 becomes work only if chosen.
Numbers and the figure come from `scripts/m38_tas_lidar.py`; the access
checks that need hosts a cloud session cannot reach are in
`scripts/m38_probe.py`.

## 1. Summary

What is the best source of lidar for Tasmania, what does it hold, and
should it be read where it is, re-hosted, or copied?

Almost all airborne lidar over Tasmania is held by Land Tasmania (with
Sustainable Timber Tasmania, the former Forestry Tasmania, as the
largest contributor) and distributed through Elvis, the national
elevation portal run by Geoscience Australia for ICSM. Land Tasmania's
own coverage index lists 50 projects in 228 polygons, flown 2008 to
2024, covering 69 % of the land area at 1 to 10 nominal pulses per
square metre. The point clouds are 1 km LAZ 1.4 tiles. None of them can
be read in place: Elvis is an order system that emails a zip, and its
storage is not open to anonymous range reads. The 2022 to 2024 captures
(10 % of land, densest) list no download route at all.

Derived rasters are in better shape. The statewide 2 m DEM is already a
range-readable COG on Source Cooperative, the LiDAR indexes are already
GeoParquet in the LIST mirror there, and the statewide 2 m canopy height
and slope grids sit as plain zips on the LIST open data folder.

So the point clouds are the gap. The recommendation is: index first
(one tile catalogue, no bytes), then a one-project COPC pilot on Source
Cooperative after asking Land Tasmania, then the derived 2 m grids as
COG, and a full COPC mirror only if the pilot is used. Once a COPC copy
exists it is already virtual (m08 section 3): its hierarchy is the byte
table, so no harvest or refs store is needed for points.

## 2. The holdings

| Source | What | Years | Density | Format | Licence | Access |
|---|---|---|---|---|---|---|
| Land Tasmania via Elvis | Classified point clouds and 1 m DEMs, 44 projects | 2008-2021 | 1-10 pulses/m2, mostly 2-4 | LAZ 1.4 (older LAS 1.2) in 1 km tiles; DEM GeoTIFF / ASCII grid | Per dataset; Elvis presents its holdings as Creative Commons, the LIST as CC BY 3.0 AU (verify per record) | Web order, emailed zip, 15 GB per request |
| Land Tasmania, recent | Point clouds from 20 projects (Hobart City, South East Coast, Franklin and Weld rivers, ...) | 2022-2024 | 4-10 pulses/m2 | 1 km LAZ 1.4, PDRF 6, GDA2020 MGA55, AHD and ellipsoidal heights (project reports) | Not stated | Index lists no download; project reports on the LIST public folder; ask Land Tasmania |
| LIST open data | Statewide 2 m canopy height (CHM_2M), 2 m slope, 25 m DEM, contours | to 2025 | derived | GeoTIFF inside zips (CHM and slope 26 GB each) | CC BY 3.0 AU | Plain HTTPS folder of zips |
| Source Cooperative, `alexgleith/tasmania-dem-2m` | Statewide 2 m DEM (65 % lidar, rest 10 m from contours) | 2021 release | derived | One COG, 95 GB, LZW, 512 blocks, 10 overviews, EPSG:28355, AHD | CC BY 3.0 AU | Anonymous range reads |
| Source Cooperative, `mdsumner/thelist-opendata` | The seven LiDAR index layers as GeoParquet, 25 m DEM as COG | 2026-09 crawl | index | GeoParquet 1.1, COG | CC BY 3.0 AU | Anonymous range reads |
| Geoscience Australia | 5 m national DEM (bare earth from 2001-2015 lidar), the 2013 Tas coastal capture inside Elvis | to 2015 | derived | GeoTIFF | CC BY 4.0 | Elvis, WCS |
| TERN, Warra SuperSite | Terrestrial scans, 1 ha plot, 93 scans (Riegl VZ-2000i) | 2023 | very high | COPC LAZ 1.4 per scan, RiSCAN project | TERN default CC BY 4.0 (verify) | HTTPS folder on data.tern.org.au |
| TERN / Airborne Research Australia | Airborne scan of Warra (Riegl Q560 and Q680i) | about 2015 | 100-200 points/m2 reported | not found published | - | Not found |
| Australian Antarctic Data Centre | Drone lidar of the Macquarie Island isthmus (Riegl miniVUX); Macquarie is outside the 2 m DEM | 2024-25 | drone | point cloud, DSM, orthomosaic | CC BY 4.0 | AADC record, DOI 10.26179/w02g-at42 |
| Hydro Tasmania, TasNetworks, councils | Catchment and corridor captures | various | - | - | Not open | Index only (Hydro's index is on the LIST) |

Open cloud copies of any Tasmanian point cloud: none found. No COPC or
EPT of Australian airborne lidar turned up on AWS Open Data, Source
Cooperative or OpenTopography; the national holdings elsewhere that do
publish COPC (USGS 3DEP via Planetary Computer, IGN LiDAR HD, NRCan
CanElevation, LINZ via `nz-elevation`) are the model.

The national specification has moved: ICSM's Australian Airborne LiDAR
Acquisition Specification version 2.0 (endorsed July 2025) keeps LAS 1.4
R15 as the mandatory deliverable and lets the contracting authority add
COPC "to support user discovery and access efficiencies". New captures
may therefore arrive with COPC beside the LAS, if Land Tasmania asks for
it.

## 3. What the index says

![Land Tasmania LiDAR projects by capture era, and area by year](img/m38-coverage.png)

The index layers come from the LIST mirror as GeoParquet, read with
GDAL over HTTP. `lidar_index_all_projects` has one polygon per project
area with year, sensor, nominal pulse density, accuracy and a download
field.

- 50 projects, 228 polygons, 2008 to 2024, all marked completed.
- Over the 69,194 km2 of the 29 municipalities: 47,977 km2 (69 %) has
  lidar from some year; 44,609 km2 (64 %) is in polygons whose download
  field points to Elvis.
- By era, as unions over land: 2008-2012 18 %, 2013-2016 32 %,
  2017-2020 19 %, 2021-2024 10 %. Forestry 2013 (11,957 km2) and Flood
  Recovery 2019 (12,390 km2) are the two large blocks.
- Density rises with time: 2-3 pulses/m2 before 2016, 4 in the flood
  recovery work, 8-10 in most 2023-24 projects.
- 43 polygons list no download: every project from 2022 on, plus Mineral
  Resources Tasmania 2008.
- The west and south-west wilderness is the main gap; the 2023-24
  projects begin to fill it (Franklin, Weld, Maxwell, Precipitous Bluff,
  Tyndall Range).

Volume, as an estimate: the polygons hold about 203 billion nominal
pulses (area times pulse density, overlaps counted). At 1.5 to 2.5
stored points per pulse (multiple returns and flight line overlap) and 5
to 7 bytes per LAZ point, the whole holding is 1.5 to 3.5 TB of LAZ.
COPC is LAZ with a different point order, so a COPC copy is about the
same size. This needs one real tile to pin down (section 6, probe step
5).

## 4. Access, source by source

**Elvis.** The supported route is the web map: draw an area, pick
datasets, give an email address, receive a link to one zip (15 GB per
request). The web app is backed by a JSON catalogue
(`api.elevation.fsdf.org.au/elevation/downloadables?polygon=<WKT>`) that
returns each tile's file name, size and URL. It is undocumented, a
third-party report says it expects the web app's headers, and the NSW
files it points at are in a requester-pays S3 bucket. Whether the
Tasmanian files sit in a similar bucket is not known from here. Either
way, nothing about Elvis is anonymous range access, so the point clouds
cannot be read in place by wxylib, PDAL or a browser.

**LIST open data.** A plain HTTPS folder of zips. GDAL reads inside a
zip over HTTP (`/vsizip//vsicurl/`), but a deflated member must be
decompressed from its start, so the 26 GB CHM and slope grids are not
usefully range-readable as published. The LIST public folder also holds
a PDF report for every recent project (density, datum, classification,
tiling).

**Existing COGs on Source Cooperative.** The 2 m DEM and the 25 m DEM
read in place today; `gdalinfo` on the 2 m DEM over HTTP returns its
full structure (457,618 x 284,791, 10 overviews) in seconds. This is the
ground surface a point pipeline samples against (P2 below).

**TERN.** Checked by the probe: the Warra 2023 listing is open (95
single-scan COPC files under `Processed_Data/`), the files need a TERN
API key (401 without, `X-Api-Key` header with), and with the key they
answer range requests (206). One scan: 23,679,252 points, LAS 1.4 PDRF
7, scale 0.25 mm, COPC info VLR present, no CRS, and bounds within about
400 m of the origin: each scan is in the scanner's own frame, so the
scans need the RiSCAN registration before they share coordinates. This
is the one Tasmanian lidar already readable in place, with a key, and a
natural case for the R1 sensor-frame rung of m08 section 2.

**Probe results for the other hosts.** Run from a machine outside the
cloud allowlist (2026-12-08): the LIST public folder and the Elvis
catalogue both answer 403 to scripted requests, with or without a named
User-Agent. Elvis is therefore order-only for scripts, and the tile
catalogue (option B) is built from one Elvis order's file list per
project rather than from the catalogue endpoint.

**Elvis orders, measured (2026-12-08).** An order is delivered as a
public object `https://elvis-downloads.s3.amazonaws.com/DATA_<n>.zip`,
anonymous and range-readable, so its member list and headers can be read
in place before anything is downloaded. Two orders over Hobart:

- The Geoscience Australia group (DATA_101768, 2.25 GB): 212 tiles of
  MountWellingtonRiverDerwent2010 and 23 of GreaterHobartLiDAR2013,
  under `Geoscience Australia/Point Clouds/Orthometric/`. Each tile is an
  inner zip, deflated around one `.laz` (deflate makes it slightly
  larger), so those LAZ bytes are not addressable in place.
- The Tasmanian group (DATA_101853): `TAS Government/Point
  Clouds/AHD/HobartCity2024-C1-AHD_5265248_GDA2020_55.laz` stored
  uncompressed in the outer zip, plus the project report under
  `metadata/`. Hobart City 2023/24 is therefore on Elvis, although the
  LIST index lists no download for it; GDAL reads the LAZ header through
  `/vsizip//vsicurl/`.

One Hobart City tile, 1 km square: 85,072,265 points in 811 MB (9.5
bytes per point), LAS 1.4 PDRF 7 (RGB), scale 1 mm, GDA2020 MGA55 with
AHD from AUSGeoid2020. 63 % of the points (53,989,263) are class 12,
overlap; ground (class 2) is 8.4 M, high vegetation (5) 16.4 M,
buildings (6) 1.5 M. Nominal density is 10 pulses/m2, stored density
85 points/m2. PDAL `writers.copc` made a 869 MB COPC (+7 %) in 4 min 44 s
with the same count and bounds; the root hierarchy page is 114 KB. So
recent projects are about ten times denser than section 3's estimate
assumed (the whole Hobart City project is near 16 GB), and COPC costs a
little space rather than saving it.

**The source stores.** The web app's catalogue response names each
tile's source object. Tasmanian holdings are in `s3://tas-elvis`
(`elevation/lidar/z55/<survey>/<survey>-C1-AHD_<tile>_GDA2020_55.laz`,
`elevation/1m-dem/z55/<survey>/...tif`, and the statewide 2 m DEM under
`elevation/2m-dem/z55/mosaics/`); Geoscience Australia's are in
`s3://ga-elvis` (`elevation/lidar/ausgeoid/z55/...zip`, 1 m DEMs, the
SRTM 1 second COGs, aerial photography); NSW's are in `s3://nsw-elvis`.
All are in ap-southeast-2 and flagged requester-pays: S3 answers
anonymous requests with "Anonymous users cannot invoke requests against
Requester Pays buckets". Requester-pays is not open access, though. A
fresh IAM user in another account, with its own policy allowing
`s3:ListBucket` and `s3:GetObject` on these buckets, gets a bare
"Access Denied" for a ranged GET of a published Hobart City key with
the requester-pays flag (2026-12-08), the form S3 gives when the
bucket's own policy does not grant a cross-account caller. The buckets
are therefore private to Geoscience Australia; Elvis reads them with its
own role (the catalogue's thumbnail links are presigned by temporary
`ASIA...` credentials carrying `x-amz-request-payer=requester`) and
delivers copies as order zips.

So the bytes cannot be read in place from the source today. What is
public is the catalogue entry per tile (source key, name, size,
last-modified date, WGS84 bbox) and, per order, an anonymous
range-readable delivery zip whose Tasmanian LAZ members are stored
uncompressed. The index of section 6 B can carry the source keys and
catalogue facts now, with an order route; reading in place from the
source needs one change by Geoscience Australia: a bucket policy that
grants `s3:GetObject` and `s3:ListBucket` to any principal, which with
requester-pays already set costs them nothing.

## 5. Re-hosting rights

The LIST data is CC BY 3.0 AU, and Land Tasmania asks for
`"<dataset name>" from theLIST (c) State of Tasmania`. CC BY allows
redistribution and format change with attribution, and two re-hosts
already stand on that basis: the 2 m DEM COG and the LIST open data
mirror, which states that Land Tasmania does not endorse it.

For the point clouds the licence is stated per dataset in Elvis, not in
one place. Most Land Tasmania and Sustainable Timber Tasmania projects
are presented as open; the 2022-24 projects have no published licence
yet; Hydro Tasmania's are not open. Before a bulk point mirror, record
each project's licence from its Elvis or LIST metadata record in the
tile catalogue (a `licence` column), mirror only CC BY projects, and
tell Land Tasmania. Asking also opens the better outcome: Land Tasmania
publishing COPC itself, which ICSM 2.0 now names.

## 6. Options

**A. Read in place.** Not possible for point clouds today; possible for
the DEMs. Costs nothing, gives nothing for points.

**B. Tile catalogue only (preferred).** One GeoParquet of every Tasmanian point tile:
project, year, tile id, footprint, size, source URL, horizontal CRS,
vertical datum, density, licence, plus the project report link. Built
from the Elvis catalogue (polygon queries over the index footprints) and
the LIST index. No bytes held. Users still order from Elvis, but they
know exactly which tiles to order, and wxylib has a planning surface
(which tiles does this polygon need, at what density, which era).

**C. COPC pilot.** One project converted with PDAL `writers.copc` and
published on Source Cooperative with a manifest keyed by (source tile,
etag or checksum), the pattern of the LIST mirror. Candidates: Hobart
City 2023/24 (20 km2, 10 pulses/m2, recent, urban), or Mount Wellington
2011 (362 km2, sparse, a familiar test area). A few GB.

**D. Derived grids as COG.** Add CHM_2M and SLOPE_MAP_2M to the LIST
mirror as COG (they were skipped only for zip size), and keep the 2 m
DEM pointer. About 50 GB of source; COG with a predictor and ZSTD is
likely smaller.

**E. Full COPC mirror.** Every CC BY project, 1.5 to 3.5 TB, one COPC per
source tile, with the catalogue of B as the index. Only after C shows
use and Land Tasmania has been told.

**F. Ask upstream.** Ask Geoscience Australia to open the bucket
policy of `tas-elvis` and `ga-elvis` to any principal (they are already
requester-pays, so readers pay), and raise COPC with Land Tasmania,
pointing at ICSM 2.0 and at the existing mirrors.

| Option | We get | It costs | If we did not |
|---|---|---|---|
| B catalogue | A tile-level map of what exists, density and licence; a planner input; the order list for any area | One harvest script, a few MB of Parquet, repeat when Elvis changes | Users draw boxes in Elvis and discover coverage by download |
| C pilot | A real Tasmanian COPC for P1-P3 (section 7), a measured bytes-per-point, a browser demo over local data | A few GB on Source Cooperative, one Elvis order, a manifest | The point stages test on autzen only, far from the data that matters here |
| D derived grids | Canopy height and slope readable in place, statewide | About 50 GB, an extension of the existing mirror pipeline | Each user downloads 26 GB zips to read one window |
| E full mirror | Tasmania joins the national COPC holdings of other countries | 1.5-3.5 TB storage and egress on a community host; keeping in step with new projects | Points stay behind the order form |
| F upstream | The source fixes it for everyone | Correspondence, no control of timing | Mirrors carry the load indefinitely |

## 7. Plan, and where wxylib uses it

1. Run the probe on a machine that reaches the hosts: confirm the Elvis
   catalogue answers, where the Tasmanian files live, whether they take
   range requests, whether TERN's COPC reads in place, and one real
   bytes-per-point.
2. Build the catalogue (B) as GeoParquet, published with the LIST
   mirror. If the catalogue endpoint refuses scripted use, build it from
   one Elvis order's file list per project instead.
3. Ask Land Tasmania (F), mentioning the planned pilot.
4. Pilot (C) for one project; add the derived grids (D) to the LIST
   mirror in the same pass.
5. Decide on E with the pilot's numbers.

The m08 point stages then have a home dataset:

- **P1 read**: the pilot COPC through `las` (CopcReader) against PDAL
  `readers.copc`; a browser read through `copc-streaming`.
- **P2 sample a COG at points**: lidar ground points against the 2 m
  DEM COG, both in place on Source Cooperative (oracle
  `filters.colorization`); the residual is itself a product (where the
  DEM came from contours rather than lidar it shows).
- **P3 binning**: points to a 2 m grid compared with the published 2 m
  DEM and canopy height (oracle `writers.gdal` with `binmode`).

Datum care, recorded once: pre-2020 projects are GDA94 MGA55
(EPSG:28355) and AHD; recent ones are GDA2020 MGA55 (EPSG:7855) with AHD
and ellipsoidal sets; ICSM 2.0 also allows AVWS heights. Mixing eras
needs the GDA94 to GDA2020 shift (about 1.8 m) and AUSGeoid2020; the
catalogue carries both CRS fields per tile.

## 8. Decided and open

Decided (2026-12-08):

- **Pilot project: Hobart City 2023/24** (20 km2, 10 pulses/m2, RIEGL
  LMS-Q1560, GDA2020 MGA55 with AHD and ellipsoidal sets). Its index
  entry lists no download route, so the tiles come from Elvis if they
  have reached it, otherwise from Land Tasmania on request, and its
  licence is confirmed before anything is published.
- **Home: the `banksia` collection on Source Cooperative**
  (`source.coop/mdsumner/banksia`, openly licensed Australian spatial
  data from state custodians, joined nationally where states publish the
  same kind). Lidar becomes one more dataset folder there, so the layout
  follows banksia's conventions rather than the LIST mirror's:

      lidar/README.md                       sources, licences, attribution, reading
      lidar/state=TAS/<project>/<tile>.copc.laz
      lidar/tiles.parquet                   the section 6 B catalogue: one row per
                                            tile, held or not (footprint, project,
                                            year, density, CRS, vertical datum,
                                            licence, source URL, size, checksum)
      manifest/harvest.csv                  one row per converted source tile
      stac/                                 one collection, one item per tile
                                            (pointcloud extension)

  banksia's single-CRS rule (GDA2020) holds natively for the pilot
  (EPSG:7855 plus AHD); points are not reprojected. Older GDA94 projects,
  if mirrored later, keep their native CRS in the file and state it in
  the catalogue, because reprojecting a point cloud rewrites every
  coordinate and loses the source's quantisation. That exception is
  written in the dataset README. A `state=` partition leaves room for
  other states' open lidar later.

Open:

- Licence of each 2022-24 project, and whether they will reach Elvis.
- Whether the Sustainable Timber Tasmania projects carry any condition
  beyond attribution.

## Sources

- Land Tasmania LiDAR indexes via the LIST mirror:
  https://source.coop/mdsumner/thelist-opendata (GeoParquet of
  `LIDAR_INDEX_*` from https://listdata.thelist.tas.gov.au/opendata/data/)
- Tasmania 2 m DEM COG: https://source.coop/alexgleith/tasmania-dem-2m
- Elvis: https://elevation.fsdf.org.au/ ; Geoscience Australia,
  https://www.ga.gov.au/scientific-topics/national-location-information/elvis-elevation-information-system
- Land Tasmania elevation data:
  https://nre.tas.gov.au/land-tasmania/aerial-photography/elevation-data
- LiDAR project reports (for example South East Coast 2024, Weld River
  2023): https://listdata.thelist.tas.gov.au/public/outgoing/LiDAR/LiDAR_Project_Reports/
- ICSM Australian Airborne LiDAR Acquisition Specification 2.0:
  https://www.anzlic.gov.au/sites/default/files/files/ICSM%20Australian%20Airborne%20LiDAR%20Specification_Ver2_20Jun25%20%281%29.pdf
- TERN Warra terrestrial lidar 2023:
  https://portal.tern.org.au/metadata/29e63c23-781f-4d62-a2e2-e130464c15c1
- TERN Warra airborne campaign: https://www.tern.org.au/news/value-of-airborne-infrastructure-soars-sky-high/
- AADC Macquarie Island isthmus survey: https://researchdata.edu.au/survey-orthomosaic-digital-island-isthmus/4051416
- Hydro Tasmania LiDAR index: https://data.gov.au/data/dataset/hydro-tasmania-lidar-index
- Elvis catalogue endpoint, as used by a third-party pipeline:
  https://github.com/minhdev2003/Sydney-Trees/blob/HEAD/pipeline/steps.py
