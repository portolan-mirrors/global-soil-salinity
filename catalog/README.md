# Global soil salinity and sodicity, 1980-2024

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-soil-salinity/catalog.json) · [Source repository](https://github.com/portolan-mirrors/global-soil-salinity) · [Report a problem](https://github.com/portolan-mirrors/global-soil-salinity/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-soil-salinity)

A [Portolan](https://www.portolan-sdi.org/) mirror of Tiantian Wang's global maps of soil salinity and sodicity, version 2.0 ([Zenodo record 16430116](https://zenodo.org/records/16430116), 2025-07-26). The record: "We introduce a novel framework that leverages the Box-Cox transformation to address the skewed distribution of samples and incorporates additional critical predictors to enhance the accuracy of soil salinity (measured as electrical conductivity of the saturated soil extract, ECe) and sodicity (measured as exchangeable sodium percentage, ESP) estimates." "We provide high-resolution (1 km × 1 km) global maps of soil salinity and sodicity from 1980 to 2024 in GeoTIFF file format in WGS84 for each year."

| Collection | Items | What it holds |
|---|---:|---|
| [Soil salinity (ECe), yearly 1 km maps, 1980-2024 (dS/m)](./ece/collection.json) | 45 | Electrical conductivity of the saturated soil extract (ece), dS/m, 1980 to 2024; classes: FAO salinity classes |
| [Soil sodicity (ESP), yearly 1 km maps, 1980-2024 (%)](./esp/collection.json) | 45 | Exchangeable sodium percentage (esp), %, 1980 to 2024; classes: sodicity classes |

Zenodo's GeoTIFFs are striped, not cloud-optimized, so this mirror hosts lossless COG copies (same uint32 values), adds the scale (0.001) and nodata to the band metadata, and adds a class COG per year for the map: FAO salinity classes for ECe ([FAO Soils Bulletin 39](https://www.fao.org/4/x5871e/x5871e00.htm), Table 10) and sodicity classes from the same bulletin's limits for ESP. Each collection README lists the classes and per-year statistics; the [agent guide](AGENTS.md) has recipes and quirks.

## Source and licence

- Data: [Zenodo record 16430116](https://zenodo.org/records/16430116), DOI [10.5281/zenodo.16430116](https://doi.org/10.5281/zenodo.16430116), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Cite: Wang, Tiantian (2025). *Improved global soil salinity and sodicity mapping from 1980 to 2024 through Box-Cox-based sample transformation and feature optimization* (Version 2.0). Zenodo. https://doi.org/10.5281/zenodo.16430116
- Mirror tooling: [https://github.com/portolan-mirrors/global-soil-salinity](https://github.com/portolan-mirrors/global-soil-salinity) (Apache-2.0). Tracking issue: [portolan-data#68](https://github.com/portolan-sdi/portolan-data/issues/68). Contact: nissim@radiant.earth.

## How this mirror stays current

A weekly GitHub Actions job asks Zenodo for the newest version of the record (one request). When nothing changed it stops. A new version's changed files are downloaded, converted and published; unchanged files keep their COGs. See the [repository README](https://github.com/portolan-mirrors/global-soil-salinity#how-this-mirror-stays-current).
