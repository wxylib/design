# m39 scripts: vector components across a warp

Python with osgeo.gdal 3.12 (conda-forge), numpy, matplotlib, zarr. Run in
this order from an empty working directory (outputs land there):

```sh
python fetch.py          # one day (2025-01-15) of Copernicus Marine surface currents -> GeoTIFF
python checks.py         # analytic, Arctic vs Copernicus, round trip, ACC share -> checks.json
python figures.py        # m39-*.png

# wxy (wxylib/core) and the GDAL plugin (gdal-uvwarp) on the same inputs
for f in glorys_uv arctic_native_vxvy; do for b in 1 2; do
  gdal raster select --band $b --co TILED=YES $f.tif ${f}_$b.tif; done; done
E="--extent -6.5e6 -6.5e6 6.5e6 6.5e6 --size 1300 1300 -r bilinear --crs EPSG:3031"
wxy warp glorys_uv_1.tif so.zarr --v-source glorys_uv_2.tif --frame east-north $E --array /u --v-output /v
wxy warp glorys_uv_1.tif so_plain.zarr $E --array /u
wxy warp glorys_uv_2.tif so_plain.zarr $E --array /v
wxy warp arctic_native_vxvy_1.tif arctic.zarr --v-source arctic_native_vxvy_2.tif --frame grid \
  --source-crs "+proj=stere +lon_0=-45 +lat_0=90 +k=1 +R=6378273 +no_defs" --crs EPSG:4326 \
  --extent -180.04 49.96875 179.96 90.03125 --size 4500 641 -r bilinear --array /u --v-output /v
python compare_wxy.py    # -> compare_wxy.json

gdal raster reproject-uv glorys_uv.tif plug_3031.tif --frame east-north --dst-crs EPSG:3031 \
  --resolution 10000,10000 --bbox -6.5e6,-6.5e6,6.5e6,6.5e6
gdal raster reproject-uv arctic_native_vxvy.tif plug_arctic.tif --frame grid --dst-crs EPSG:4326 \
  --size 4500,641 --bbox -180.04,49.96875,179.96,90.03125
python compare_plugin.py # -> compare_plugin.json
```

`uvrot.py` is the reference: the rotation written with osgeo.osr and
numpy, independent of wxy and of the plugin. The JSON files hold the
numbers quoted in the note.
