# Track segments (traipse TRACK) cut at mixtime granule boundaries: the
# time analogue of traipse::track_cells(), and what trip::cut.trip() did
# with POSIXct breaks. Writes track_granules.txt.
# Usage: Rscript track_granules.R <path to a traipse clone>
args <- commandArgs(TRUE)
suppressPackageStartupMessages(library(mixtime))
source(file.path(args[1], "R", "TRACK.R"))   # TRACK(), track_segments(): base R only
load(file.path(args[1], "data", "trips0.rda"))
tr <- TRACK(trips0$x, trips0$y, trips0$date, trips0$id)
s <- track_segments(tr)

# Cut each segment [date0, date1) at the boundaries of a granule vector g_fun
# (a mixtime linear-time constructor). Returns one row per piece with the
# segment parameters p0, p1 (0 at fix0, 1 at fix1), the granule, and dt.
cut_segments <- function(s, g_fun) {
  t0 <- as.numeric(s$date0); t1 <- as.numeric(s$date1)
  g0 <- g_fun(s$date0); g1 <- g_fun(s$date1)
  k0 <- as.numeric(g0); k <- as.integer(as.numeric(g1) - k0)         # granules crossed
  rep_i <- rep(seq_len(nrow(s)), k + 1)
  j <- sequence(k + 1L) - 1L                               # 0..k per segment
  g <- g0[rep_i] + j
  lo <- pmax(as.numeric(as.POSIXct(g)), t0[rep_i])         # granule start, clipped
  hi <- pmin(as.numeric(as.POSIXct(g + 1L)), t1[rep_i])    # granule end, clipped
  len <- t1[rep_i] - t0[rep_i]
  data.frame(.seg = s$.seg[rep_i], granule = format(g),
             p0 = ifelse(len > 0, (lo - t0[rep_i]) / len, 0),
             p1 = ifelse(len > 0, (hi - t0[rep_i]) / len, 1),
             dt = hi - lo)
}

utc_day <- function(d) linear_time(d, chronon = cal_gregorian$day(1L, tz = "UTC"), discrete = TRUE)
utc_month <- function(d) yearmonth(d, discrete = TRUE, tz = "UTC")

sink("track_granules.txt")
cat("trips0:", nrow(tr$fixes), "fixes,", nrow(s), "segments, total dt",
    sum(s$dt), "s\n\n")
for (nm in c("utc_day", "utc_month")) {
  p <- cut_segments(s, get(nm))
  cat(nm, ":", nrow(p), "pieces;", sum(tapply(p$.seg, p$.seg, length) > 1),
      "segments split; total dt", sum(p$dt), "s; conserved:",
      isTRUE(all.equal(sum(p$dt), sum(s$dt))), "\n")
  print(head(aggregate(dt ~ granule, p, sum), 4))
}
# Location-dependent units take one location: a solar day at one fix works,
# a vector of locations (one per fix) does not.
cal <- cal_time_solar
one <- linear_time(s$date0[1], chronon = cal$day(1L, lon = s$x0[1], lat = s$y0[1]))
cat("\nsolar day at the first fix:", format(one), "\n")
many <- tryCatch(cal$day(1L, lon = s$x0[1:2], lat = s$y0[1:2]),
                 error = function(e) paste("error:", conditionMessage(e)))
cat("solar day unit with two locations:", if (is.character(many)) many else "ok", "\n")
sink()
