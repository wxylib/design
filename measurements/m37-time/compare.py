"""Compare mixtime-built CF calendars (cf_calendars.R) with cftime.

Each row of cf_calendars_mixtime.csv is a day count n since 1970-01-01 in a
CF calendar, decoded by mixtime's chronon_divmod(day, month). cftime decodes
the same n with units "days since 1970-01-01". The paleo calendar has no
cftime counterpart and is checked for internal consistency only.
"""
import csv, json, sys
import cftime

rows = list(csv.DictReader(open("cf_calendars_mixtime.csv")))
by = {}
for r in rows:
    by.setdefault(r["calendar"], []).append(r)

out = {"cftime": cftime.__version__}
for cal, rs in by.items():
    if cal == "paleo_126k":
        # consecutive day counts must step day-of-month by one, or roll the month
        ml = [34, 31, 32, 30, 29, 27, 28, 28, 28, 32, 32, 34]
        bad = 0
        for a, b in zip(rs, rs[1:]):
            if int(b["n"]) != int(a["n"]) + 1:
                continue
            ya, ma, da = int(a["year"]), int(a["month"]), int(a["day"])
            yb, mb, db = int(b["year"]), int(b["month"]), int(b["day"])
            if da < ml[ma - 1]:
                ok = (ya, ma, da + 1) == (yb, mb, db)
            else:
                ok = (db == 1) and ((ya, ma + 1) == (yb, mb) if ma < 12 else (ya + 1, 1) == (yb, mb))
            bad += not ok
        out[cal] = {"rows": len(rs), "step_errors": bad}
        continue
    n = [int(r["n"]) for r in rs]
    d = cftime.num2date(n, "days since 1970-01-01", calendar=cal)
    mism = [(r["n"], (r["year"], r["month"], r["day"]), (x.year, x.month, x.day))
            for r, x in zip(rs, d)
            if (int(r["year"]), int(r["month"]), int(r["day"])) != (x.year, x.month, x.day)]
    out[cal] = {"rows": len(rs), "n_min": min(n), "n_max": max(n),
                "mismatches": len(mism), "first": mism[:3]}
json.dump(out, sys.stdout, indent=1)
print()
