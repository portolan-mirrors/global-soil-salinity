"""The prose of the catalog: titles, descriptions, every README.md and AGENTS.md.

tools/build_catalog.py calls these. Every number comes from the states
(measured by tools/make_cogs.py over every valid pixel); every other claim
is quoted from the Zenodo record or from FAO Soils Bulletin 39, with a link.
A recipe here has been run against the publication (tests/test_doc_queries.py
runs them again).
"""
from __future__ import annotations

import layers

SLUG = "global-soil-salinity"
PUBLIC = f"https://data.source.coop/portolan-mirrors/{SLUG}"
HOSTING = f"https://source.coop/portolan-mirrors/{SLUG}"
REPO = f"https://github.com/portolan-mirrors/{SLUG}"
BROWSER = "https://browser.portolan-sdi.org/#/external/"
ISSUE = "https://github.com/portolan-sdi/portolan-data/issues/68"
FAO39 = layers.FAO39
# Where the continuous render's ramp tops out: the upper edge of FAO 39's
# "moderately saline" class for ECe, and FAO 39's sodic limit for ESP.
RAMP_MAX = {"ECe": 8, "ESP": 15}
# A point the recipes read: near Lake Urmia, Iran (37.8 N, 45.3 E), where the
# maps hold saline soil.
POINT = (45.3, 37.8)


def short(var: str) -> str:
    return {"ECe": "Soil salinity (ECe)", "ESP": "Soil sodicity (ESP)"}[var]


def cap(s: str) -> str:
    """Uppercase the first character only (str.capitalize lowercases ECe, FAO)."""
    return s[:1].upper() + s[1:]


def coverage(var) -> list[tuple[int, int, float]]:
    """Runs of consecutive years with the same northern limit of valid
    pixels: (first year, last year, latitude of the first valid row)."""
    runs = []
    for y in var.years:
        lat = round(90 - y.st["stats"]["window"][0] / 120, 2)
        if runs and runs[-1][2] == lat and runs[-1][1] == y.year - 1:
            runs[-1] = (runs[-1][0], y.year, lat)
        else:
            runs.append((y.year, y.year, lat))
    return runs


def steps(var, factor: float = 5.0) -> list[int]:
    """Years whose mean or 99th percentile moves by more than ``factor`` times
    the median year-on-year move of that statistic: breaks in the series."""
    import statistics
    out = set()
    for get in (lambda st: st["mean"], lambda st: st["percentiles"]["p99"]):
        vals = [get(y.st["stats"]) for y in var.years]
        diffs = [abs(b - a) for a, b in zip(vals, vals[1:])]
        if not diffs:
            continue
        med = statistics.median(diffs)
        out |= {var.years[i + 1].year for i, d in enumerate(diffs) if med and d > factor * med}
    return sorted(out)


def classes_title(var: str) -> str:
    return {"ECe": "FAO salinity classes", "ESP": "sodicity classes"}[var]


def classes_cite(var: str) -> str:
    return {"ECe": "FAO Soils Bulletin 39, Table 10",
            "ESP": "limits from FAO Soils Bulletin 39, chapter 4"}[var]


def years(vars_) -> str:
    return (f"{min(v.oldest.year for v in vars_)}-"
            f"{max(v.newest.year for v in vars_)}")


def root_title(vars_) -> str:
    return f"Global soil salinity and sodicity, {years(vars_)}"


def collection_title(var) -> str:
    """``var`` is a build_catalog.Variable."""
    return (f"{short(var.var)}, yearly 1 km maps, {var.oldest.year}-{var.newest.year} "
            f"({var.v['unit']})")


def decade_title(var: str, decade: str) -> str:
    return f"{short(var)}, {decade}"


def ramp_max(var) -> float:
    return RAMP_MAX[var.var]


def attribution() -> str:
    return "Wang, T. (2025), global soil salinity and sodicity maps (Zenodo), CC BY 4.0"


def browser(rel_json: str) -> str:
    return BROWSER + f"{PUBLIC}/{rel_json}".removeprefix("https://")


def nav_line(rel_json: str) -> str:
    return (f"[Open in data browser]({browser(rel_json)}) · [Source repository]({REPO}) · "
            f"[Report a problem]({REPO}/issues) · [Hosting repository]({HOSTING})")


def pct(x: float) -> str:
    return f"{x:.1f} %" if x >= 0.1 or x == 0 else f"{x:.3f} %"


def record_link(up: dict) -> str:
    return f"[Zenodo record {up['record']}](https://zenodo.org/records/{up['record']})"


def record_quote(up: dict) -> str:
    return ("\"We provide high-resolution (1 km × 1 km) global maps of soil salinity and "
            "sodicity from 1980 to 2024 in GeoTIFF file format in WGS84 for each year.\"")


def style_description(var, y, newest: bool) -> str:
    v = var.v
    zooms = (f"Zooms 0 to {6} draw the 2.4 km overview COG of {y.year}; from zoom 7 the 1 km "
             "class COG" if newest else "Every zoom draws the 1 km class COG")
    return (f"{short(var.var)} in {y.year} over Esri World Light Gray, in "
            f"{classes_title(var.var)} ({classes_cite(var.var)}): "
            + ", ".join(f"{layers.class_label(c)} {v['unit']} {c[4]}" for c in v["classes"])
            + f". {zooms} on Source Cooperative, in its embedded colour table. No data is "
            "transparent. Needs maplibre-cog-protocol for cog:// sources.")


def collection_description(var, up: dict) -> str:
    v = var.v
    return (
        f"Yearly global maps of {v['name']}, the {v['quantity']}, at 1 km from "
        f"{var.oldest.year} to {var.newest.year}, by Tiantian Wang ({record_link(up)}, "
        f"version {up['version']}, CC BY 4.0): one item per year, grouped by decade. Each "
        "item holds a lossless COG copy of the upstream GeoTIFF (uint32; multiply by "
        f"{layers.SCALE:g} for {v['unit']}) and a class COG in "
        f"{classes_title(var.var)} ({classes_cite(var.var)}) that the data browser draws. "
        "Read the [agent guide](AGENTS.md) before you script reads.")


def root_description(vars_, up: dict) -> str:
    return (
        "A Portolan mirror of Tiantian Wang's global maps of soil salinity (ECe, the "
        "electrical conductivity of the saturated soil extract, dS/m) and soil sodicity "
        "(ESP, the exchangeable sodium percentage) for every year from "
        f"{years(vars_).replace('-', ' to ')} at "
        f"1 km ({record_link(up)}, version {up['version']}, CC BY 4.0). "
        f"{len(vars_)} collections, one item per year; the GeoTIFFs are hosted here as "
        "lossless COGs, with class COGs for the map. Read the [agent guide](AGENTS.md) "
        "before you script reads.")


# ---------------------------------------------------------------- tables

def class_table(var) -> str:
    v = var.v
    rows = [f"| Class | {var.var} ({v['unit']}) | FAO 39 | Colour |", "|---:|---|---|---|"]
    for i, c in enumerate(v["classes"], 1):
        rng = f"{c[0]} to {c[1]}" if c[1] is not None else f"above {c[0]}"
        rows.append(f"| {i} {c[2]} | {rng} | {c[3]} | `{c[4]}` |")
    return "\n".join(rows)


def year_table(var) -> str:
    v = var.v
    names = [c[2] for c in v["classes"]]
    rows = ["| Year | Mean | Median | 99th pct | Max | " + " | ".join(names) + " |",
            "|---:|---:|---:|---:|---:|" + "---:|" * len(names)]
    for y in var.years:
        s = y.st["stats"]
        total = sum(s["classes"])
        rows.append(f"| {y.year} | {s['mean']:.3f} | {s['percentiles']['p50']:.3f} | "
                    f"{s['percentiles']['p99']:.3f} | {s['maximum']:.3f} | "
                    + " | ".join(pct(100 * c / total) for c in s["classes"]) + " |")
    return "\n".join(rows)


# ---------------------------------------------------------------- recipes

def items_url(var) -> str:
    return f"{PUBLIC}/{var.id}/items.parquet"


def duckdb_recipe(var) -> str:
    return (f"SELECT id, \"gss:year\" AS year, assets.data.href AS cog\n"
            f"FROM read_parquet('{items_url(var)}')\n"
            f"ORDER BY year\nLIMIT 3;")


def rasterio_recipe(var) -> str:
    y = var.newest
    lon, lat = POINT
    return (
        "import rasterio\n\n"
        f"url = \"{PUBLIC}/{y.dir}/data.tif\"\n"
        "with rasterio.open(url) as src:\n"
        f"    raw = next(src.sample([({lon}, {lat})]))[0]\n"
        "    scale, nodata = src.scales[0], src.nodata\n"
        f"print(None if raw == nodata else round(raw * scale, 3), \"{var.v['unit']}\")")


def series_recipe(var) -> str:
    lon, lat = POINT
    return (
        "import duckdb, rasterio\n\n"
        f"rows = duckdb.sql(\"\"\"SELECT \"gss:year\", assets.data.href\n"
        f"    FROM read_parquet('{items_url(var)}') ORDER BY 1\"\"\").fetchall()\n"
        "for year, href in rows[-3:]:\n"
        "    with rasterio.open(href) as src:\n"
        f"        raw = next(src.sample([({lon}, {lat})]))[0]\n"
        "        print(year, None if raw == src.nodata else round(raw * src.scales[0], 3))")


RECIPES = {"duckdb": duckdb_recipe, "rasterio": rasterio_recipe, "series": series_recipe}


def recipe_outputs(var) -> dict:
    """What each recipe printed when tools/doc_outputs.py ran it against the
    publication (state/doc_outputs.json), keyed by recipe name. An output is
    quoted only while the recipe's code and its inputs (recipe_inputs) are
    the ones it was recorded with; otherwise none is quoted."""
    import json
    from pathlib import Path
    p = Path(__file__).resolve().parent.parent / "state" / "doc_outputs.json"
    if not p.exists():
        return {}
    recorded = json.loads(p.read_text()).get(var.id, {})
    return {name: rec["output"] for name, rec in recorded.items()
            if name in RECIPES and rec.get("code") == RECIPES[name](var)
            and rec.get("inputs") == recipe_inputs(var, name)}


def recipe_inputs(var, name: str) -> list:
    """What a recipe's output depends on: the item index rows the DuckDB
    query lists, or the data COGs (year, sha256) the Python recipes read."""
    if name == "duckdb":
        return [[y.id, y.dir] for y in var.years[:3]]
    years = [var.newest] if name == "rasterio" else var.years[-3:]
    return [[y.year, y.st["data"]["sha256"]] for y in years]


def outputs_block(text: str | None) -> str:
    if not text:
        return ""
    return "\nOutput:\n\n```text\n" + text.rstrip() + "\n```\n"


# ---------------------------------------------------------------- docs

def known_issues(var) -> list[str]:
    out = [
        "- The Zenodo record states no soil depth, no sampling method and no uncertainty, "
        "and links no paper. Treat the values as the authors' model estimates for an "
        "unstated depth.",
        f"- The record gives the nodata as \"4.2949673e+09\"; the files declare "
        f"{layers.NODATA} (the uint32 maximum), which this mirror uses.",
        "- Pixels are 30 arc-seconds (0.00833 degrees), \"1 km\" in the record: about "
        "0.93 km at the equator, narrower east-west toward the poles. Class shares in the "
        "collection README are shares of pixels, not of area.",
    ]
    valid = [y.st["stats"]["valid"] for y in var.years]
    runs = "; ".join(f"{a}-{b}: {lat:g} N" if a != b else f"{a}: {lat:g} N"
                     for a, b, lat in coverage(var))
    out.append(
        f"- Coverage differs by year: the valid pixels per year range from {min(valid):,} to "
        f"{max(valid):,}, and the northernmost valid row is at {runs}. Yearly statistics and "
        "class shares are over each year's own mask: compare years only over pixels "
        "valid in both.")
    jumps = steps(var)
    if jumps:
        out.append(
            "- The series has steps: the mean or the 99th percentile changes by more than "
            "five times its median year-on-year change in "
            f"{', '.join(map(str, jumps))} (measured; the record gives no cause). Treat a "
            "difference across these years as possibly a change of method or input, not "
            "only of soil.")
    if var.var == "ESP":
        s = var.newest.st["stats"]
        sodic = s["classes"][-1]
        out.append(
            f"- Almost no pixel reaches FAO 39's sodic limit (ESP above 15): "
            f"{sodic:,} of {s['valid']:,} valid pixels in {var.newest.year}, maximum "
            f"{s['maximum']:g} %. The classes therefore split the non-sodic range at FAO "
            "39's other limits (6, 10) and at 2 (this mirror's split, for legibility).")
    return out


def collection_readme(var, up: dict) -> str:
    v = var.v
    rel = f"{var.id}/collection.json"
    n, new = var.newest.st["stats"], var.newest
    outs = recipe_outputs(var)
    parts = [
        f"# {collection_title(var)}",
        "",
        nav_line(rel),
        "",
        f"Yearly global maps of {v['name']}: the {v['quantity']}, in {v['unit']}, at 1 km, "
        f"for {var.oldest.year} to {var.newest.year}. Made by Tiantian Wang (Institute of "
        "Geographic Sciences and Natural Resources Research) and published as "
        f"{record_link(up)}, version {up['version']} of {up['publication_date']}. The record: "
        + record_quote(up),
        "",
        f"This collection has {len(var.years)} items, one per year, in "
        f"{len(var.decades)} decade subcatalogs. Each item has three assets:",
        "",
        "- `data`: a lossless COG copy of the upstream GeoTIFF. uint32 values; multiply by "
        f"{layers.SCALE:g} for {v['unit']} (the record: \"the scale factor for ECe and ESP "
        f"maps is 0.001\"). {layers.NODATA} is nodata. The scale, unit and nodata are in the "
        "file and in `bands`.",
        f"- `classes`: uint8, the class of each pixel in {classes_title(var.var)} "
        "(table below), with the class colours embedded. The data browser draws it at full "
        "resolution.",
        "- `source`: Zenodo's original file, linked in place.",
        "",
        "## Classes",
        "",
        f"From [{v['classes_source'].split(';')[0].split(':')[0]}]({v['classes_url']}). "
        "A value on a class edge belongs to the upper class. The colours are this mirror's.",
        "",
        class_table(var),
        "",
        "## What the maps hold",
        "",
        f"Measured by `tools/make_cogs.py` over every valid pixel ({n['valid']:,} in "
        f"{new.year}, {n['valid_percent']} % of the grid). Each year is measured over its "
        f"own mask, which is not the same in every year (see Known issues). Values in "
        f"{v['unit']}; class columns are shares of valid pixels.",
        "",
        year_table(var),
        "",
        "## Read it",
        "",
        "List the items with DuckDB (the item index has one row per year):",
        "",
        "```sql",
        duckdb_recipe(var),
        "```",
        outputs_block(outs.get("duckdb")),
        f"Read one point (near Lake Urmia, Iran) from the {new.year} map with rasterio:",
        "",
        "```python",
        rasterio_recipe(var),
        "```",
        outputs_block(outs.get("rasterio")),
        "The [agent guide](AGENTS.md) has more recipes and the quirks.",
        "",
        "## Known issues",
        "",
        *known_issues(var),
        "",
        "## Source and licence",
        "",
        f"- Source: {record_link(up)} (DOI [{up['doi']}](https://doi.org/{up['doi']})), "
        f"licence {up['license']}.",
        "- Licence: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Cite the "
        "record: " + citation_text(up),
        f"- Mirror: [{SLUG}]({REPO}), tracking issue "
        f"[portolan-data#68]({ISSUE}). Contact: nissim@radiant.earth.",
        "",
        "## Provenance",
        "",
        "`tools/zenodo.py` downloads each GeoTIFF whole from Zenodo (one request at a time) "
        "and checks Zenodo's md5. `tools/make_cogs.py` rewrites it as a COG with GDAL (same "
        "values: every row is compared with the source), adds the scale, unit and nodata, "
        "classifies every pixel, and measures the statistics. `tools/make_overview.py` "
        "renders the overview and `tools/make_thumbnail.py` the thumbnail. "
        "`tools/build_catalog.py` writes this page.",
    ]
    return "\n".join(parts)


def citation_text(up: dict) -> str:
    names = "; ".join(c["name"] for c in up["creators"])
    return (f"{names} ({up['publication_date'][:4]}). *{up['title']}* (Version "
            f"{up['version']}). Zenodo. https://doi.org/{up['doi']}")


def collection_agents(var, up: dict) -> str:
    v = var.v
    outs = recipe_outputs(var)
    new = var.newest
    parts = [
        f"# Agent guide: {collection_title(var)}",
        "",
        "Every claim here is quoted from the Zenodo record or FAO Soils Bulletin 39, or "
        "measured from the data by `tools/make_cogs.py`.",
        "",
        "## Layout",
        "",
        f"- Collection `{var.id}`, items `{var.id}-<year>` for {var.oldest.year} to "
        f"{var.newest.year}, under decade subcatalogs: "
        f"`{var.id}/<decade>/{var.id}-<year>/` (for example `{new.dir}/`).",
        f"- Item index: `{items_url(var)}` (stac-geoparquet, one row per year; "
        "`gss:year` is the year, `assets.data.href` the COG).",
        "- Per item: `data.tif` (the values), `classes.tif` (the classes), and `source` "
        "(Zenodo's file).",
        "",
        "## Values",
        "",
        f"- `data.tif` is uint32. {v['unit']} = value x {layers.SCALE:g}. GDAL and rasterio "
        "read the scale (`src.scales[0]`), the offset (0) and the unit from the file; most "
        "readers do not apply them for you.",
        f"- Nodata is {layers.NODATA} (`src.nodata`). Mask it before any arithmetic: "
        f"{layers.NODATA} x {layers.SCALE:g} is a plausible-looking 4,294,967 {v['unit']}.",
        "- The `bands[0].statistics` in the items are of the stored integers, not of "
        f"{v['unit']}.",
        "- CRS EPSG:4326, 43200 x 21600 pixels of 30 arc-seconds from 180 W, 90 N. All "
        "years share the grid, so pixel (row, col) is the same place in every year.",
        f"- `classes.tif`: 1 to {len(v['classes'])} as in the collection README, 0 for "
        "nodata. A value on an edge belongs to the upper class.",
        "",
        "## Recipes",
        "",
        "Every recipe below was run against the publication.",
        "",
        "```sql",
        duckdb_recipe(var),
        "```",
        outputs_block(outs.get("duckdb")),
        "```python",
        rasterio_recipe(var),
        "```",
        outputs_block(outs.get("rasterio")),
        "The last three years at the same point:",
        "",
        "```python",
        series_recipe(var),
        "```",
        outputs_block(outs.get("series")),
        "## Quirks",
        "",
        *known_issues(var),
        "- Read the COGs on Source Cooperative, not Zenodo's `source` files: those are "
        "striped (no tiles, no overviews), and Zenodo throttles heavy readers.",
    ]
    return "\n".join(parts)


def decade_readme(var, decade: str, years, up: dict) -> str:
    rel = f"{var.id}/{decade}/catalog.json"
    rows = ["| Item | Mean | Max | Data COG |", "|---|---:|---:|---|"]
    for y in years:
        s = y.st["stats"]
        rows.append(f"| [{y.id}](./{y.id}/{y.id}.json) | {s['mean']:.3f} | "
                    f"{s['maximum']:.3f} | [data.tif]({PUBLIC}/{y.dir}/data.tif) |")
    return "\n".join([
        f"# {decade_title(var.var, decade)}",
        "",
        nav_line(rel),
        "",
        f"The yearly maps of {var.v['name']} ({var.var}, {var.v['unit']}) for "
        f"{years[0].year} to {years[-1].year}, from {record_link(up)}. Means and maxima are "
        f"in {var.v['unit']}, over every valid pixel. See the "
        "[collection README](../README.md) for the classes, the licence and the provenance.",
        "",
        *rows,
    ])


def decade_agents(var, decade: str, years) -> str:
    return "\n".join([
        f"# Agent guide: {decade_title(var.var, decade)}",
        "",
        f"Items `{years[0].id}` to `{years[-1].id}`. Each holds `data.tif` (uint32; "
        f"{var.v['unit']} = value x {layers.SCALE:g}; nodata {layers.NODATA}) and "
        "`classes.tif`. The collection's [agent guide](../AGENTS.md) has the recipes and "
        "the quirks; to query every year at once, read the collection's `items.parquet`.",
    ])


def root_readme(vars_, up: dict) -> str:
    rows = ["| Collection | Items | What it holds |", "|---|---:|---|"]
    for v in vars_:
        rows.append(f"| [{collection_title(v)}](./{v.id}/collection.json) | "
                    f"{len(v.years)} | {cap(v.v['quantity'])}, {v.v['unit']}, "
                    f"{v.oldest.year} to {v.newest.year}; classes: "
                    f"{classes_title(v.var)} |")
    return "\n".join([
        f"# {root_title(vars_)}",
        "",
        nav_line("catalog.json"),
        "",
        "A [Portolan](https://www.portolan-sdi.org/) mirror of Tiantian Wang's global maps "
        "of soil salinity and sodicity, version "
        f"{up['version']} ({record_link(up)}, {up['publication_date']}). The record: "
        "\"We introduce a novel framework that leverages the Box-Cox transformation to "
        "address the skewed distribution of samples and incorporates additional critical "
        "predictors to enhance the accuracy of soil salinity (measured as electrical "
        "conductivity of the saturated soil extract, ECe) and sodicity (measured as "
        "exchangeable sodium percentage, ESP) estimates.\" " + record_quote(up),
        "",
        *rows,
        "",
        "Zenodo's GeoTIFFs are striped, not cloud-optimized, so this mirror hosts lossless "
        "COG copies (same uint32 values), adds the scale (0.001) and nodata to the band "
        "metadata, and adds a class COG per year for the map: FAO salinity classes for ECe "
        f"([FAO Soils Bulletin 39]({FAO39}), Table 10) and sodicity classes from the same "
        "bulletin's limits for ESP. Each collection README lists the classes and "
        "per-year statistics; the [agent guide](AGENTS.md) has recipes and quirks.",
        "",
        "## Source and licence",
        "",
        f"- Data: {record_link(up)}, DOI [{up['doi']}](https://doi.org/{up['doi']}), "
        "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Cite: " + citation_text(up),
        f"- Mirror tooling: [{REPO}]({REPO}) (Apache-2.0). Tracking issue: "
        f"[portolan-data#68]({ISSUE}). Contact: nissim@radiant.earth.",
        "",
        "## How this mirror stays current",
        "",
        "A weekly GitHub Actions job asks Zenodo for the newest version of the record (one "
        "request). When nothing changed it stops. A new version's changed files are "
        "downloaded, converted and published; unchanged files keep their COGs. See the "
        f"[repository README]({REPO}#how-this-mirror-stays-current).",
    ])


def root_agents(vars_, up: dict) -> str:
    return "\n".join([
        f"# Agent guide: {root_title(vars_)}",
        "",
        "Every claim here is quoted from the Zenodo record or measured from the data.",
        "",
        f"Root: `{PUBLIC}/catalog.json`. Collections:",
        "",
        *[f"- `{v.id}`: {v.v['quantity']}, {v.v['unit']}, items `{v.id}-<year>` "
          f"({v.oldest.year} to {v.newest.year}); index `{items_url(v)}`; guide "
          f"[{v.id}/AGENTS.md](./{v.id}/AGENTS.md)." for v in vars_],
        "",
        "## What to know first",
        "",
        f"- The COGs are uint32: multiply by {layers.SCALE:g} (dS/m for ECe, % for ESP), and "
        f"mask {layers.NODATA} first.",
        "- Both collections share one grid (EPSG:4326, 30 arc-seconds), so ECe and ESP of "
        "the same year align pixel for pixel; there are no join keys beyond the year and "
        "the pixel.",
        "- Item ids are `<collection>-<year>`; item JSON lives under decade subcatalogs. Use "
        "the `items.parquet` index rather than walking the tree.",
        "- Read the COGs on Source Cooperative. Zenodo's originals (`source` assets) are "
        "striped and Zenodo throttles heavy readers.",
    ])
