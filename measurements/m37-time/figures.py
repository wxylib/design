"""docs/img/m37-time.png: two views of one stored time number.

Left: one integer, 59 "days since 2000-01-01", decoded by cftime under each
CF calendar. Right: a mixed-granularity mixtime vector (year, quarter,
month, ISO week containing 2026-02-22) as CF bounds in days since
1970-01-01 (values from mixtime_probe.txt).
Usage: python -I figures.py <outdir>
"""
import sys
import cftime
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

out = sys.argv[1]
cals = ["standard", "proleptic_gregorian", "julian", "noleap", "all_leap", "360_day"]
labels = [str(cftime.num2date(59, "days since 2000-01-01", c))[:10] for c in cals]

fig, (a, b) = plt.subplots(1, 2, figsize=(11, 3.6), gridspec_kw={"width_ratios": [1, 1.3]})
a.axis("off")
a.set_title('59 "days since 2000-01-01" (cftime)', fontsize=11, loc="left")
for i, (c, l) in enumerate(zip(cals, labels)):
    y = 1 - (i + 1) / (len(cals) + 1)
    a.text(0.0, y, c, family="monospace", fontsize=10, va="center")
    a.text(0.62, y, l, family="monospace", fontsize=10, va="center",
           color="#b03a2e" if l != labels[0] else "black")

rows = [("2026", 20454, 20819), ("2026 Q1", 20454, 20544),
        ("2026 Feb", 20485, 20513), ("2026 W08", 20500, 20507)]
for i, (lab, s, e) in enumerate(rows):
    b.barh(i, e - s, left=s, height=0.55, color="#4a7fb0")
    b.text(e + 4, i, f"{lab}   [{s}, {e})", va="center", fontsize=9, family="monospace")
b.axvline(20506, color="#b03a2e", lw=1)
b.text(20510, 3.55, "2026-02-22", color="#b03a2e", fontsize=8, ha="left")
b.set_yticks([]); b.invert_yaxis()
b.set_xlim(20440, 21000)
b.set_xlabel("days since 1970-01-01")
b.set_title("one mixtime vector, four granules, as CF bounds", fontsize=11, loc="left")
for s in ("top", "right", "left"):
    b.spines[s].set_visible(False)
fig.tight_layout()
fig.savefig(f"{out}/m37-time.png", dpi=150)
print(dict(zip(cals, labels)))
