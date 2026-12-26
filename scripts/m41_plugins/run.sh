#!/bin/sh
# m41 sec 3: three ways to put L3 bin totals on a finer grid.
# Needs GDAL >= 3.12 with netCDF and Parquet, h5py and pyarrow, and the
# gdal-ragged and gdal-burn plugins built (see their READMEs).
# Usage: run.sh WORKDIR RAGGED_BUILD BURN_BUILD
set -eu
W=$1
here=$(cd "$(dirname "$0")" && pwd)
export GDAL_DRIVER_PATH="$2:$3:$(gdal-config --plugindir)"
mkdir -p "$W"
python -I "$here/make_field.py" "$W/field.L3b.nc" 180
gdal_rasterize -q -add -a dens_sum -te -180 -90 180 90 -tr 0.25 0.25 \
    -ot Float64 -init 0 "$W/field.L3b.nc" "$W/pts.tif"
ogr2ogr -oo GEOMETRY=POLYGON -select bin_num,dens_sum "$W/poly.gpkg" "$W/field.L3b.nc"
gdal driver burn create "$W/poly.gpkg" "$W/bins.burn" --extent -180,-90,180,90 --size 1440,720
python -I "$here/compare.py" "$W"
