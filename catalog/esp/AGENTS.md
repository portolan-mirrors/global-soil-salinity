# Agent guide: Soil sodicity (ESP), yearly 1 km maps, 1980-2024 (%)

Read the [catalog agent guide](../AGENTS.md) first: the value encoding, nodata, grid and layout rules there apply here.

- Collection `esp`: exchangeable sodium percentage (ESP), % = value x 0.001. Items `esp-1980` to `esp-2024`; index `https://data.source.coop/portolan-mirrors/global-soil-salinity/esp/items.parquet`.
- `classes.tif` values, sodicity classes (limits from FAO Soils Bulletin 39, chapter 4): 1 = Very low (0 to 2 %); 2 = Low (2 to 6 %); 3 = Moderate (6 to 10 %); 4 = High, not sodic (10 to 15 %); 5 = Sodic (above 15 %).

## Recipes

Each output below was recorded by running the recipe against the publication (`tools/doc_outputs.py`).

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

One point near Lake Urmia, Iran, in 2024:

```python
import rasterio

url = "https://data.source.coop/portolan-mirrors/global-soil-salinity/esp/2020s/esp-2024/data.tif"
with rasterio.open(url) as src:
    raw = next(src.sample([(45.6, 38.1)]))[0]
    scale, nodata = src.scales[0], src.nodata
print(None if raw == nodata else round(raw * scale, 3), "%")
```

Output:

```text
2.108 %
```

The last three years at the same point, through the item index:

```python
import duckdb, rasterio

rows = duckdb.sql("""SELECT "gss:year", assets.data.href
    FROM read_parquet('https://data.source.coop/portolan-mirrors/global-soil-salinity/esp/items.parquet') ORDER BY 1""").fetchall()
for year, href in rows[-3:]:
    with rasterio.open(href) as src:
        raw = next(src.sample([(45.6, 38.1)]))[0]
        print(year, None if raw == src.nodata else round(raw * src.scales[0], 3))
```

Output:

```text
2022 4.171
2023 2.038
2024 2.108
```

## Quirks

- The soil sodicity series has steps: the mean or the 99th percentile changes by more than five times its median year-on-year change in 2000, 2021 (measured; the record gives no cause). Treat a difference across these years as possibly a change of method or input, not only of soil.
- Almost no pixel reaches FAO 39's sodic limit (ESP above 15): 9,687 of 202,239,814 valid pixels in 2024, maximum 24.584 %. The classes therefore split the non-sodic range at FAO 39's other limits (6, 10) and at 2 (this mirror's split, for legibility).
