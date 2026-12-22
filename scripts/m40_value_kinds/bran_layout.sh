#!/bin/sh
# Where BRAN2023 puts u, v and w: coordinates and attributes over OPeNDAP.
B=https://thredds.nci.org.au/thredds/dodsC/gb6/BRAN/BRAN2023
D=$B/daily
for v in u v w; do curl -s "$D/ocean_${v}_2023_01.nc.dds"; done
curl -s "$D/ocean_u_2023_01.nc.das" | grep -A14 '^    u {'
curl -s "$D/ocean_w_2023_01.nc.das" | grep -A12 '^    w {'
curl -s "$D/ocean_u_2023_01.nc.ascii?xu_ocean%5B0:1:1%5D,yu_ocean%5B0:1499:1499%5D,st_ocean%5B0:1:50%5D,st_edges_ocean%5B0:1:2%5D"
curl -s "$D/ocean_w_2023_01.nc.ascii?xt_ocean%5B0:1:1%5D,yt_ocean%5B0:1499:1499%5D,sw_ocean%5B0:1:50%5D"
# grid angle at U points, every 150th row and 600th column
curl -s "$B/static/grid_spec.nc.ascii?angle_C%5B0:150:1499%5D%5B0:600:3599%5D"
