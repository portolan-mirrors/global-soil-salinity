# Agent guide: Global soil salinity and sodicity, 1980-2024

Every claim here is quoted from the Zenodo record or measured from the data.

Root: `https://data.source.coop/portolan-mirrors/global-soil-salinity/catalog.json`. Collections:

- `ece`: electrical conductivity of the saturated soil extract (ECe), dS/m, items `ece-<year>` (1980 to 2024); index `https://data.source.coop/portolan-mirrors/global-soil-salinity/ece/items.parquet`; guide [ece/AGENTS.md](./ece/AGENTS.md).
- `esp`: exchangeable sodium percentage (ESP), %, items `esp-<year>` (1980 to 2024); index `https://data.source.coop/portolan-mirrors/global-soil-salinity/esp/items.parquet`; guide [esp/AGENTS.md](./esp/AGENTS.md).

## What to know first

- The COGs are uint32: multiply by 0.001 (dS/m for ECe, % for ESP), and mask 4294967295 first.
- Both collections share one grid (EPSG:4326, 30 arc-seconds), so ECe and ESP of the same year align pixel for pixel; there are no join keys beyond the year and the pixel.
- Item ids are `<collection>-<year>`; item JSON lives under decade subcatalogs. Use the `items.parquet` index rather than walking the tree.
- Read the COGs on Source Cooperative. Zenodo's originals (`source` assets) are striped and Zenodo throttles heavy readers.
