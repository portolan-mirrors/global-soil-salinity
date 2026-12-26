# Soil salinity (ECe), yearly 1 km maps, 1980-2024 (dS/m)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-soil-salinity/ece/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-soil-salinity) · [Report a problem](https://github.com/portolan-mirrors/global-soil-salinity/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-soil-salinity)

Yearly global maps of soil salinity: the electrical conductivity of the saturated soil extract (ECe), in dS/m, at 1 km, for 1980 to 2024. Made by Tiantian Wang (Institute of Geographic Sciences and Natural Resources Research) and published as [Zenodo record 16430116](https://zenodo.org/records/16430116), version 2.0 of 2025-07-26. The record: "We provide high-resolution (1 km × 1 km) global maps of soil salinity and sodicity from 1980 to 2024 in GeoTIFF file format in WGS84 for each year."

Why it matters, in [FAO Soils Bulletin 39](https://www.fao.org/4/x5871e/x5871e04.htm): "Excess soil salinity causes poor and spotty stands of crops, uneven and stunted growth and poor yields, the extent depending on the degree of salinity." In 2024, 7.2 % of the mapped pixels are moderately saline or higher (class 3 and above), against 2.0 % in 1980, over each year's own mask (see Known issues).

This collection has 45 items, one per year, in 5 decade subcatalogs. Each item has these assets:

- `data`: a lossless COG copy of the upstream GeoTIFF. uint32 values; multiply by 0.001 for dS/m (the record: "the scale factor for ECe and ESP maps is 0.001"). 4294967295 is nodata. The scale, unit and nodata are in the file and in `bands`.
- `classes`: uint8, the class of each pixel in FAO salinity classes (table below), with the class colours embedded. The data browser draws it at full resolution.
- `source`: Zenodo's original file, linked in place.
- `web-classes` (1980 and 2024) and `web-values` (2024): Web Mercator display copies (zoom 8, nearest neighbour) that the styles draw, because maplibre-cog-protocol reads only EPSG:3857. Use `data` for analysis.

## Classes

From [FAO Soils Bulletin 39 (Abrol, Yadav and Massoud 1988), Table 10, "Soil salinity classes and crop growth"](https://www.fao.org/4/x5871e/x5871e04.htm). Each class is lower bound ≤ value < upper bound, so a value exactly on an edge belongs to the upper class: 16.000 dS/m is class 5, 15.999 class 4. FAO's table gives the ranges without saying where an edge value falls, except that its top class is "> 16"; the colours are this mirror's.

| Class | ECe (dS/m) | FAO 39 | Colour |
|---:|---|---|---|
| 1 Non saline | 0 to < 2 | Salinity effects negligible | `#ebe8c3` |
| 2 Slightly saline | 2 to < 4 | Yields of sensitive crops may be restricted | `#fec44f` |
| 3 Moderately saline | 4 to < 8 | Yields of many crops are restricted | `#fd8d3c` |
| 4 Strongly saline | 8 to < 16 | Only tolerant crops yield satisfactorily | `#e31a1c` |
| 5 Very strongly saline | ≥ 16 | Only a few very tolerant crops yield satisfactorily | `#800026` |

## What the maps hold

Measured by `tools/make_cogs.py` over every valid pixel (202,239,814 in 2024, 21.674 % of the grid). Each year is measured over its own mask, which is not the same in every year (see Known issues). Values in dS/m; class columns are shares of valid pixels.

| Year | Mean | Median | 99th pct | Max | Non saline | Slightly saline | Moderately saline | Strongly saline | Very strongly saline |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1980 | 1.033 | 0.715 | 4.541 | 22.285 | 84.7 % | 13.4 % | 1.9 % | 0.020 % | 0.000 % |
| 1981 | 1.028 | 0.728 | 4.656 | 23.103 | 85.7 % | 12.1 % | 2.1 % | 0.027 % | 0.000 % |
| 1982 | 1.019 | 0.684 | 4.642 | 31.287 | 85.2 % | 12.7 % | 2.1 % | 0.015 % | 0.001 % |
| 1983 | 1.047 | 0.688 | 4.808 | 31.487 | 84.2 % | 13.3 % | 2.4 % | 0.034 % | 0.001 % |
| 1984 | 1.033 | 0.678 | 4.779 | 22.844 | 84.6 % | 12.9 % | 2.5 % | 0.031 % | 0.000 % |
| 1985 | 1.137 | 0.708 | 6.089 | 25.183 | 83.3 % | 12.2 % | 4.4 % | 0.1 % | 0.001 % |
| 1986 | 1.226 | 0.751 | 6.526 | 23.825 | 81.2 % | 12.9 % | 5.6 % | 0.2 % | 0.004 % |
| 1987 | 1.214 | 0.759 | 6.644 | 24.832 | 82.4 % | 11.7 % | 5.6 % | 0.3 % | 0.004 % |
| 1988 | 1.172 | 0.718 | 6.117 | 23.214 | 82.4 % | 12.3 % | 5.2 % | 0.1 % | 0.001 % |
| 1989 | 1.186 | 0.724 | 6.109 | 65.744 | 81.8 % | 12.8 % | 5.2 % | 0.2 % | 0.003 % |
| 1990 | 1.204 | 0.731 | 6.444 | 23.463 | 82.1 % | 12.0 % | 5.7 % | 0.2 % | 0.003 % |
| 1991 | 1.170 | 0.739 | 5.913 | 25.189 | 82.0 % | 13.4 % | 4.4 % | 0.1 % | 0.004 % |
| 1992 | 1.189 | 0.760 | 6.067 | 60.866 | 81.9 % | 13.3 % | 4.7 % | 0.2 % | 0.005 % |
| 1993 | 1.125 | 0.707 | 5.821 | 26.452 | 83.3 % | 12.5 % | 4.1 % | 0.1 % | 0.001 % |
| 1994 | 1.180 | 0.750 | 5.838 | 24.809 | 81.6 % | 13.8 % | 4.4 % | 0.1 % | 0.004 % |
| 1995 | 1.171 | 0.741 | 6.121 | 27.429 | 82.5 % | 12.6 % | 4.8 % | 0.1 % | 0.001 % |
| 1996 | 1.164 | 0.707 | 6.231 | 56.638 | 82.6 % | 12.4 % | 4.9 % | 0.2 % | 0.002 % |
| 1997 | 1.148 | 0.729 | 6.003 | 28.338 | 83.1 % | 12.4 % | 4.4 % | 0.1 % | 0.001 % |
| 1998 | 1.191 | 0.751 | 6.268 | 27.266 | 82.3 % | 12.2 % | 5.3 % | 0.2 % | 0.000 % |
| 1999 | 1.146 | 0.723 | 6.040 | 45.280 | 82.9 % | 12.5 % | 4.5 % | 0.1 % | 0.001 % |
| 2000 | 1.147 | 0.913 | 4.493 | 28.250 | 83.0 % | 14.9 % | 2.1 % | 0.009 % | 0.000 % |
| 2001 | 1.156 | 0.910 | 4.553 | 49.684 | 82.3 % | 15.5 % | 2.3 % | 0.005 % | 0.000 % |
| 2002 | 1.146 | 0.908 | 4.531 | 25.443 | 83.0 % | 14.8 % | 2.2 % | 0.012 % | 0.000 % |
| 2003 | 1.104 | 0.899 | 4.295 | 20.794 | 84.8 % | 13.7 % | 1.5 % | 0.009 % | 0.000 % |
| 2004 | 1.128 | 0.909 | 4.352 | 22.375 | 83.7 % | 14.5 % | 1.8 % | 0.004 % | 0.000 % |
| 2005 | 1.107 | 0.891 | 4.307 | 19.714 | 84.6 % | 13.8 % | 1.7 % | 0.005 % | 0.000 % |
| 2006 | 1.115 | 0.895 | 4.348 | 19.196 | 83.9 % | 14.4 % | 1.7 % | 0.008 % | 0.000 % |
| 2007 | 1.132 | 0.897 | 4.416 | 20.129 | 83.3 % | 14.9 % | 1.9 % | 0.006 % | 0.000 % |
| 2008 | 1.129 | 0.900 | 4.400 | 19.704 | 83.4 % | 14.7 % | 1.8 % | 0.005 % | 0.000 % |
| 2009 | 1.112 | 0.887 | 4.366 | 20.461 | 84.0 % | 14.2 % | 1.8 % | 0.006 % | 0.000 % |
| 2010 | 1.099 | 0.915 | 4.184 | 18.539 | 84.7 % | 14.0 % | 1.3 % | 0.005 % | 0.000 % |
| 2011 | 1.121 | 0.908 | 4.367 | 20.096 | 84.4 % | 13.8 % | 1.8 % | 0.007 % | 0.000 % |
| 2012 | 1.135 | 0.929 | 4.325 | 17.404 | 83.5 % | 14.8 % | 1.7 % | 0.008 % | 0.000 % |
| 2013 | 1.137 | 0.928 | 4.378 | 20.148 | 83.8 % | 14.4 % | 1.8 % | 0.006 % | 0.000 % |
| 2014 | 1.163 | 0.951 | 4.426 | 14.833 | 82.7 % | 15.4 % | 2.0 % | 0.006 % | 0.0 % |
| 2015 | 1.168 | 0.964 | 4.283 | 17.589 | 82.1 % | 16.3 % | 1.6 % | 0.020 % | 0.000 % |
| 2016 | 1.157 | 0.960 | 4.343 | 17.249 | 82.9 % | 15.3 % | 1.7 % | 0.015 % | 0.000 % |
| 2017 | 1.159 | 0.945 | 4.364 | 14.630 | 82.4 % | 15.8 % | 1.8 % | 0.008 % | 0.0 % |
| 2018 | 1.128 | 0.935 | 4.235 | 18.305 | 84.0 % | 14.4 % | 1.5 % | 0.006 % | 0.000 % |
| 2019 | 1.181 | 0.971 | 4.358 | 17.036 | 81.6 % | 16.7 % | 1.7 % | 0.017 % | 0.000 % |
| 2020 | 1.187 | 0.957 | 4.488 | 22.587 | 82.0 % | 15.8 % | 2.1 % | 0.005 % | 0.000 % |
| 2021 | 1.296 | 0.775 | 6.847 | 29.737 | 79.7 % | 13.4 % | 6.6 % | 0.3 % | 0.001 % |
| 2022 | 1.272 | 0.774 | 6.700 | 31.388 | 80.2 % | 13.5 % | 6.1 % | 0.3 % | 0.001 % |
| 2023 | 1.599 | 1.108 | 6.938 | 23.804 | 71.6 % | 20.3 % | 7.7 % | 0.4 % | 0.005 % |
| 2024 | 1.543 | 1.083 | 6.614 | 21.157 | 72.8 % | 20.0 % | 6.9 % | 0.3 % | 0.002 % |

## Read it

List the items with DuckDB (the item index has one row per year):

```sql
SELECT id, "gss:year" AS year, assets.data.href AS cog
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-soil-salinity/ece/items.parquet')
ORDER BY year
LIMIT 3;
```

Output:

```text
('ece-1980', 1980, 'https://data.source.coop/portolan-mirrors/global-soil-salinity/ece/1980s/ece-1980/data.tif')
('ece-1981', 1981, 'https://data.source.coop/portolan-mirrors/global-soil-salinity/ece/1980s/ece-1981/data.tif')
('ece-1982', 1982, 'https://data.source.coop/portolan-mirrors/global-soil-salinity/ece/1980s/ece-1982/data.tif')
```

The [agent guide](AGENTS.md) reads one point and a three-year series with rasterio, and the [catalog agent guide](../AGENTS.md) joins both collections.

## Fit for use

- Fit for: comparing soil salinity between regions at a global or national scale, and screening where crops may be limited, read through the classes above (FAO 39 Table 10 states the crop effect of each).
- Not fit for: decisions about one field or farm (a pixel is about 1 km, and the values are model estimates with no stated depth or uncertainty); reading a change between two years as a soil trend without checking the steps and the coverage below.

## Known issues

- The soil salinity series has steps: the mean or the 99th percentile changes by more than five times its median year-on-year change in 1985, 2000, 2021, 2023 (measured; the record gives no cause). Treat a difference across these years as possibly a change of method or input, not only of soil.
- The [catalog README](../README.md#known-issues) lists the issues of the record and the grid that both collections share: no stated depth or uncertainty, coverage that differs by year, and pixel size.

## Source and licence

- Source: [Zenodo record 16430116](https://zenodo.org/records/16430116) (DOI [10.5281/zenodo.16430116](https://doi.org/10.5281/zenodo.16430116)), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Cite the record: Wang, Tiantian (2025). *Improved global soil salinity and sodicity mapping from 1980 to 2024 through Box-Cox-based sample transformation and feature optimization* (Version 2.0). Zenodo. https://doi.org/10.5281/zenodo.16430116
- Mirror: [global-soil-salinity](https://github.com/portolan-mirrors/global-soil-salinity), tracking issue [portolan-data#68](https://github.com/portolan-sdi/portolan-data/issues/68). Contact: nissim@radiant.earth.

## Provenance

`tools/zenodo.py` downloads each GeoTIFF whole from Zenodo (one request at a time) and checks Zenodo's md5. `tools/make_cogs.py` rewrites it as a COG with GDAL (same values: every row is compared with the source), adds the scale, unit and nodata, classifies every pixel, and measures the statistics. `tools/make_overview.py` renders the overview and `tools/make_thumbnail.py` the thumbnail. `tools/build_catalog.py` writes this page.
