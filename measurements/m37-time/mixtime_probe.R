# mixtime facts the m37 musing relies on. Writes mixtime_probe.txt.
suppressPackageStartupMessages(library(mixtime))
sink("mixtime_probe.txt")
cat("mixtime", format(packageVersion("mixtime")), "\n\n")

# 1. A mixed-granularity vector, its stored numbers, and its granule bounds.
d <- as.Date("2026-02-22")
x <- c(year(d), yearquarter(d), yearmonth(d), yearweek(d))
print(x)
cat("as.numeric (chronons since each chronon's 1970 epoch):", as.numeric(x), "\n")
lo <- as.Date(x); hi <- as.Date(x + 1L)
cat("start:", format(lo), "\nend:  ", format(hi), "\n")
cat("as CF: days since 1970-01-01, bounds per element:\n")
print(data.frame(label = format(x), start = as.numeric(lo), end = as.numeric(hi)))

# 2. yearmonth integers are calendar months since 1970-01; CF (UDUNITS) months
# are year/12 = 30.436875 days, which cftime only accepts in 360_day.
ym <- yearmonth(as.Date("2000-01-01")) + 0:2
cat("\nyearmonth 2000 Jan..Mar as.numeric:", as.numeric(ym), "\n")

# 3. Derived divmod paths through a variable-cardinality step. Within one year,
# consecutive days must give day-of-year remainders that step by one. The
# Gregorian calendar has a direct day->year method; Symmetry454 derives
# day->week->month->year, with weeks per month variable (4-5-4, leap week).
chk <- function(cal, x) {
  r <- chronon_divmod(cal$day(1L), cal$year(1L), x)
  same <- r$div[-1] == r$div[-length(x)]
  bad <- which(same & diff(r$mod) != 1)
  list(steps_not_one = length(bad), max_mod = max(r$mod),
       first = head(data.frame(day = x[bad + 1L], year_index = r$div[bad + 1L],
                               mod = r$mod[bad + 1L], prev_mod = r$mod[bad]), 4))
}
cat("\nGregorian day->year, days 0..1500:\n"); str(chk(cal_gregorian, 0:1500)[1:2])
s <- chk(cal_sym454, 0:1500)
cat("Symmetry454 day->year, days 0..1500 (a year has 364 or 371 days):\n"); str(s[1:2]); print(s$first)
sink()
