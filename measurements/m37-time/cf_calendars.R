# CF fixed-rule calendars (360_day, noleap, all_leap, julian, and CF 4.4.6
# explicitly defined calendars) built as mixtime calendars through its
# documented extension points, then decoded for a range of day counts.
# Output: cf_calendars_mixtime.csv (calendar, n, year, month, day), compared
# against cftime by compare.py.
suppressPackageStartupMessages({library(mixtime); library(S7)})

# One factory for every CF calendar that is a month_lengths vector plus an
# optional 4-year leap rule (CF 4.4.6). Year numbering is astronomical
# (there is a year 0), so callers keep to years >= 1 when comparing with
# cftime's julian calendar, which has no year 0.
cf_explicit_calendar <- function(name, month_lengths, leap_year = NULL,
                                 leap_month = 2L, epoch_year = 1970L) {
  tag <- gsub("[^a-z0-9]", "", tolower(name))
  yr  <- new_time_unit(paste0("tu_cf", tag, "_year"),  parent = mt_tz_unit)
  mo  <- new_time_unit(paste0("tu_cf", tag, "_month"), parent = mt_tz_unit)
  dy  <- new_time_unit(paste0("tu_cf", tag, "_day"),   parent = mt_tz_unit)
  cal <- new_calendar(year = yr, month = mo, day = dy, name = paste0("cal_cf_", tag))

  ml <- as.integer(month_lengths)
  ny <- sum(ml)
  has_leap <- !is.null(leap_year)
  is_leap <- function(y) if (has_leap) ((y - leap_year) %% 4L) == 0L else rep(FALSE, length(y))
  mlen <- function(y, m) ml[m] + (is_leap(y) & m == leap_month)
  ylen <- function(y) ny + is_leap(y)
  # days from epoch_year-01-01 to y-01-01 (vectorised, exact for 4-year cycle)
  days_to_year <- function(y) {
    d <- (y - epoch_year) * ny
    if (has_leap) {
      # leap years in [epoch_year, y) or [y, epoch_year)
      cnt <- function(a) (a - leap_year - 1L) %/% 4L  # leap years strictly before a, up to a constant
      d <- d + (cnt(y) - cnt(epoch_year))
    }
    d
  }

  method(chronon_cardinality_fixed, list(mo, yr)) <- function(x, y) 12L
  method(chronon_cardinality, list(dy, mo)) <- function(x, y, at = NULL) {
    if (x@n != 1L || y@n != 1L) stop("only 1-day and 1-month granules")
    yy <- epoch_year + at %/% 12L; mm <- at %% 12L + 1L
    mlen(yy, mm)
  }
  method(chronon_divmod, list(dy, mo)) <- function(from, to, x) {
    if (from@n != 1L || to@n != 1L) stop("only 1-day and 1-month granules")
    x <- as.integer(x)
    yy <- epoch_year + x %/% ny                      # first guess, then correct
    for (i in 1:3) {
      yy <- yy - (days_to_year(yy) > x)
      yy <- yy + (days_to_year(yy + 1L) <= x)
    }
    doy <- x - days_to_year(yy)
    mm <- integer(length(x)); rem <- doy
    for (m in 1:12) {
      len <- mlen(yy, m)
      inm <- mm == 0L & rem < len
      mm[inm] <- m
      rem[mm == 0L] <- rem[mm == 0L] - len[mm == 0L]
    }
    # rem now holds day-of-month for rows assigned (it stopped decreasing)
    list(div = (yy - epoch_year) * 12L + (mm - 1L), mod = rem)
  }
  method(chronon_divmod, list(mo, dy)) <- function(from, to, x) {
    yy <- epoch_year + x %/% 12L; mm <- x %% 12L + 1L
    before <- vapply(seq_along(x), function(i) sum(mlen(rep(yy[i], 12L), 1:12)[seq_len(mm[i] - 1L)]), 0)
    list(div = days_to_year(yy) + before, mod = 0L)
  }
  method(chronon_epoch, yr) <- function(x) epoch_year
  cal
}

cals <- list(
  `360_day`  = cf_explicit_calendar("360_day",  rep(30L, 12)),
  noleap     = cf_explicit_calendar("noleap",   c(31,28,31,30,31,30,31,31,30,31,30,31)),
  all_leap   = cf_explicit_calendar("all_leap", c(31,29,31,30,31,30,31,31,30,31,30,31)),
  julian     = cf_explicit_calendar("julian",   c(31,28,31,30,31,30,31,31,30,31,30,31), leap_year = 1972L),
  paleo_126k = cf_explicit_calendar("126 kyr BP", c(34,31,32,30,29,27,28,28,28,32,32,34))
)

set.seed(1)
n <- sort(unique(c(-600000:-599000, -2000:2000, 599000:600000,
                   sample(-600000:600000, 20000))))
out <- do.call(rbind, lapply(names(cals), function(nm) {
  cal <- cals[[nm]]
  dm <- chronon_divmod(cal$day(1L), cal$month(1L), n)
  data.frame(calendar = nm, n = n, year = 1970L + dm$div %/% 12L,
             month = dm$div %% 12L + 1L, day = dm$mod + 1L)
}))
write.csv(out, "cf_calendars_mixtime.csv", row.names = FALSE)

# Round trip through mixtime's derived path (day -> month -> year) and back.
cal <- cals[["noleap"]]
yd <- chronon_divmod(cal$day(1L), cal$year(1L), c(0L, 364L, 365L, -1L))
cat("noleap day->year (derived path): div", yd$div, " mod", yd$mod, "\n")
back <- chronon_divmod(cal$month(1L), cal$day(1L), c(0L, 1L, 12L, -1L))$div
cat("noleap month->day:", back, "\n")
cat("rows:", nrow(out), "\n")
