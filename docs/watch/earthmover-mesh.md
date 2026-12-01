# Watch: Earthmover's scientific data mesh

Status: tracking note, 2026-12-01. Checked at the monthly landscape
refresh, with the rest of [04 landscape](../04-landscape.md) section 3.
Source: the post
[A reference architecture for the scientific data mesh](https://www.earthmover.io/blog/scientific-data-mesh)
(Earthmover, 2026-11-30), and the post it builds on for virtual chunk
security,
[Virtual chunks that just work, but securely](https://www.earthmover.io/blog/secure-virtual-chunks)
(Earthmover, 2026-06-10).
Context: [bytes in place and the commit test](../commit-criteria.md),
[m16](../m16-versioned-byte-ref-table.md) (versioned refs),
[m17](../m17-self-describing-stores.md) (store description contract),
[m29](../m29-vrt-reimagined.md) (VRT reimagined),
[m32](../m32-byterefs-position.md) (byterefs position), and `wxy-refs`
in wxylib/core at `cf9ac14`.

## 1. Summary

1. **The post is a reference architecture, not a new format.** A data
   mesh is the lakehouse (open formats and a catalog on object storage)
   spread across many owners, accounts and clouds, with each domain team
   keeping its data and publishing it as a product. The four layers are:
   object storage in each team's own account; Icechunk for arrays and
   Iceberg for tables; a federated catalog (Arraylake) as the control
   plane; and several front doors over the same catalog (web app, Python
   and open APIs, Earthmover Compute speaking SQL, OGC EDR, WMS and
   OPeNDAP, and an MCP server for agents).
2. **The open and the proprietary split cleanly.** Layers 1 and 2 are
   open (object storage, Icechunk, Iceberg, an Iceberg REST catalog that
   DuckDB, Spark, Polars, Trino and Snowflake read without special
   connectors). Layers 3 and 4 are the product: the catalog, the
   permission model, credential vending, cross-tenant "exchanges", and
   Compute.
3. **Zero-copy ingest is central, and framed as migration.** Virtual
   chunks (byte ranges inside NetCDF, HDF5, GRIB and TIFF) bring an
   archive into the mesh without copying it. The post presents native
   chunks written alongside them as "incremental migration to fully
   cloud-native workflows". The source files are a starting point, not
   the lasting form.
4. **Virtual chunks are the security edge case.** A virtual chunk is a
   pointer to bytes elsewhere, so anyone who can write a store can point
   it at data they cannot read and fetch it through whoever reads the
   store. Open-source Icechunk answers with virtual chunk containers
   (VCCs): the writer declares the allowed location prefixes, and the
   reader must authorize each one, with credentials, at open time.
   Arraylake moves that to the control plane: an admin approves a bucket
   as a virtual chunk source, and the service checks locations before it
   issues storage credentials. It does not trust the store's own config.
5. **Arrays and tables are peers under one catalog.** The argument is
   that table-only mesh tools (Unity Catalog, Snowflake Horizon) flatten
   tensors at a cost, so a scientific mesh needs both kinds side by side
   with one permission model.
6. **Exchanges carry a listing contract.** A dataset is shared across
   organizations as a listing with a description, README and license; the
   subscriber sees it as a read-only repository in its own catalog.

## 2. What it confirms

- **Bytes in place is the mainstream position.** The post's layer 2 is
  the bytes-in-place stance under another name: leave the archive where
  it is, put a byte-range index over it, read through that. Nothing in
  the post asks wxylib to change course, and commit criterion 4 (no new
  file format) is the right one for a world where Icechunk and Iceberg
  are the named open layers.
- **The read path has no server in it.** "Reads stream bytes directly
  from the cloud bucket to the compute engine with no database server in
  the hot path." The catalog is a control plane only. That is how every
  wxylib reader already works (`wxy-refs`, the web pages, the m31
  planner), and it is why a mesh built this way stays readable by tools
  that are not the vendor's.
- **The live stores are already a small mesh without a control plane.**
  The BRAN and GHRSST multi-view stores read bytes from NCI THREDDS,
  source.coop, an AADC keyed S3 endpoint and the Pawsey mirror: four
  owners, four access models, no copies. The byterefs `sources` table and
  its remap rules are the federation glue, and they work with no catalog
  service. The post's public-sector example (line offices on different
  clouds, holdings invisible to each other) describes the same situation
  at agency scale.

## 3. Where wxylib differs

| Point | The post | wxylib's position | Why it matters |
|-------|----------|-------------------|----------------|
| What the source files are | a starting point; native chunks replace virtual ones over time | the lasting form; the table and views are projections of them (m13, m29) | Byte-identical reads against GDAL on the original files stay possible forever only if the files remain canonical. The oracle harness (m27) depends on that |
| Where references live | inside Icechunk manifests | in a flat byterefs table, with Icechunk as one rendered view (m16, m32) | Flat rows join to catalogs and to each other; a table is an Iceberg candidate in its own right (section 4.3) |
| Who authorizes sources | the reader (open Icechunk) or the control plane (Arraylake) | nobody yet (section 4.1) | The one gap this note finds that needs code |
| Catalog | Arraylake, proprietary | none of its own; join to STAC or another catalog (m29 "joins with catalogues") | wxylib should stay catalogable, not become a catalog |

## 4. What to take from it

### 4.1 Source authorization in `wxy-refs`

`wxy-refs` follows every source path a table names. In
`crates/wxy-refs/src/table.rs`, `resolve` and `resolve_url` apply the
remap rules, then take any `scheme://` path as-is, and turn an absolute
path into a `file://` URL, even when the table itself was read from
`https://` or `s3://`. S3 sources are read with whatever `AWS_*`
credentials are in the environment (`location.rs`, `s3_from_env`). So a
table fetched from a URL can make `wxy` read a local file or a private
bucket the caller's credentials reach, and return those bytes as array
values. This is the attack the VCC design exists to stop.

For a command-line tool run on a table the user chose, the risk is small.
It becomes real the moment `wxy-refs` runs behind a service (a tile or
EDR endpoint over byterefs tables), or
reads tables it did not choose (a catalog crawl). The browser build is
already safe, since a page cannot read local files.

Proposed, not built:

1. A reader option listing allowed source prefixes, the same shape as
   Icechunk's `authorize_virtual_chunk_access`: a map from URL prefix to
   credentials (or anonymous).
2. Defaults that refuse a source outside the table's own scheme and
   authority unless allowed: no `file://` sources from a remote table, no
   ambient `AWS_*` credentials for a bucket other than the table's own.
3. The table's remap targets as the natural list to authorize. A remap
   row is already a named prefix; a reader can show the user the targets
   and ask for credentials per prefix, which is what a VCC is.
4. A fixture with a hostile table (absolute local path, a second bucket)
   in wxylib/fixtures, with the expected refusals.

### 4.2 Declared source prefixes in byterefs

The m32 meeting choices should add one item: should a byterefs table
declare the set of source prefixes it reads from, as Icechunk declares
VCCs? Today the remap rules do this for prefixes that are remapped, but a
table with verbatim paths declares nothing, so a reader has to scan
`sources.parquet` to learn what it is about to touch. A short
`containers` list in `arrays.json` (prefix, optional name, anonymous or
keyed) costs nothing, maps one-to-one onto Icechunk VCCs when the table
is rendered to Icechunk, and gives 4.1 its allowlist without a scan.

### 4.3 Iceberg as a home for the table

The post names Iceberg as the open table format of the mesh, read through
a standard REST catalog by DuckDB, Spark, Polars and Trino. m16 measured
Lance, fragments and Icechunk, and the review of m16 asked for Delta
before DuckLake. A byterefs table is an ordinary table, so registering
`refs_<array>.parquet` and `sources.parquet` as Iceberg tables would put
the refs themselves into any mesh catalog, beside the arrays they
describe, with history for free. Add Iceberg to the next round of m16
measurements; do not adopt it before then.

### 4.4 The listing contract and m17

The exchange listing (description, README, license, a read-only
repository on the subscriber side) is close to the m17 store description
(`store.json`, with optional `producer` and `created`). m17 has no
license or README field. Add both as optional keys when m17 is next
revised, so a published byterefs store carries what a listing needs.

## 5. What not to take

- **A catalog or permission service.** That is the commercial layer and
  the hard part to get right; the post says as much. wxylib stays at
  layers 1 and 2 plus readers.
- **Native chunks as the end state.** The commit test reads the original
  bytes; converting is a separate choice for a separate producer.
- **The front-door list as scope.** EDR, WMS and OPeNDAP endpoints are
  services. The m25 VRT engine and m31 planner are the reusable parts a
  service would sit on; building the service is out of scope.

## 6. Verdicts

| Item | Verdict |
|------|---------|
| Arraylake, exchanges, Compute | **watch** (unchanged in 04 section 3) |
| Virtual chunk containers as a security model | **align**: copy the reader-authorizes shape into `wxy-refs` (4.1) |
| Declared source prefixes in byterefs | **raise** at the implementers' meeting (4.2) |
| Iceberg for byterefs tables | **measure** in the next m16 round (4.3) |
| License and README in m17 | **adopt** at the next m17 revision (4.4) |

## What do we get, what does it cost, what if we didn't

- **Get.** A closed hole before any service reads byterefs tables; a
  table that drops into an Iceberg catalog; a store description that
  carries a listing.
- **Cost.** One reader option and a fixture (4.1); one optional key in
  the table (4.2); one measurement round (4.3); two optional fields
  (4.4).
- **If we didn't.** The first server over `wxy-refs` could be made to
  read local files or private buckets for anyone who can hand it a table,
  and published byterefs stores would stay invisible to the catalogs the
  rest of the field is converging on.
