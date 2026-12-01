# m37: Time as codec and as granule: mixtime against CF, xarray, Zarr and GDAL

Status: musing, 2026-12-01. Places the R package mixtime (0.5.2, CRAN,
MIT) beside the CF time conventions (cf-conventions main at `638fe7b`,
version 1.14 draft), cftime 1.6.6, xarray 2026.9.0, zarr-python 3.4.2 and
GDAL (3.13.3 measured, master at `92efe38` read), and checks the Rust
crates against the "CF time crate" candidate of
[m09](m09-missing-modules.md) section 6. Builds on
[m17](m17-self-describing-stores.md) (criterion 9, time units and
calendar), [m31](m31-view-chunk-planner.md) and
[m36](m36-visualizer-primitives.md) (time as a spanned axis), and
[m21](m21-conservative-examples.md) (conservative weights). Measurements:
[measurements/m37-time](../measurements/m37-time/README.md).

## Summary

The question is how a time-series package built around mixed granularity
relates to CF time and to time support in xarray, Zarr and GDAL, and
whether that changes what a Rust CF time module would be.

The short answer is that they answer two different questions, and the
stack only has a shared answer for the first.

- **Codec.** What instant or calendar date does a stored number mean?
  CF answers with `units` ("days since 2000-01-01") plus `calendar`;
  cftime implements it; xarray, Zarr stores written by xarray, and every
  netCDF reader depend on it. GDAL does not decode it at all.
- **Granule.** What interval does an element denote, and how do intervals
  of different sizes relate (a month is 28 to 31 days, a quarter is three
  months, ISO week 1 starts in December some years)? mixtime answers this
  directly: a *chronon* (unit, multiple, calendar, time zone), counted
  from an epoch, with cardinality and division rules between units, and
  vectors whose elements have different chronons. CF answers it only
  indirectly, through `bounds` and, for climatologies, `cell_methods`.

Findings:

- **CF can carry mixtime's granules, but only as bounds.** A mixed vector
  (a year, a quarter, a month and an ISO week) becomes exact CF bounds in
  days since 1970-01-01 from mixtime alone (figure 1, right). The reverse
  is lossy: CF has no per-element granularity, and xarray writes a
  monthly series as `days since` integers 0, 31, 60 with nothing that
  says "monthly".
- **mixtime's stored numbers are not CF numbers.** `yearmonth` stores
  calendar months since 1970-01 (January 2000 is 360). CF months are
  UDUNITS months, a fixed year/12 = 30.436875 days, and cftime and xarray
  refuse `months since` in every calendar except `360_day`, where calendar
  months happen to be fixed.
- **Four of CF's model calendars are mixtime calendars.** One 70-line
  factory over mixtime's documented extension points, following CF 4.4.6
  explicitly defined calendars (`month_lengths`, `leap_year`,
  `leap_month`), gives `360_day`, `noleap`, `all_leap`, `julian` and the
  CF paleoclimate example calendar. Over 25,903 day counts each (about years 327
  to 3612), it agrees with cftime on every date: 0 mismatches.
- **mixtime has a derived-path bug** in exactly the place CF calendars
  stress it. When a conversion goes through a unit whose size varies (days
  to weeks to months to years in Symmetry454; days to months to years in
  the `noleap` calendar above), the remainder is rebuilt as "size of the
  current unit times count", not the sum of the preceding units' sizes.
  Symmetry454 day-of-year remainders jump 32 times in four years and reach
  419 in a year of at most 371 days. Gregorian is correct because it has
  a direct day-to-year method. An issue draft is ready for upstream.
- **GDAL treats time as numbers with a unit string.** The netCDF driver
  marks the dimension `TEMPORAL` and passes `units` and `calendar`
  through; `gdal mdim convert --subset 'time("2000-02-01")'` on a numeric
  CF time axis fails with "Non numeric bound in subset specification"
  (the documented ISO example only works for string-typed axes). The Zarr
  driver reads the `numpy.datetime64` data type as Int64 with
  `data_type.unit` in structural info, and does not mark an
  xarray-written Zarr time dimension `TEMPORAL` at all.
- **CF moved, and the tools lag.** CF 1.13 made `standard` mean UTC with
  leap seconds since 1972 and added `utc` and `tai`. cftime knows `tai`
  but not `utc`; xarray decodes neither; `none` and explicit calendars
  are refused by both.
- **No Rust crate is the CF time module yet**, and the one most likely to
  be picked up has a silent error: `cftime-rs` 0.1.6 (last release
  2023-10) parses `noleap` and `365_day` as `standard`, because it only
  accepts the non-CF spellings `no_leap` and `day365`. `netcdf-reader`
  0.13 has a careful decoder, but inside the reader behind a feature and
  with unknown calendars mapped to `standard`. `annoray-units`
  (pre-release, 2026-10) errors on unknown calendars and follows cftime
  semantics, bundled inside a units system. None has granules.

- **Tracks compose with granules.** Cutting traipse track segments at
  mixtime day and month boundaries conserves time to the second on its
  example data; mixtime's location-anchored units (solar day, sunrise)
  take one location, so a moving track needs per-element anchors
  (section 6.1).

The recommendation (section 7): no wxylib time crate yet. When a stage
first decodes time (m09's trigger), the codec comes from an existing crate
behind one small trait, tested with this musing's cftime harness. The
module that does not exist anywhere, in Rust or Python, is mixtime's
granule layer made calendar-generic; that is the one worth designing, and
it is geo-free.

![Figure 1. Left: the stored number 59 with units "days since 2000-01-01"
decoded by cftime in six CF calendars. Right: one mixtime vector holding a
year, a quarter, a month and an ISO week, written as CF bounds in days
since 1970-01-01.](img/m37-time.png)

## 1. The question

Time is a coordinate in nearly every array wxylib reads: GHRSST and BRAN
have a daily time axis, the m36 Hovmoller spans it, the m17 contract
requires its units and calendar, and the view planner (m31) will need to
turn "February 2024" into an index range. m09 put a CF time crate on the
list of GDAL infrastructure that might become a module of its own, with
the rule "check whether `cftime-rs` is alive before writing one".

mixtime brings a second idea to that list: time is not only an instant to
decode, but a granule with a size that depends on where it sits in a
calendar, and data at different granularities can share one vector. This
musing asks where that idea meets CF, xarray, Zarr and GDAL, and whether
it changes what the module would be.

## 2. mixtime in one page

Read from source at 0.5.2 (13,800 lines of R, a little C++ for time zones
and astronomy).

| Concept | In mixtime |
|---|---|
| Time unit | An S7 class (`tu_month`, `tu_week`, ...) in a calendar; parameters `n` (multiple), time zone or location |
| Chronon | The smallest granule of a vector: unit plus `n`, e.g. `month(1L)`, `week(2L)` (fortnight) |
| Linear time | Integer (discrete) or double (continuous) chronons since the chronon's epoch; epochs are 1970 for Gregorian units |
| Cyclical time | A chronon within a cycle: month of year, day of week; `cyclical_free` when the enclosing cycle is unknown ("day 60 of a year") |
| Duration | Counts of units (`months(3)`) |
| Calendar | A named set of units: `cal_gregorian` (proleptic), `cal_isoweek`, `cal_sym454`, civil, solar and lunar bases; user extensible |
| Arithmetic | Three generics: `chronon_cardinality_fixed` (12 months a year), `chronon_cardinality` with `at` (days in month `at`), `chronon_divmod` (days to months, as quotient and remainder); missing pairs are derived along a shortest path through a unit graph |
| Mixed vectors | `c(year(d), yearquarter(d), yearmonth(d), yearweek(d))` is one vector (via the vecvec package); each element keeps its chronon |
| Time zones | IANA zones per unit (tzdb), with DST ambiguity handling |

The design is a calendar algebra: units are nodes, cardinality and divmod
are edges, and conversion is a walk. Nothing in it is specific to the
Gregorian calendar, which is why CF's model calendars fit (section 4).

## 3. CF time, and what each tool does with it

CF (section 4.4 of the 1.14 draft) stores a time coordinate as numbers
with `units = "<unit> since <reference datetime>"` and a `calendar`. Units
are UDUNITS units, which are fixed lengths: `month` is year/12 and `year`
is 365.242198781 days, "not a calendar month". Calendars: `standard`
(Julian before 1582-10-05, Gregorian after; since CF 1.13 UTC with leap
seconds from 1972), `proleptic_gregorian`, `julian`, `noleap`/`365_day`,
`all_leap`/`366_day`, `360_day`, `utc`, `tai`, `none` (a perpetual time
of year), and any other name with `month_lengths` (and optionally
`leap_year`, `leap_month`) for an explicitly defined calendar. Intervals
are carried by `bounds`; climatologies by `climatology` bounds and
`cell_methods` such as `time: mean within years time: mean over years`.

Measured with [probe_stack.py](../measurements/m37-time/probe_stack.py):

| Case | cftime 1.6.6 | xarray 2026.9.0 decode | GDAL 3.13.3 |
|---|---|---|---|
| `days since`, `standard` | dates | `datetime64[ns]` | raw numbers, `units` and `calendar` as attributes |
| `days since`, `noleap` / `360_day` | dates | cftime objects in a `CFTimeIndex` | raw numbers |
| `days since 1500-01-01`, `standard` | dates | cftime objects, with a reform-date warning | raw numbers |
| `months since`, `standard` | error: only allowed for `360_day` | error | raw numbers |
| `months since`, `360_day` | dates (2000-02-30 is valid) | `CFTimeIndex` | raw numbers |
| `years since`, any calendar | error | error | raw numbers |
| `utc` (CF 1.13) | error: unknown calendar | error | raw numbers |
| `tai` (CF 1.13) | dates | not tried | raw numbers |
| `none`, explicit `month_lengths` | error | not tried | raw numbers |
| subset by date string | n/a | `.sel(time="2000-02")` | `--subset 'time("2000-02-01")'` fails on numeric axes; numeric `time(31,59)` works |

Writing, xarray always CF-encodes. A monthly `datetime64` series becomes
`int64` 0, 31, 60 with `units = "days since 2000-01-01 00:00:00"` and
`calendar = "proleptic_gregorian"`, in netCDF and in Zarr v3 alike; the
monthly granularity is gone unless bounds are added. Zarr v3 has a second
route: zarr-python writes the registered extension data type
`{"name": "numpy.datetime64", "configuration": {"unit": "D",
"scale_factor": 1}}`, which xarray reads back as `datetime64[D]` with no
attributes. That route is Gregorian only (numpy datetimes have no
calendar). GDAL reads it as Int64 days (10957 for 2000-01-01) and exposes
`data_type.name`, `data_type.unit` and `data_type.scale_factor` as
structural information, with no unit string and no `TEMPORAL` type.

So the stack has three encodings of time, and they do not overlap:

1. **CF numbers** (netCDF, HDF5, Zarr written by xarray): any CF calendar,
   fixed-length units only.
2. **numpy datetime64** (Zarr v3 extension type, xarray in memory): one
   calendar, fixed-length units, a NaT fill.
3. **Granules** (mixtime, pandas `Period`): calendar units of varying
   length; pandas only for Gregorian, mixtime for any calendar it is
   given.

## 4. Mapping mixtime onto CF

| mixtime | CF | Fit |
|---|---|---|
| Calendar | `calendar` attribute | Only `proleptic_gregorian` is shared out of the box; `noleap`, `all_leap`, `360_day`, `julian` and explicit calendars are buildable (below); `standard` needs a Julian-Gregorian switch; `utc` needs leap seconds; ISO week and Symmetry454 have no CF name |
| Epoch per chronon (1970) | reference datetime in `units` | An offset; any CF reference works |
| Chronon of fixed length (second to day, `n` multiples) | `units` | Direct: `hour(6L)` is "6-hour steps", encodable as `hours since` with values divisible by 6 |
| Chronon of varying length (month, quarter, year, ISO week year) | none | Not encodable as `units`; only as bounds (or in `360_day`, months) |
| Element as an interval | `bounds` | Exact: start = `as.Date(x)`, end = `as.Date(x + 1)` per element |
| Mixed granularity vector | `bounds` of unequal widths | Exact on write; on read the granularity has to be inferred from bounds |
| Discrete vs continuous | integer vs floating `units` values | Same idea; cftime rounds floats to the microsecond |
| Cyclical time (month of year) | `climatology` bounds, `cell_methods` "within years" | Same concept; CF states it per variable, mixtime per vector |
| `cyclical_free` (day 60 of an unknown year) | `calendar = "none"` with the date in `units` | Close: both are a time of year without a year |
| Time zones (IANA) | a fixed offset in the reference datetime; none allowed in `utc`, `tai` | CF has no named zones; civil-time data is converted to UTC on write |
| Durations (`months(3)`) | none (CF has no duration type); `cell_methods` interval text | No fit |

The writer direction (mixtime to CF) is therefore well defined: pick the
finest fixed unit that holds every element start (usually days), write the
starts as `<unit> since 1970-01-01` (or any reference), and write bounds.
The reader direction needs a rule to infer a granule from bounds: equal
calendar-month bounds mean a month chronon, and so on. Neither direction
exists in a package today.

### 4.1 CF calendars as mixtime calendars

[cf_calendars.R](../measurements/m37-time/cf_calendars.R) defines
`cf_explicit_calendar(name, month_lengths, leap_year, leap_month)`: three
new units (year, month, day), a fixed cardinality of 12 months a year, a
`chronon_cardinality` for days in month `at`, a `chronon_divmod` both ways
between days and months, and an epoch of 1970. That is CF 4.4.6 almost
verbatim, and it covers more than explicit calendars:

| Calendar | Arguments |
|---|---|
| `360_day` | twelve 30s |
| `noleap` | Gregorian month lengths |
| `all_leap` | Gregorian month lengths with 29 in February |
| `julian` | Gregorian month lengths, `leap_year = 1972` (every fourth year) |
| "126 kyr B.P." (CF example 4.6) | 34, 31, 32, 30, 29, 27, 28, 28, 28, 32, 32, 34 |

Each was decoded for 25,903 day counts since 1970-01-01 (every count in
three windows, -600,000 to -599,000, -2,000 to 2,000 and 599,000 to
600,000, plus 20,000 random counts between them; in a 365-day year that
is about years 327 to 3612) and compared with `cftime.num2date(n, "days since
1970-01-01", calendar)` ([compare.py](../measurements/m37-time/compare.py)):
0 mismatches in all four CF-named calendars; the paleo calendar, which
cftime refuses, steps day by day with no error. `standard` and
`proleptic_gregorian` are not in the table: the second is mixtime's own
Gregorian calendar, and the first needs the 1582 switch, which is a direct
divmod rather than a month-length rule.

Two consequences. mixtime's extension design is general enough for every
CF calendar except `utc`, at a cost of tens of lines, so mixtime could
become the R side of CF calendars rather than an alternative to them. And
`cf_explicit_calendar` is the shape of the calendar part of any Rust
module too: CF's named model calendars are parameter sets of one rule, not
six implementations.

### 4.2 A derived-path bug in mixtime

The same experiment exposed a bug. In `noleap`, day 364 converted to years
along the derived path (day to month to year) gives remainder 371, not
364. The general method rebuilds the remainder backwards as

    remainder[i-1] += cardinality(path[i-1], path[i], at = div[i]) * remainder[i]

so 11 whole months in the year contribute 11 times the length of *the
current month* (31 for December), not the lengths of January to November.
It is right whenever every edge on the path has a fixed cardinality, and
wrong whenever one varies. The package's own Symmetry454 calendar shows it
([mixtime_probe.R](../measurements/m37-time/mixtime_probe.R)): day-of-year
remainders for days 0 to 1500 fail to step by one 32 times and reach 419,
in years of 364 or 371 days. The vignette's single example (day 839) is
one of the values that come out right. A correct rule converts the
quotient back down with the inverse divmod (left aligned) and subtracts:
`mod = x - divmod(to, from, div).div`. A draft issue with a reproducible
example is in the project files for upstream.

## 5. Rust crates against m09's candidate

| Crate | Version, date | CF calendars | Unknown calendar | Months | Granules | Notes |
|---|---|---|---|---|---|---|
| `cftime-rs` | 0.1.6, 2023-10 (no commits since) | 6, but `noleap` and `365_day` not recognised | silently `standard` | `CFDuration::from_months` | no | `FromStr` accepts `no_leap`, `day365`, `day366` only, so CF's `noleap`, `365_day` and `366_day` decode as `standard` with no error; PyO3 bindings in the same crate |
| `netcdf-reader` (`cf` feature) | 0.13.0, 2026-11 | 6 | silently `standard` | integer months in `360_day` only | no | Exact decode to a calendar date type, chrono for real-world calendars; inside the reader crate (roteiro-gis); reverse deps include terrio and xarray-rs |
| `annoray-units` | 0.0.1-pre6, 2026-10 | 6 | error | error (not a whole number of nanoseconds) | no | cftime semantics (no year 0 in `standard` and `julian`, microsecond rounding); part of a UDUNITS-2 units system on jiff and uom |
| `hifitime` | 4.3.2, 2026-11 | none (time scales: TAI, UTC, GPS, TT, ...) | n/a | n/a | no | Leap seconds; the piece CF 1.13 `utc` needs |
| `jiff`, `chrono`, `time` | current | Gregorian only | n/a | calendar spans (jiff) | no | Civil time and IANA zones |
| `xarray-rs` | 0.1.0, 2026-11 | none | n/a | n/a | no | `datetime64[ns]` as i64 with pandas-style partial string resolution |

None of them is the m09 module. The codec exists twice in good shape
(`netcdf-reader`, `annoray-units`), each inside a larger crate, and the
standalone crate with the obvious name gets the most common model
calendar wrong without saying so. No crate covers CF 1.13 (`utc`, `tai`),
`none`, or explicit calendars, and none has granules.

(The `cftime-rs` finding is from reading its source at 0.1.6,
`src/calendars.rs` lines 36 to 46; it was not run.)

## 6. Where time meets wxylib

- **Self-describing stores (m17 criterion 9).** Units and calendar are
  already required; the contract can add "bounds when the step is a
  calendar unit", which is what makes a monthly store say it is monthly.
- **Subset by date.** wxy can accept what GDAL rejects:
  `--subset time=2024-02` meaning the February 2024 granule, resolved to
  an index range by the codec (dates to numbers) and the granule layer
  (month to [start, end)). This is the first user-visible use, and a
  candidate for GDAL itself (tracked on the GDAL contributions tracker,
  not here).
- **The view planner and the Hovmoller (m31, m36).** Time as a spanned
  axis needs "how many array steps per pixel"; with monthly or mixed
  steps that is a granule question, not a units question.
- **Aggregation in time.** Daily to monthly is a divmod (which month each
  day falls in) plus bounds. Conservative weights in time (m21's idea on
  one axis) are interval overlaps of granules: a 5-day mean straddling
  a month boundary is split by the same arithmetic that splits a cell
  between two target cells.
- **byterefs and Icechunk.** Time coordinates travel inline as CF numbers;
  nothing here changes the byte layer.

### 6.1 Tracks: traipse, trip and segments in wk

Animal and vessel tracks are where granules meet geometry. traipse's
`TRACK()` model keeps fixes as instants keyed by track and date-time, and
derives segments between consecutive fixes, each with `date0`, `date1`
and `dt`. The time half of a segment is an interval of irregular length:
a granule whose chronon is "this segment". traipse already cuts segments
in space (`track_cells()`: one row per piece of a segment inside one grid
cell, with segment parameters `p0`, `p1` and time `dt`, exact from the
grid-line crossings). trip's `cut.trip()` cut tracks in time, at
`cut.POSIXt` breaks, with interpolated positions at the cut points.

The two cuts compose. A piece is (segment, cell, granule, `p0`, `p1`,
`dt`), and time spent per cell per month, or per cell per day in local
time, is a sum over pieces. [track_granules.R](../measurements/m37-time/track_granules.R)
does the time cut with mixtime granules on traipse's `trips0` (1,500
fixes, 1,497 segments, three tracks): cutting at UTC days gives 1,737
pieces with 240 segments split, at calendar months 1,503 pieces with 6
split, and total time is conserved to the second (20,691,591 s) in both.
Granule boundaries come from mixtime (`as.POSIXct(g)` and
`as.POSIXct(g + 1)`), so any of its calendars and time zones work without
changing the cut.

What mixtime adds over break vectors: calendar months and ISO weeks,
time zones per unit, model calendars for tracks from model output
(Lagrangian particles advected in a `noleap` or `360_day` ocean model
carry that model's calendar), mixed granularity, and location-anchored
units such as the solar day and dawn, sunrise, sunset and dusk, which is
the natural clock for diel behaviour. That last one has a gap: a
location-anchored unit takes one longitude and latitude, and a unit with
a vector of locations (one per fix) fails ("'length = 2' in coercion to
'logical(1)'", measured). A track needs the anchor to move with the
animal: either units whose parameters vary per element, or a cut that
evaluates the boundary at each segment's own position. That is the
extension worth proposing to mixtime from the tracking side, and a
reimagined trip would be its first user: the `TRACK` tables with a
granule column type in place of break vectors.

wk has no segment type: a segment vector class was proposed and declined
(paleolimbot/wk issue 127, closed). wk does carry M per vertex (`xyzm`),
so a two-vertex linestring with time in M is a segment with a time
interval, but M is a bare number with no units or calendar: the same
"stored number without its codec" as GDAL's time axes. traipse's segment
table is that class as columns; if wk gains segments, an M interval plus
CF-style units and calendar metadata is what makes each one a granule,
and the cut above becomes a wk filter.

For wxylib this is the extraction direction of section 6: sampling a
gridded time series (GHRSST, BRAN) along a track is, per piece, a (cell,
time step) lookup, so the pieces name the chunks a track needs (the m31
planner with a track in place of a view), and weighting each value by the
piece's `dt` is conservative in space and time. The space cut in Rust is
an exact line burn (controlledburn territory); the time cut is the
granule layer of section 7 item 3.

## 7. What to do, and not

1. **No wxylib time crate now.** m09's trigger stands: build when a stage
   first decodes time. The first such stage is likely the date subset.
2. **When it triggers, adopt a codec behind one trait.** A
   `TimeCodec` with decode (numbers to calendar dates), encode, and
   calendar parsing that errors on names it does not know. Back it with
   `netcdf-reader`'s `cf::time` or `annoray-units`' `time` module,
   whichever is a separate crate by then (asking either author about a
   split is cheap); do not use `cftime-rs` without a fix for CF
   calendar names. Test it with this musing's harness: the same
   day-count sweep against cftime, every CF calendar.
3. **Design the granule layer as its own geo-free module, later.** The
   part that exists nowhere is mixtime's model made calendar-generic:
   chronon (unit, `n`, calendar), cardinality and divmod edges with the
   explicit-calendar factory as the default rule set, granule bounds, and
   the corrected derived-path rule (section 4.2). It sits above any CF
   codec. Start with a design note, not code, and only once two uses
   (subset by granule, aggregation in time) need it.
4. **Offer two things upstream to mixtime, through its maintainers.** The
   derived-path issue (draft ready), and `cf_explicit_calendar` as an
   extension example or a small companion package, which would make
   mixtime read CF model-calendar data with its own vocabulary.
5. **Tracks as the second user of granules (section 6.1).** Keep as an
   aspiration: a `track_granules()` cut beside `track_cells()` in
   traipse, per-element anchors for mixtime's location units, and a
   segment-with-time-interval shape if wk takes segments up. No wxylib
   work until the granule layer exists.
6. **Watch CF 1.13 adoption.** When cftime gains `utc`, `standard` itself
   changes meaning for post-1972 data; a codec that ignores leap seconds
   is off by up to 27 seconds (the leap seconds since 1972) for such files. hifitime is the Rust piece
   for that, if it is ever needed.

Not to do: a Rust port of cftime as a wxylib crate (two decoders already
exist), a time type in `wxy-domain` beyond "a coordinate with units and
calendar", or a choice between CF numbers and Zarr's `numpy.datetime64`
type for stores (read both, write CF).

## 8. What we get, what it costs, what if we didn't

What do we get: a map of three encodings of time (CF numbers, numpy
datetimes, granules) and where each tool stands; a measured check that
mixtime's model covers CF's model calendars; one upstream bug report and
one upstream extension; a crate verdict with one hazard named
(`cftime-rs` and CF calendar names); and a place for the module that does
not exist yet (granules), kept apart from the one that does (the codec).

What does it cost: nothing until a stage decodes time; then a thin trait
over an existing crate and a harness that already runs.

What if we didn't: the first time decode would likely pick the crate with
the obvious name and read every `noleap` file as `standard`, a shift of
a day by the first 29 February, growing by a day every four years. Date
subsetting would stay numeric, as in GDAL. Monthly and mixed series would
keep losing their granularity on every write.

## 9. Open questions

1. Is the date subset (`--subset time=2024-02`) the right first trigger,
   or does the view planner's time axis come first?
2. Should m17's contract require bounds for calendar-unit steps (monthly,
   yearly), or only recommend them?
3. Should the granule layer's first home be R (mixtime plus a CF
   companion) rather than Rust, since that is where the model already
   runs?
4. Is the explicit-calendar rule (month lengths plus a four-year leap
   rule) worth proposing to CF as the defining form of the named model
   calendars, since four of them reduce to it exactly?
