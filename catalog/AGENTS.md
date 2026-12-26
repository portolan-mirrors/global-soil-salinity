# Agent guide: Global soil salinity and sodicity, 1980-2024

Every claim here is quoted from the Zenodo record or measured from the data. This guide holds the rules for both collections; each collection guide adds its units, classes, quirks and recipes.

Root: `https://data.source.coop/portolan-mirrors/global-soil-salinity/catalog.json`. Collections:

- `ece`: electrical conductivity of the saturated soil extract (ECe), dS/m; guide [ece/AGENTS.md](./ece/AGENTS.md).
- `esp`: exchangeable sodium percentage (ESP), %; guide [esp/AGENTS.md](./esp/AGENTS.md).

## Layout

- Items are `<collection>-<year>` under decade subcatalogs, `<collection>/<decade>/<collection>-<year>/` (for example `ece/2020s/ece-2024/`).
- Each collection has an item index, `<collection>/items.parquet` (stac-geoparquet, one row per year; `gss:year` is the year, `assets.data.href` the COG). Use it rather than walking the tree.
- Per item: `data.tif` (the values), `classes.tif` (the classes) and `source` (Zenodo's file). The years the styles draw (the newest and the oldest) also have `web-classes.tif` and, for the newest, `web-values.tif`: EPSG:3857 display copies for maplibre-cog-protocol, warped by nearest neighbour. Analyse `data.tif`, not them.

## Values and grid

- `data.tif` is uint32: multiply by 0.001. GDAL and rasterio read the scale (`src.scales[0]`), the offset (0) and the unit from the file; most readers do not apply them for you.
- Nodata is 4294967295 (`src.nodata`). Mask it before any arithmetic: 4294967295 x 0.001 is a plausible-looking 4,294,967.
- The `bands[0].statistics` in the items are of the stored integers.
- CRS EPSG:4326, 43200 x 21600 pixels of 30 arc-seconds from 180 W, 90 N. Every year of both collections shares the grid: pixel (row, col) is the same place in ECe and ESP and in every year. The year and the pixel are the only join keys.
- `classes.tif` is uint8, 1 to 5 with 0 for nodata. Each class is lower bound ≤ value < upper bound: a value on an edge belongs to the upper class.

## Both collections at once

Join the two item indexes on the year, then read the same window from both 2024 COGs (58 to 62 E, 43 to 46 N, around the former Aral Sea) and count the pixels that are moderately saline (ECe 4 dS/m or more) and at or above FAO 39's lower ESP limit (6 %):

```python
import duckdb, numpy as np, rasterio
from rasterio.windows import from_bounds

(ece, esp), = duckdb.sql("""SELECT a.assets.data.href, b.assets.data.href
    FROM read_parquet('https://data.source.coop/portolan-mirrors/global-soil-salinity/ece/items.parquet') a
    JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-soil-salinity/esp/items.parquet') b USING ("gss:year")
    WHERE "gss:year" = 2024""").fetchall()
arrays = []
for href in (ece, esp):
    with rasterio.open(href) as src:
        win = from_bounds(58.0, 43.0, 62.0, 46.0, src.transform)
        raw = src.read(1, window=win)
        arrays.append(np.ma.masked_equal(raw, src.nodata) * src.scales[0])
ece_v, esp_v = arrays
both = ~(ece_v.mask | esp_v.mask)
print("valid pixels:", int(both.sum()))
print("ECe >= 4 dS/m:", round(float((ece_v.data[both] >= 4).mean()), 3))
print("ESP >= 6 %:", round(float((esp_v.data[both] >= 6).mean()), 3))
print("both:", round(float(((ece_v.data >= 4) & (esp_v.data >= 6))[both].mean()), 3))
```

Output:

```text
valid pixels: 169179
ECe >= 4 dS/m: 0.382
ESP >= 6 %: 0.305
both: 0.116
```

## Quirks

- The Zenodo record states no soil depth, no sampling method and no uncertainty, and links no paper. Treat the values as the authors' model estimates for an unstated depth.
- A paper by the same first author covers the same years: [Wang, Dong, Lyu, Gao, Wang and Shi (2025), Remote Sensing of Environment 330, 114991](https://doi.org/10.1016/j.rse.2025.114991), *High-resolution global soil salinity and sodicity mapping (1980–2024): Box-Cox-based sample optimization, multi-source remote sensing features, and uncertainty quantification*. Its title says it quantifies uncertainty, but the record does not cite it, publishes no uncertainty layer, and this mirror could not read the article to confirm that it describes this exact release or to quote its accuracy.
- The record gives the nodata as "4.2949673e+09"; the files declare 4294967295 (the uint32 maximum), which this mirror uses.
- Pixels are 30 arc-seconds (0.00833 degrees), "1 km" in the record: about 0.93 km at the equator, narrower east-west toward the poles. Class shares in the collection READMEs are shares of pixels, not of area.
- Coverage differs by year (the same in both collections): 195,651,917 to 202,608,543 valid pixels a year, and the northernmost valid row is at 1980-1991: 80 N; 1992: 83.62 N; 1993-2020: 83.58 N; 2021-2024: 83.62 N. Yearly statistics and class shares are over each year's own mask: compare years only over pixels valid in both.
- Zenodo's `source` files are striped (no tiles, no overviews), and Zenodo throttles heavy readers: read the COGs on Source Cooperative.
