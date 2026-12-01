# m37: time as codec and as granule

Checks behind [m37](../../docs/m37-time-granules.md): CF model calendars
built as mixtime calendars and compared with cftime, mixtime's mixed
vectors as CF bounds, a derived-path remainder check, and what cftime,
xarray, Zarr and GDAL do with CF time.

| File | What |
|---|---|
| `cf_calendars.R` | `cf_explicit_calendar()` over mixtime's extension points; decodes 25,903 day counts in `360_day`, `noleap`, `all_leap`, `julian` and the CF 126 kyr B.P. example; writes `cf_calendars_mixtime.csv` (not committed, 3.4 MB) |
| `compare.py` | Compares that CSV with `cftime.num2date`; result in `compare.json` |
| `mixtime_probe.R` | Mixed vector as CF bounds, `yearmonth` numbers, derived-path check; result in `mixtime_probe.txt` |
| `probe_stack.py` | cftime, xarray, Zarr v3 and GDAL (`osgeo.gdal`) cases; result in `stack.json` |
| `track_granules.R` | traipse `TRACK` segments cut at mixtime day and month granules; argument is a traipse clone; result in `track_granules.txt` |
| `figures.py` | `docs/img/m37-time.png` |

Environment (conda-forge, 2026-12-01): python 3.12, gdal 3.13.3 with
libgdal-netcdf, xarray 2026.9.0, cftime 1.6.6, zarr 3.4.2, numpy 2.5.5,
pandas 3.1.2, matplotlib; R 4.5.3 with mixtime 0.5.2 and vecvec 2.0.0
installed from their GitHub sources.

```sh
Rscript cf_calendars.R && python -I compare.py > compare.json
Rscript mixtime_probe.R
Rscript track_granules.R path/to/traipse
python -I probe_stack.py /tmp/m37work > stack.json
python -I figures.py ../../docs/img
```

Results (2026-12-01): 0 mismatches with cftime in all four CF-named
calendars; the paleo calendar steps day by day with no error; Symmetry454
day-to-year remainders fail to step by one 32 times in days 0 to 1500.
