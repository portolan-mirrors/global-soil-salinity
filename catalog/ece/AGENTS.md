# Agent guide: Soil salinity (ECe), yearly 1 km maps, 1980-2024 (dS/m)

Read the [catalog agent guide](../AGENTS.md) first: the value encoding, nodata, grid and layout rules there apply here.

- Collection `ece`: electrical conductivity of the saturated soil extract (ECe), dS/m = value x 0.001. Items `ece-1980` to `ece-2024`; index `https://data.source.coop/portolan-mirrors/global-soil-salinity/ece/items.parquet`.
- `classes.tif` values, FAO salinity classes (FAO Soils Bulletin 39, Table 10): 1 = Non saline (0 to 2 dS/m); 2 = Slightly saline (2 to 4 dS/m); 3 = Moderately saline (4 to 8 dS/m); 4 = Strongly saline (8 to 16 dS/m); 5 = Very strongly saline (above 16 dS/m).

## Recipes

Each output below was recorded by running the recipe against the publication (`tools/doc_outputs.py`).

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

One point near Lake Urmia, Iran, in 2024:

```python
import rasterio

url = "https://data.source.coop/portolan-mirrors/global-soil-salinity/ece/2020s/ece-2024/data.tif"
with rasterio.open(url) as src:
    raw = next(src.sample([(45.6, 38.1)]))[0]
    scale, nodata = src.scales[0], src.nodata
print(None if raw == nodata else round(raw * scale, 3), "dS/m")
```

Output:

```text
5.294 dS/m
```

The last three years at the same point, through the item index:

```python
import duckdb, rasterio

rows = duckdb.sql("""SELECT "gss:year", assets.data.href
    FROM read_parquet('https://data.source.coop/portolan-mirrors/global-soil-salinity/ece/items.parquet') ORDER BY 1""").fetchall()
for year, href in rows[-3:]:
    with rasterio.open(href) as src:
        raw = next(src.sample([(45.6, 38.1)]))[0]
        print(year, None if raw == src.nodata else round(raw * src.scales[0], 3))
```

Output:

```text
2022 2.39
2023 5.342
2024 5.294
```

## Quirks

- The soil salinity series has steps: the mean or the 99th percentile changes by more than five times its median year-on-year change in 1985, 2000, 2021, 2023 (measured; the record gives no cause). Treat a difference across these years as possibly a change of method or input, not only of soil.
