# hephaestus trial: a map and a Hovmoller on one longitude scale

Throwaway trial for [watch/hephaestus.md](../../docs/watch/hephaestus.md).
A GHRSST MUR map (lon by lat, one day) and a Hovmoller (lon by day at
42 S) share the hephaestus scale `lon`. The Hovmoller's time axis is the
scale `day`, and the map shows the day at the centre of that scale, so
the map follows the Hovmoller in time as well.

Each step of a scripted interaction changes one scale with
`PlotComposition::update_scale`, as a pan or zoom on either panel would.
A listener then reads the domains back, keeps the map's aspect by
updating its `lat` scale, plans the reads, fetches only the chunks not
already held, redraws each panel's image from its plan, and renders a
frame.

- Day list: the published GHRSST mdim VRT (`ghrsst-mur-v2.vrt`), the
  `_analysed_sst.tif` source of each day.
- Map reads: `rwarp::view::plan_view` (rwarp `f809e19`, 0.5.5),
  `Need::Area`, `drop_covered` off; each screen pixel is drawn from the
  finest planned chunk that holds it.
- Hovmoller reads: the per-axis rule proposed in m36 (not in rwarp yet):
  the level from longitude per pixel, a nearest-day stride on time.
  Each (day, level, lon column) reads one 512 x 512 tile and keeps the
  row at 42 S.
- Reader: a minimal COG reader (header, ZSTD + predictor 2), range reads
  cached on disk.
- Render: hephaestus `17f4090` (0.6.1) with `svg` + `png` only, then
  resvg to PNG; the cloud session has no GPU for the Vello backends.

| File | What |
|---|---|
| `src/main.rs` | Composition, scripted steps, listener, planners, drawing |
| `src/cog.rs` | COG header and tile reader with a range cache |
| `steps.json` | One record per step: domains, plan, chunks planned / held / fetched, bytes, seconds (cold cache, 2026-12-31) |

Run:

```sh
SOURCE_COOP_MIRROR=https://s3.us-west-2.amazonaws.com/us-west-2.opendata.source.coop/ \
  cargo run --release -- out     # frames out/frame-*.png, out/steps.json
```

`SOURCE_COOP_MIRROR` is only needed where data.source.coop is blocked
(as in the cloud session). `Cargo.lock` pins `graphe` 0.3.0: with 0.3.1
the hephaestus git build fails, because graphe 0.3.1 brings agalma 0.3
next to hephaestus's agalma 0.2.

Results (cold cache, 2024-01-01 to 2024-04-30, panels about 1030 x 430 px):

| Step | Change | lon | Map plan | Map MB | Hovmoller plan | Held | Hov MB |
|---|---|---|---|---|---|---|---|
| 0 | start | -180..180 | 6 chunks, level 5 | 0.57 | level 5, 3 cols x 121 days | 0 | 67.5 |
| 1 | zoom on map | 100..180 | 15, level 2 | 3.12 | level 2, 5 x 121 | 0 | 155.9 |
| 2 | zoom on map | 140..165 | 6, level 1 | 1.48 | level 1, 3 x 121 | 0 | 77.0 |
| 3 | pan on Hovmoller | 150..175 | 6, level 1 | 0.48 | level 1, 3 x 121 | 242 | 29.0 |
| 4 | zoom time on Hovmoller (Feb) | 150..175 | 6, level 1 (new day) | 0.74 | level 1, 3 x 29 | 87 | 0 |
| 5 | pan time on Hovmoller (Mar) | 150..175 | 6, level 1 (new day) | 0.66 | level 1, 3 x 29 | 87 | 0 |

336 MB in all, 98% of it Hovmoller tiles of which one row in 512 is
used. Seconds per step (in `steps.json`) include the 128 KB header read
of each new day's COG.
