# Agent guide: Soil sodicity (ESP), yearly 1 km maps, 1980-2024 (%)

Every claim here is quoted from the Zenodo record or FAO Soils Bulletin 39, or measured from the data by `tools/make_cogs.py`.

## Layout

- Collection `esp`, items `esp-<year>` for 1980 to 2024, under decade subcatalogs: `esp/<decade>/esp-<year>/` (for example `esp/2020s/esp-2024/`).
- Item index: `https://data.source.coop/portolan-mirrors/global-soil-salinity/esp/items.parquet` (stac-geoparquet, one row per year; `gss:year` is the year, `assets.data.href` the COG).
- Per item: `data.tif` (the values), `classes.tif` (the classes), and `source` (Zenodo's file).

## Values

- `data.tif` is uint32. % = value x 0.001. GDAL and rasterio read the scale (`src.scales[0]`), the offset (0) and the unit from the file; most readers do not apply them for you.
- Nodata is 4294967295 (`src.nodata`). Mask it before any arithmetic: 4294967295 x 0.001 is a plausible-looking 4,294,967 %.
- The `bands[0].statistics` in the items are of the stored integers, not of %.
- CRS EPSG:4326, 43200 x 21600 pixels of 30 arc-seconds from 180 W, 90 N. All years share the grid, so pixel (row, col) is the same place in every year.
- `classes.tif`: 1 to 5 as in the collection README, 0 for nodata. A value on an edge belongs to the upper class.

## Recipes

Every recipe below was run against the publication.

```sql
SELECT id, "gss:year" AS year, assets.data.href AS cog
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-soil-salinity/esp/items.parquet')
ORDER BY year
LIMIT 3;
```

```python
import rasterio

url = "https://data.source.coop/portolan-mirrors/global-soil-salinity/esp/2020s/esp-2024/data.tif"
with rasterio.open(url) as src:
    raw = next(src.sample([(45.3, 37.8)]))[0]
    scale, nodata = src.scales[0], src.nodata
print(None if raw == nodata else round(raw * scale, 3), "%")
```

The last three years at the same point:

```python
import duckdb, rasterio

rows = duckdb.sql("""SELECT "gss:year", assets.data.href
    FROM read_parquet('https://data.source.coop/portolan-mirrors/global-soil-salinity/esp/items.parquet') ORDER BY 1""").fetchall()
for year, href in rows[-3:]:
    with rasterio.open(href) as src:
        raw = next(src.sample([(45.3, 37.8)]))[0]
        print(year, None if raw == src.nodata else round(raw * src.scales[0], 3))
```

## Quirks

- The Zenodo record states no soil depth, no sampling method and no uncertainty, and links no paper. Treat the values as the authors' model estimates for an unstated depth.
- The record gives the nodata as "4.2949673e+09"; the files declare 4294967295 (the uint32 maximum), which this mirror uses.
- Pixels are 30 arc-seconds (0.00833 degrees), "1 km" in the record: about 0.93 km at the equator, narrower east-west toward the poles. Class shares in the collection README are shares of pixels, not of area.
- Coverage differs by year: the valid pixels per year range from 195,651,917 to 202,608,543, and the northernmost valid row is at 1980-1991: 80 N; 1992: 83.62 N; 1993-2020: 83.58 N; 2021-2024: 83.62 N. Yearly statistics and class shares are over each year's own mask: compare years only over pixels valid in both.
- The series has steps: the mean or the 99th percentile changes by more than five times its median year-on-year change in 2000, 2021 (measured; the record gives no cause). Treat a difference across these years as possibly a change of method or input, not only of soil.
- Almost no pixel reaches FAO 39's sodic limit (ESP above 15): 9,687 of 202,239,814 valid pixels in 2024, maximum 24.584 %. The classes therefore split the non-sodic range at FAO 39's other limits (6, 10) and at 2 (this mirror's split, for legibility).
- Read the COGs on Source Cooperative, not Zenodo's `source` files: those are striped (no tiles, no overviews), and Zenodo throttles heavy readers.
