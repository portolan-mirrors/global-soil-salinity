# Global soil salinity and sodicity 1980-2024: Portolan mirror

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-soil-salinity/catalog.json) · [Source repository](https://github.com/portolan-mirrors/global-soil-salinity) · [Report a problem](https://github.com/portolan-mirrors/global-soil-salinity/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-soil-salinity)

The tooling and tracked metadata of a [Portolan](https://www.portolan-sdi.org/)
catalog of Tiantian Wang's global maps of soil salinity (ECe, the electrical
conductivity of the saturated soil extract, dS/m) and soil sodicity (ESP, the
exchangeable sodium percentage) for every year from 1980 to 2024 at 1 km.

- Catalog: <https://data.source.coop/portolan-mirrors/global-soil-salinity/catalog.json>
- Upstream: Zenodo record [16430116](https://zenodo.org/records/16430116)
  (version 2.0, 2025-07-26), CC BY 4.0
- Tracking issue: [portolan-data#68](https://github.com/portolan-sdi/portolan-data/issues/68)
- Contact: nissim@radiant.earth

## What is here

| Path | What it is |
|---|---|
| `catalog/` | The published tree (generated; do not hand-edit) |
| `state/` | What the build knows about Zenodo and each converted file |
| `tools/` | The Zenodo reader, the converter, overviews, thumbnails, the generator, sync and publish |
| `tests/` | The gates CI runs |
| `docs/conformance.md` | Validator findings this catalog accepts (none) |

Two collections, `ece` and `esp`, with one item per year grouped in decade
subcatalogs. Zenodo's GeoTIFFs are striped, not cloud-optimized, so the bucket
hosts a lossless COG copy of each (uint32; multiply by 0.001; nodata
4294967295, all in the band metadata) and a class COG per year: FAO salinity
classes for ECe ([FAO Soils Bulletin 39](https://www.fao.org/4/x5871e/x5871e04.htm),
Table 10) and classes at the same bulletin's sodicity limits for ESP. The
bucket also holds the STAC JSON, one stac-geoparquet item index per
collection, a web overview and styles per collection, thumbnails and
documentation. The repository's [AGENTS.md](AGENTS.md) has the rebuild,
publish and validation commands.

## How this mirror stays current

`.github/workflows/sync.yml` runs every Monday. It asks Zenodo for the newest
version of the record (one API request) and compares it with
`state/upstream.json`:

- nothing changed: the run stops, reads nothing else and publishes nothing;
- a metadata edit or a new version with the same files: the state and the
  tree are rebuilt and republished; nothing is downloaded;
- new or changed GeoTIFFs: up to eight a run, newest years first, are
  downloaded whole through `tools/zenodo.py` (one request at a time, at least
  1.1 s apart) and converted to their two COGs; the overview and thumbnail
  follow the newest year; the tree is rebuilt, gated and published (the COGs
  first, the root catalog last); a second job commits `state/` and the
  tracked metadata to main, and a third starts the next run while files
  remain due. Until a file is reached, its item keeps describing the older
  bytes the bucket holds;
- a file name the catalog cannot place fails the run and opens an issue for
  a person.

Weekly suits the source: the dataset is static, and the author has issued two
versions (1.0 on 2025-07-07, 2.0 on 2025-07-26). The job writes to Source
Cooperative with the org's OIDC role
(`arn:aws:iam::939788573396:role/source-coop-portolan-mirrors`); no secrets
are stored. `.github/workflows/publish.yml` republishes main after every
merge, and `.github/workflows/docs-check.yml` runs every documented query
against the publication each week.

## Licence

The tooling is Apache-2.0 ([LICENSE](LICENSE)). The data is CC BY 4.0, by its
author (the Zenodo record's licence field).
