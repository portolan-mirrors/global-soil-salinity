# Soil sodicity (ESP), yearly 1 km maps, 1980-2024 (%)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-soil-salinity/esp/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-soil-salinity) · [Report a problem](https://github.com/portolan-mirrors/global-soil-salinity/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-soil-salinity)

Yearly global maps of soil sodicity: the exchangeable sodium percentage (ESP), in %, at 1 km, for 1980 to 2024. Made by Tiantian Wang (Institute of Geographic Sciences and Natural Resources Research) and published as [Zenodo record 16430116](https://zenodo.org/records/16430116), version 2.0 of 2025-07-26. The record: "We provide high-resolution (1 km × 1 km) global maps of soil salinity and sodicity from 1980 to 2024 in GeoTIFF file format in WGS84 for each year."

Why it matters, in [FAO Soils Bulletin 39](https://www.fao.org/4/x5871e/x5871e05.htm): "As the proportion of exchangeable sodium increases, the soil tends to become more dispersed which results in the breakdown of soil aggregates and lowers the permeability of the soil to air and water." In 2024, 5.0 % of the mapped pixels are moderate or higher (class 3 and above), against 7.1 % in 1980, over each year's own mask (see Known issues).

This collection has 45 items, one per year, in 5 decade subcatalogs. Each item has these assets:

- `data`: a lossless COG copy of the upstream GeoTIFF. uint32 values; multiply by 0.001 for % (the record: "the scale factor for ECe and ESP maps is 0.001"). 4294967295 is nodata. The scale, unit and nodata are in the file and in `bands`.
- `classes`: uint8, the class of each pixel in sodicity classes (table below), with the class colours embedded. The data browser draws it at full resolution.
- `source`: Zenodo's original file, linked in place.
- `web-classes` (1980 and 2024) and `web-values` (2024): Web Mercator display copies (zoom 8, nearest neighbour) that the styles draw, because maplibre-cog-protocol reads only EPSG:3857. Use `data` for analysis.

## Classes

From [FAO Soils Bulletin 39 (Abrol, Yadav and Massoud 1988), chapter 4](https://www.fao.org/4/x5871e/x5871e05.htm). Each class is lower bound ≤ value < upper bound, so a value exactly on an edge belongs to the upper class: ESP 15.000 % is class 5 although FAO 39's sodic limit is "above 15". The colours are this mirror's.

| Class | ESP (%) | FAO 39 | Colour |
|---:|---|---|---|
| 1 Very low | 0 to < 2 | Below the lowest FAO 39 limit (this mirror's split) | `#e2ebf3` |
| 2 Low | 2 to < 6 | Below the lower limit FAO 39 mentions for some soils (6) | `#9ecae1` |
| 3 Moderate | 6 to < 10 | At or above FAO 39's lower limit for some soils (6) | `#4292c6` |
| 4 High, not sodic | 10 to < 15 | Yields of sensitive crops seriously affected above about 10 (FAO 39, Table 32) | `#08519c` |
| 5 Sodic or at the limit | ≥ 15 | FAO 39 defines sodic soils as ESP above 15; this class also holds pixels at exactly 15 | `#d7301f` |

## What the maps hold

Measured by `tools/make_cogs.py` over every valid pixel (202,239,814 in 2024, 21.674 % of the grid). Each year is measured over its own mask, which is not the same in every year (see Known issues). Values in %; class columns are shares of valid pixels.

| Year | Mean | Median | 99th pct | Max | Very low | Low | Moderate | High, not sodic | Sodic or at the limit |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1980 | 1.995 | 1.479 | 9.634 | 23.601 | 70.1 % | 22.8 % | 6.3 % | 0.8 % | 0.004 % |
| 1981 | 1.959 | 1.476 | 9.384 | 35.416 | 70.4 % | 23.0 % | 6.0 % | 0.6 % | 0.004 % |
| 1982 | 2.035 | 1.506 | 9.389 | 23.223 | 69.4 % | 23.9 % | 6.1 % | 0.6 % | 0.003 % |
| 1983 | 2.081 | 1.525 | 9.695 | 19.677 | 69.0 % | 23.7 % | 6.5 % | 0.8 % | 0.004 % |
| 1984 | 2.107 | 1.519 | 9.894 | 24.198 | 69.2 % | 23.1 % | 6.7 % | 0.9 % | 0.008 % |
| 1985 | 2.041 | 1.516 | 9.247 | 25.285 | 68.3 % | 25.1 % | 6.0 % | 0.6 % | 0.010 % |
| 1986 | 1.997 | 1.523 | 8.999 | 49.771 | 68.5 % | 25.4 % | 5.6 % | 0.5 % | 0.015 % |
| 1987 | 1.981 | 1.507 | 8.888 | 25.987 | 69.5 % | 24.4 % | 5.7 % | 0.4 % | 0.008 % |
| 1988 | 2.000 | 1.510 | 8.903 | 35.844 | 69.0 % | 25.0 % | 5.6 % | 0.4 % | 0.008 % |
| 1989 | 2.035 | 1.537 | 9.116 | 34.152 | 67.7 % | 25.8 % | 5.9 % | 0.5 % | 0.015 % |
| 1990 | 1.987 | 1.506 | 8.957 | 26.416 | 69.4 % | 24.5 % | 5.7 % | 0.4 % | 0.012 % |
| 1991 | 2.048 | 1.536 | 9.140 | 26.722 | 68.4 % | 25.1 % | 5.9 % | 0.5 % | 0.010 % |
| 1992 | 1.983 | 1.526 | 9.013 | 26.146 | 68.6 % | 25.4 % | 5.5 % | 0.4 % | 0.007 % |
| 1993 | 1.974 | 1.511 | 8.954 | 24.997 | 69.7 % | 24.3 % | 5.5 % | 0.4 % | 0.009 % |
| 1994 | 1.985 | 1.518 | 8.912 | 26.714 | 68.6 % | 25.4 % | 5.5 % | 0.4 % | 0.005 % |
| 1995 | 1.943 | 1.511 | 8.871 | 23.514 | 69.9 % | 24.6 % | 5.1 % | 0.4 % | 0.011 % |
| 1996 | 1.957 | 1.523 | 8.983 | 47.951 | 69.1 % | 25.2 % | 5.3 % | 0.5 % | 0.024 % |
| 1997 | 1.937 | 1.515 | 8.820 | 27.970 | 69.5 % | 24.9 % | 5.2 % | 0.4 % | 0.010 % |
| 1998 | 1.944 | 1.510 | 8.844 | 21.826 | 70.0 % | 24.3 % | 5.3 % | 0.4 % | 0.010 % |
| 1999 | 1.949 | 1.518 | 8.990 | 33.621 | 69.6 % | 24.6 % | 5.4 % | 0.4 % | 0.014 % |
| 2000 | 1.664 | 1.254 | 9.329 | 42.786 | 71.6 % | 22.3 % | 5.4 % | 0.6 % | 0.036 % |
| 2001 | 1.713 | 1.295 | 9.428 | 32.217 | 71.7 % | 21.7 % | 6.0 % | 0.6 % | 0.038 % |
| 2002 | 1.690 | 1.260 | 9.179 | 31.186 | 71.5 % | 22.1 % | 5.9 % | 0.5 % | 0.020 % |
| 2003 | 1.667 | 1.291 | 9.038 | 27.136 | 72.0 % | 22.0 % | 5.5 % | 0.5 % | 0.018 % |
| 2004 | 1.700 | 1.289 | 9.233 | 26.214 | 71.4 % | 22.1 % | 5.9 % | 0.5 % | 0.021 % |
| 2005 | 1.705 | 1.292 | 9.264 | 23.194 | 71.6 % | 22.0 % | 5.8 % | 0.6 % | 0.021 % |
| 2006 | 1.707 | 1.277 | 9.253 | 33.897 | 71.7 % | 21.8 % | 5.9 % | 0.6 % | 0.030 % |
| 2007 | 1.703 | 1.292 | 9.228 | 31.404 | 71.4 % | 22.3 % | 5.7 % | 0.6 % | 0.037 % |
| 2008 | 1.727 | 1.272 | 9.530 | 40.961 | 71.4 % | 21.8 % | 6.1 % | 0.7 % | 0.046 % |
| 2009 | 1.688 | 1.276 | 9.103 | 29.295 | 71.3 % | 22.6 % | 5.6 % | 0.5 % | 0.025 % |
| 2010 | 1.696 | 1.272 | 9.274 | 25.162 | 71.6 % | 21.7 % | 6.0 % | 0.6 % | 0.030 % |
| 2011 | 1.689 | 1.271 | 9.278 | 32.154 | 71.6 % | 21.9 % | 5.9 % | 0.6 % | 0.037 % |
| 2012 | 1.692 | 1.257 | 9.345 | 43.602 | 71.5 % | 22.0 % | 5.9 % | 0.6 % | 0.027 % |
| 2013 | 1.689 | 1.254 | 9.226 | 33.633 | 71.7 % | 21.7 % | 6.0 % | 0.6 % | 0.021 % |
| 2014 | 1.689 | 1.274 | 9.102 | 26.092 | 71.8 % | 21.6 % | 6.1 % | 0.5 % | 0.010 % |
| 2015 | 1.662 | 1.274 | 8.866 | 22.848 | 71.8 % | 22.2 % | 5.6 % | 0.3 % | 0.007 % |
| 2016 | 1.662 | 1.287 | 8.812 | 43.364 | 72.3 % | 21.5 % | 5.9 % | 0.3 % | 0.006 % |
| 2017 | 1.691 | 1.288 | 8.994 | 23.053 | 71.8 % | 21.7 % | 6.1 % | 0.4 % | 0.010 % |
| 2018 | 1.652 | 1.277 | 9.001 | 26.643 | 72.2 % | 21.8 % | 5.6 % | 0.4 % | 0.013 % |
| 2019 | 1.699 | 1.298 | 8.808 | 23.661 | 71.1 % | 22.8 % | 5.7 % | 0.3 % | 0.009 % |
| 2020 | 1.714 | 1.308 | 9.029 | 25.314 | 71.7 % | 21.8 % | 6.1 % | 0.4 % | 0.016 % |
| 2021 | 2.064 | 1.563 | 9.082 | 24.567 | 67.7 % | 25.8 % | 6.0 % | 0.5 % | 0.019 % |
| 2022 | 2.002 | 1.549 | 8.851 | 24.060 | 68.5 % | 25.7 % | 5.5 % | 0.4 % | 0.013 % |
| 2023 | 2.082 | 1.553 | 8.826 | 24.566 | 67.0 % | 26.9 % | 5.7 % | 0.4 % | 0.012 % |
| 2024 | 1.985 | 1.543 | 8.409 | 24.584 | 68.1 % | 26.8 % | 4.8 % | 0.2 % | 0.005 % |

## Read it

List the items with DuckDB (the item index has one row per year):

```sql
SELECT id, "gss:year" AS year, assets.data.href AS cog
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-soil-salinity/esp/items.parquet')
ORDER BY year
LIMIT 3;
```

Output:

```text
('esp-1980', 1980, 'https://data.source.coop/portolan-mirrors/global-soil-salinity/esp/1980s/esp-1980/data.tif')
('esp-1981', 1981, 'https://data.source.coop/portolan-mirrors/global-soil-salinity/esp/1980s/esp-1981/data.tif')
('esp-1982', 1982, 'https://data.source.coop/portolan-mirrors/global-soil-salinity/esp/1980s/esp-1982/data.tif')
```

The [agent guide](AGENTS.md) reads one point and a three-year series with rasterio, and the [catalog agent guide](../AGENTS.md) joins both collections.

## Fit for use

- Fit for: comparing soil sodicity between regions at a global or national scale, and screening where crops may be limited, read through the classes above (FAO 39 gives the limits 6, 10 and 15 and reports sensitive crops seriously affected above about 10; the split at 2 is this mirror's).
- Not fit for: decisions about one field or farm (a pixel is about 1 km, and the values are model estimates with no stated depth or uncertainty); reading a change between two years as a soil trend without checking the steps and the coverage below.

## Known issues

- The soil sodicity series has steps: the mean or the 99th percentile changes by more than five times its median year-on-year change in 2000, 2021 (measured; the record gives no cause). Treat a difference across these years as possibly a change of method or input, not only of soil.
- Almost no pixel reaches FAO 39's sodic limit (ESP above 15): 9,687 of 202,239,814 valid pixels in 2024 are in class 5, ESP 15 % or more (exactly 15 included); maximum 24.584 %. The classes therefore split the non-sodic range at FAO 39's other limits (6, 10) and at 2 (this mirror's split, for legibility).
- The [catalog README](../README.md#known-issues) lists the issues of the record and the grid that both collections share: no stated depth or uncertainty, coverage that differs by year, and pixel size.

## Source and licence

- Source: [Zenodo record 16430116](https://zenodo.org/records/16430116) (DOI [10.5281/zenodo.16430116](https://doi.org/10.5281/zenodo.16430116)), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Cite the record: Wang, Tiantian (2025). *Improved global soil salinity and sodicity mapping from 1980 to 2024 through Box-Cox-based sample transformation and feature optimization* (Version 2.0). Zenodo. https://doi.org/10.5281/zenodo.16430116
- Mirror: [global-soil-salinity](https://github.com/portolan-mirrors/global-soil-salinity), tracking issue [portolan-data#68](https://github.com/portolan-sdi/portolan-data/issues/68). Contact: nissim@radiant.earth.

## Provenance

`tools/zenodo.py` downloads each GeoTIFF whole from Zenodo (one request at a time) and checks Zenodo's md5. `tools/make_cogs.py` rewrites it as a COG with GDAL (same values: every row is compared with the source), adds the scale, unit and nodata, classifies every pixel, and measures the statistics. `tools/make_overview.py` renders the overview and `tools/make_thumbnail.py` the thumbnail. `tools/build_catalog.py` writes this page.
