# Watch: hephaestus (shared-scale plot renderer, Posit)

Status: tracking note and throwaway trial, 2026-12-31, for hephaestus
0.6.1 at commit `17f4090` of
[posit-dev/hephaestus](https://github.com/posit-dev/hephaestus)
(the rendering engine of ggsql). Rust, MIT, pre-1.0; Vello and
sparse-strip GPU backends, WebGL2, SVG and PDF output, a wasm client on
npm (`hephaestus-wasm`) and an SVG-only one (`hephaestus-svg-wasm`).
Prompt: a public post by its author showing two plots that pan together
because they use the same scales, with the note that a scale is inert
and an axis, legend or panel declares pan/zoom capabilities that update
it, so a plot with no interaction of its own still follows.
Sources: the repository (README, CHANGELOG, `src/plot/composition.rs`,
`src/plot/scale`, `crates/hephaestus-wasm/src/lib.rs`) and the trial in
[measurements/hephaestus-trial](../../measurements/hephaestus-trial/).
Context: [m36](../m36-visualizer-primitives.md) (visualizer primitives,
two-way contract), [m31](../m31-view-chunk-planner.md) (view-to-chunk
planner).

## 1. Summary

1. **Shared scales are the m36 primitive-to-model message in a
   different shape.** m36 says the plot tells the data side its visible
   extent and cells per pixel on each spanned axis. In hephaestus the
   extent is the scale's domain, held once by name in the composition;
   every plot that binds the name uses it, and `update_scale` marks all
   of them dirty. A data source that listens to a scale gets the extent
   for every panel at once.
2. **The released code has no pan or zoom yet.** No axis, panel or
   legend capability exists in 0.6.1 or at `17f4090`, and the wasm
   client renders saved `.hep` documents (render, resize, pick) with no
   scale API. The trial drives the scale itself with `update_scale`.
3. **The trial works as intended.** A GHRSST MUR map and a Hovmoller at
   42 S share the scale `lon`; the map shows the day at the centre of
   the Hovmoller's `day` scale. Six scripted steps (two zooms on the
   map, a pan on the Hovmoller, a zoom and a pan in time) each re-plan:
   rwarp::view for the map, the m36 per-axis rule for the Hovmoller.
   Panning by 10 degrees kept 242 of 363 Hovmoller chunks and 4 of 6
   map chunks; zooming in time read nothing new for the Hovmoller.
4. **The Hovmoller dominates the bytes, as m36 predicted.** 329 of
   336 MB over the six steps were Hovmoller tiles, of which one row in
   512 is used. A time-major copy or a held view is still the answer
   for long Hovmollers, not the renderer.
5. **Linking beyond equal scales is host code.** The map's latitude
   (kept to the panel's aspect) and its day (centre of the time domain)
   are derived from the shared scales by the listener. A map in a
   projected CRS cannot share a longitude scale linearly at all; that
   needs a relation between scales, which hephaestus does not model.
6. **Adopt nothing; keep watching for the interaction API.** When
   panel capabilities land, the question for wxylib is whether a scale
   change can be observed (a callback or a version counter) and whether
   the panel's pixel size is exposed, because the planner needs both.

## 2. What the trial did

![Step 3: pan on the Hovmoller](../img/hephaestus-trial-pan.png)

![Step 4: zoom in time on the Hovmoller; the map moves to 15 February](../img/hephaestus-trial-time.png)

- Composition: `stack(map, hov)`; scales `lon` (continuous, shared),
  `lat` (map only), `day` (temporal, Hovmoller only). Each panel holds
  one `ImageGeom` drawn from its plan at screen resolution, plus a
  `SegmentGeom` marking the other panel (42 S on the map, the map's day
  on the Hovmoller).
- Interaction: `view.update_scale("lon", |s| s.set_domain_continuous(a, b))`
  or the same on `day`, standing in for a pan or zoom on either panel.
  Which panel "did" it makes no difference to the code path; that is
  the point of a shared scale.
- Listener: reads `view.scale(name).input_range()`, takes panel sizes
  from `view.last_layout().bounds_of(patch)` (patch bounds include axis
  chrome, so the panel size is approximated), plans, fetches what is
  not held, then replaces each plot's geoms with `update_plot`.
- Data: the day list from the published GHRSST mdim VRT; reads go to
  each day's COG at the planned overview level. The VRT declares no
  `Overviews`, and mdim overviews need GDAL 3.13, so planned levels
  reach a reader only through the COGs themselves.

Per-step numbers are in the trial's README and `steps.json`.

## 3. Gaps against the m36 contract

| m36 needs | hephaestus 0.6.1 | Trial workaround |
|---|---|---|
| Visible extent per spanned axis | Scale domain, shared by name | Read `input_range()` after each update |
| Pixels per spanned axis (cells per pixel) | Not exposed per panel | Patch bounds minus a chrome guess |
| Notice that the extent changed | Internal dirty flags, no observer | Host calls the listener after `update_scale` |
| Derived extents (aspect, centre day, projected map) | Not modelled | Host updates the inert scales |
| Positions in array coordinates, values, colour model | `ImageGeom` places an RGBA image in data space | Host colours SST into RGBA at screen size |

## 4. Practical notes

- The git build needs `graphe` pinned to 0.3.0: graphe 0.3.1 pulls
  agalma 0.3 beside hephaestus's agalma 0.2 and the build fails with
  type mismatches. The trial's `Cargo.lock` carries the pin.
- With no GPU, `--no-default-features --features svg,png` plus resvg
  renders frames headless; an embedded RGBA image in SVG is fine at
  this size (about 1 MB per frame).
- A browser version would bind the crate with the `webgl` feature in
  our own wasm wrapper, since the published client has no scale API.
  Not worth building before the interaction API settles.
