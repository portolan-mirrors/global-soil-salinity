"""Generate the whole catalog tree from the states.

Inputs, all small and tracked in git:

* ``state/upstream.json``: the Zenodo record (tools/zenodo.py);
* ``state/cogs/<VAR>_<YEAR>.json``: per upstream file, the grid, the digests
  of the two COGs made from it, and exact statistics (tools/make_cogs.py);
* ``state/overviews/<collection>.json``: each collection's web overview
  (tools/make_overview.py);
* each collection's ``thumbnail.png`` (tools/make_thumbnail.py) and
  ``catalog/_assets/icon.png`` (tools/icon.py).

Outputs under ``catalog/``: the root catalog, the ``ece`` and ``esp``
collections, one subcatalog per decade, one item per year, each collection's
``items.parquet`` (stac-geoparquet) and two styles, and every README.md and
AGENTS.md (tools/docs.py writes the prose). With ``--data DIR`` (default
``work/data``, the bucket layout make_cogs.py and make_overview.py write) each
hosted COG is symlinked into the tree so tools/publish.py uploads it and the
validators can read it; git ignores them. Running it twice gives identical
bytes.

    python tools/build_catalog.py                 # metadata only
    python tools/build_catalog.py --data work/data
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import docs  # noqa: E402
import layers  # noqa: E402
import make_cogs  # noqa: E402
from make_cogs import CONVERTER  # noqa: E402

CATALOG = ROOT / "catalog"
STATE = ROOT / "state"
SLUG = "global-soil-salinity"
PUBLIC = f"https://data.source.coop/portolan-mirrors/{SLUG}"
HOSTING = f"https://source.coop/portolan-mirrors/{SLUG}"
REPO = f"https://github.com/portolan-mirrors/{SLUG}"
BROWSER = "https://browser.portolan-sdi.org/#/external/"
CONTACT = "nissim@radiant.earth"
CC_BY = "https://creativecommons.org/licenses/by/4.0/"
PORTOLAN_SCHEMA = "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json"
EXT = {
    "file": "https://stac-extensions.github.io/file/v2.1.0/schema.json",
    "proj": "https://stac-extensions.github.io/projection/v2.0.0/schema.json",
    "raster": "https://stac-extensions.github.io/raster/v2.0.0/schema.json",
    "render": "https://stac-extensions.github.io/render/v2.0.0/schema.json",
    "sci": "https://stac-extensions.github.io/scientific/v1.0.0/schema.json",
    "item_assets": "https://stac-extensions.github.io/item-assets/v1.0.0/schema.json",
    "contacts": "https://stac-extensions.github.io/contacts/v1.0.0/schema.json",
    "classification": "https://stac-extensions.github.io/classification/v2.0.0/schema.json",
}
COG = "image/tiff; application=geotiff; profile=cloud-optimized"
GEOTIFF = "image/tiff; application=geotiff"
STYLE = "application/vnd.mapbox.style+json"
PARQUET = "application/vnd.apache.parquet"
BASEMAP = {
    "type": "raster", "tileSize": 256,
    "attribution": "Esri, HERE, Garmin, (c) OpenStreetMap contributors",
    "tiles": ["https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/"
              "World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"],
}
OVERVIEW_MAXZOOM = 6        # the overview COGs are on the zoom 6 grid
TITLE = "Global soil salinity and sodicity"   # build() adds the year range
GSD = 1000                  # the record: "1 km x 1 km"; pixels are 30 arc-seconds


# ---------------------------------------------------------------- helpers

def md5_multihash(md5_hex: str) -> str:
    return "d50110" + md5_hex


def sha256_multihash(sha_hex: str) -> str:
    return "1220" + sha_hex


def file_meta(path: Path) -> dict:
    data = path.read_bytes()
    return {"file:size": len(data),
            "file:checksum": sha256_multihash(hashlib.sha256(data).hexdigest())}


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n")


def dump(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def browser(rel_json: str) -> str:
    return BROWSER + f"{PUBLIC}/{rel_json}".removeprefix("https://")


def nav_links(rel_json: str) -> list[dict]:
    return [
        {"rel": "alternate", "href": browser(rel_json), "type": "text/html",
         "title": "Open in the data browser"},
        {"rel": "vcs", "href": REPO, "type": "text/html", "title": "Source repository"},
        {"rel": "issues", "href": f"{REPO}/issues", "type": "text/html",
         "title": "Report a problem"},
        {"rel": "about", "href": HOSTING, "type": "text/html",
         "title": "Hosting repository on Source Cooperative"},
    ]


def doc_links(readme: str, agents: str) -> list[dict]:
    return [
        {"rel": "describedby", "href": "./README.md", "type": "text/markdown", "title": readme},
        {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown", "title": agents},
    ]


def record_page(up: dict) -> str:
    return f"https://zenodo.org/records/{up['record']}"


def license_links(up: dict) -> list[dict]:
    return [
        {"rel": "license", "href": CC_BY, "type": "text/html",
         "title": "Creative Commons Attribution 4.0 International (CC BY 4.0)"},
        {"rel": "license", "href": record_page(up), "type": "text/html",
         "title": f"Zenodo record {up['record']}: licence {up['license']}"},
    ]


def via_link(up: dict) -> dict:
    return {"rel": "via", "href": record_page(up), "type": "text/html",
            "title": f"Zenodo record {up['record']} (version {up['version']}): {up['title']}"}


def cite_link(up: dict) -> dict:
    return {"rel": "cite-as", "href": f"https://doi.org/{up['doi']}", "type": "text/html",
            "title": f"Dataset DOI {up['doi']} (version {up['version']})"}


def paper_link() -> dict:
    return {"rel": "related", "href": docs.PAPER_URL, "type": "text/html",
            "title": f"{docs.PAPER_CITE} (related paper; not linked from the Zenodo record)"}


def utc(ts: str) -> str:
    """Zenodo's '2025-07-26T06:21:37.452512+00:00' as RFC 3339 UTC seconds."""
    return ts[:19] + "Z"


def citation(up: dict) -> str:
    names = "; ".join(c["name"] for c in up["creators"])
    return (f"{names} ({up['publication_date'][:4]}). {up['title']} (Version "
            f"{up['version']}) [Data set]. Zenodo. https://doi.org/{up['doi']}")


# ---------------------------------------------------------------- model

class Year:
    """One upstream file: one item."""

    def __init__(self, st: dict, up: dict):
        self.st = st
        self.meta = layers.parse(st["key"])
        self.var = self.meta["var"]
        self.v = layers.VARIABLES[self.var]
        self.year = self.meta["year"]
        self.id = self.meta["item"]
        self.dir = self.meta["dir"]
        self.decade = self.meta["decade"]
        self.coll = self.meta["collection"]
        self.start = f"{self.year}-01-01T00:00:00Z"
        self.end = f"{self.year}-12-31T23:59:59Z"
        # The record version this state's bytes came from: during a sync that
        # spans several runs, a file not yet converted keeps its old version.
        self.record = st["record"]
        self.url = (f"https://zenodo.org/api/records/{st['record']}/files/"
                    f"{st['key']}/content")
        self.title = f"{docs.short(self.var)}, {self.year}"
        # Web Mercator display COGs (tools/make_web_cogs.py), for styled years,
        # kept only while they were made from this state's COGs.
        wp = STATE / "web" / f"{self.id}.json"
        web = json.loads(wp.read_text()) if wp.exists() else {}
        self.web = {k: w for k, w in web.items()
                    if w["source_sha256"] == st["data" if k == "values" else k]["sha256"]}

    @property
    def bbox(self) -> list[float]:
        """The extent of the valid pixels, from the window make_cogs.py measured."""
        a, _, c, _, e, f = self.st["grid"]["transform"]
        r0, r1, c0, c1 = self.st["stats"]["window"]
        return [round(max(-180.0, c + a * c0), 4), round(max(-90.0, f + e * (r1 + 1)), 4),
                round(min(180.0, c + a * (c1 + 1)), 4), round(min(90.0, f + e * r0), 4)]


class Variable:
    """ECe or ESP: one collection."""

    def __init__(self, var: str, years: list[Year], ov: dict | None):
        self.var = var
        self.v = layers.VARIABLES[var]
        self.id = self.v["collection"]
        self.years = sorted(years, key=lambda y: y.year)
        self.ov = ov

    @property
    def newest(self) -> Year:
        return self.years[-1]

    @property
    def oldest(self) -> Year:
        return self.years[0]

    @property
    def decades(self) -> dict[str, list[Year]]:
        out: dict[str, list[Year]] = {}
        for y in self.years:
            out.setdefault(y.decade, []).append(y)
        return out

    @property
    def bbox(self) -> list[float]:
        bb = [y.bbox for y in self.years]
        return [min(b[0] for b in bb), min(b[1] for b in bb),
                max(b[2] for b in bb), max(b[3] for b in bb)]

    def year_of(self, year: int) -> Year:
        return next(y for y in self.years if y.year == year)


def pending(up: dict) -> dict[str, list[str]]:
    """Upstream files a sync has not converted yet: ``new`` (no state) and
    ``changed`` (the state is of older bytes). Their items are absent or
    describe the older bytes the bucket still holds."""
    have, states = {}, {}
    for p in (STATE / "cogs").glob("*.json"):
        st = json.loads(p.read_text())
        have[st["key"]] = st["md5"]
        states[st["key"]] = st
    files = {f["key"]: f["md5"] for f in up["files"]}
    return {"new": sorted(set(files) - set(have)),
            "changed": sorted(k for k in files if k in have and have[k] != files[k]),
            # made by an older tools/make_cogs.py: its item still describes the
            # COGs in the bucket, until a sync re-makes them
            "outdated": sorted(k for k, st in states.items()
                               if st.get("converter") != CONVERTER)}


def load(up: dict) -> list[Variable]:
    files = {f["key"]: f for f in up["files"]}
    years = []
    for p in sorted((STATE / "cogs").glob("*.json")):
        st = json.loads(p.read_text())
        f = files.get(st["key"])
        if not f:
            raise SystemExit(f"state/cogs/{p.name}: {st['key']} is not in state/upstream.json "
                             "(dropped upstream): run tools/sync.py")
        if f["md5"] == st["md5"] and st.get("record_facts") is not None \
                and st["record_facts"] != make_cogs.record_facts(up):
            raise SystemExit(f"state/cogs/{p.name}: same bytes as record {up['record']} but "
                             "older record facts: run tools/sync.py or tools/make_cogs.py")
        if "record_facts" not in st or "class_edges" not in st["stats"]:
            raise SystemExit(f"state/cogs/{p.name} lacks fields this generator needs: run "
                             "tools/make_cogs.py")
        # The class metadata comes from tools/layers.py: it must be the table
        # this state's classes.tif was made with. (A converter bump alone is
        # fine: the item still describes the COGs in the bucket.)
        if st["stats"]["class_edges"] != layers.edges_raw(layers.parse(st["key"])["var"]):
            raise SystemExit(f"state/cogs/{p.name} was classified with other class edges: "
                             "re-make every file (tools/sync.py --limit 0, or "
                             "tools/make_cogs.py)")
        years.append(Year(st, up))
    waiting = pending(up)
    if any(waiting.values()):
        print(f"note: not converted yet: {waiting}", file=sys.stderr)
    out = []
    for var, v in layers.VARIABLES.items():
        ys = [y for y in years if y.var == var]
        if not ys:
            continue
        sp = STATE / "overviews" / f"{v['collection']}.json"
        ov = json.loads(sp.read_text()) if sp.exists() else None
        var_ = Variable(var, ys, ov)
        if ov and ov["source_sha256"] != var_.newest.st["classes"]["sha256"]:
            raise SystemExit(f"{sp.relative_to(ROOT)} is not from {var_.newest.id}: run "
                             "tools/make_overview.py")
        out.append(var_)
    return out


# ---------------------------------------------------------------- renders

def class_colormap(var: str) -> dict:
    return {str(i): [*layers.rgb(c[4]), 255]
            for i, c in enumerate(layers.VARIABLES[var]["classes"], 1)}


def renders_for(var: Variable) -> dict:
    """The browser draws the first render that lists an asset: the FAO
    classes of the class COG, at full resolution. The second render is a
    continuous ramp over the data COG for titiler-style clients."""
    v = var.v
    vmax = docs.ramp_max(var)
    return {
        "default": {
            "title": f"{docs.short(var.var)}: {docs.classes_title(var.var)} "
                     "(class COG, 1 km)",
            "assets": ["classes"],
            "colormap": class_colormap(var.var),
            "nodata": 0,
            "resampling": "nearest",
        },
        "continuous": {
            "title": (f"{docs.short(var.var)}, 0 to {vmax:g} {v['unit']} (magma; stored "
                      f"integers 0 to {round(vmax / layers.SCALE)}, scale "
                      f"{layers.SCALE:g})"),
            "assets": ["data"],
            "colormap_name": "magma",
            "rescale": [[0, round(vmax / layers.SCALE)]],
            "nodata": layers.NODATA,
            "resampling": "nearest",
        },
    }


def class_entries(var: str) -> list[dict]:
    out = []
    for i, c in enumerate(layers.VARIABLES[var]["classes"], 1):
        out.append({"value": i, "name": c[2].lower().replace(" ", "-").replace(",", ""),
                    "title": layers.class_label(c, layers.VARIABLES[var]["unit"]),
                    "description": c[3],
                    "color_hint": c[4].lstrip("#").upper()})
    return out


# ---------------------------------------------------------------- items

def data_asset(y: Year) -> dict:
    s, g, d = y.st["stats"], y.st["grid"], y.st["data"]
    raw = s["raw"]
    return {
        "href": "./data.tif",
        "type": COG,
        "roles": ["data"],
        "title": f"{y.title}, 1 km, uint32 (COG on Source Cooperative)",
        "description": (
            f"A lossless cloud-optimized copy of `{y.st['key']}` in Zenodo record "
            f"{y.st['record']}: the same uint32 values on the same grid ({g['shape'][1]:,} x "
            f"{g['shape'][0]:,} pixels of 30 arc-seconds, EPSG:4326), DEFLATE with the "
            f"horizontal predictor, 512 px tiles, {len(d['overviews'])} averaged overviews. "
            f"Multiply by {layers.SCALE:g} for {y.v['unit']} "
            f"({y.v['quantity']}); {layers.NODATA} is nodata (sea, ice and unmapped land). "
            "GDAL reads the scale, offset, unit and nodata from the file. The band statistics "
            "are of the stored integers, over every valid pixel."),
        "file:size": d["size"],
        "file:checksum": sha256_multihash(d["sha256"]),
        "data_type": "uint32",
        "nodata": layers.NODATA,
        "raster:spatial_resolution": GSD,
        "raster:sampling": "area",
        "bands": [{
            "name": y.v["band"],
            "description": (f"{docs.cap(y.v['quantity'])}, stored as an integer: "
                            f"value x {layers.SCALE:g} = {y.v['unit']}"),
            "data_type": "uint32",
            "nodata": layers.NODATA,
            "unit": y.v["unit"],
            "raster:scale": layers.SCALE,
            "raster:offset": 0,
            "statistics": {"minimum": raw["minimum"], "maximum": raw["maximum"],
                           "mean": raw["mean"], "stddev": raw["stddev"],
                           "valid_percent": s["valid_percent"]},
        }],
    }


def classes_asset(y: Year) -> dict:
    c = y.st["classes"]
    return {
        "href": "./classes.tif",
        "type": COG,
        # "visual": the item page draws this full-resolution class COG.
        "roles": ["visual"],
        "title": f"{y.title}, {docs.classes_title(y.var)}, 1 km (COG)",
        "description": (
            f"uint8, the class of each pixel of the data asset under "
            f"{docs.classes_cite(y.var)}: 1 to {len(y.v['classes'])} (see "
            "classification:classes), 0 for nodata; the class colours are the embedded "
            "colour table. Same grid as the data, mode overviews. Made by "
            "tools/make_cogs.py; each class is lower <= value < upper, so a value on an edge "
            "belongs to the upper class."),
        "file:size": c["size"],
        "file:checksum": sha256_multihash(c["sha256"]),
        "data_type": "uint8",
        "nodata": 0,
        "raster:spatial_resolution": GSD,
        "classification:classes": class_entries(y.var),
    }


def web_asset(y: Year, kind: str) -> dict:
    w = y.web[kind]
    a, b, c, d, e, f = w["transform"]
    rows, cols = w["shape"]
    classes = kind == "classes"
    out = {
        "href": f"./web-{kind}.tif",
        "type": COG,
        "roles": ["visual"],
        "title": (f"{y.title}, {docs.classes_title(y.var) if classes else 'values'}, "
                  f"Web Mercator display COG (zoom {w['zoom']})"),
        "description": (
            f"The {'class' if classes else 'data'} COG of this item warped to EPSG:3857 on "
            f"the GoogleMapsCompatible tiling scheme at zoom {w['zoom']} (about 611 m at the "
            "equator, finer than the source everywhere), nearest neighbour, so every pixel "
            "holds a source value; "
            + ("mode overviews, the same colour table and classes. " if classes else
               f"average overviews, the same scale ({layers.SCALE:g}), unit and nodata. ")
            + "maplibre-cog-protocol reads only EPSG:3857, so the styles draw this; analyse "
            f"the {'classes' if classes else 'data'} asset instead (tools/make_web_cogs.py)."),
        "file:size": w["size"],
        "file:checksum": sha256_multihash(w["sha256"]),
        "proj:code": "EPSG:3857",
        "proj:shape": [rows, cols],
        "proj:transform": [a, b, c, d, e, f],
        "data_type": "uint8" if classes else "uint32",
        "nodata": 0 if classes else layers.NODATA,
    }
    stats = {k: w["stats"][k] for k in ("minimum", "maximum", "mean", "stddev",
                                         "valid_percent")}
    band = {"data_type": out["data_type"], "nodata": out["nodata"], "statistics": stats}
    if classes:
        out["classification:classes"] = class_entries(y.var)
    else:
        band.update({"unit": y.v["unit"], "raster:scale": layers.SCALE, "raster:offset": 0})
    out["bands"] = [band]
    return out


def source_asset(y: Year) -> dict:
    return {
        "href": y.url,
        "type": GEOTIFF,
        "roles": ["source"],
        "title": f"Zenodo's original {y.st['key']} (striped GeoTIFF, not a COG)",
        "description": ("The upstream file the data asset was converted from, linked in "
                        "place: LZW, one-row strips, no overviews. Zenodo answers "
                        "cross-origin range requests but throttles heavy readers; read the "
                        "data asset instead."),
        "file:size": y.st["size"],
        "file:checksum": md5_multihash(y.st["md5"]),
    }


def item_for(y: Year, var: Variable, up: dict) -> dict:
    g = y.st["grid"]
    w, s, e, n = y.bbox
    st = y.st["stats"]
    props = {
        "title": y.title,
        "description": (
            f"{docs.cap(y.v['quantity'])} for {y.year}, 1 km, from Zenodo record "
            f"{y.record} (version {y.st['record_facts']['version']}). Over the {st['valid']:,} valid "
            f"pixels: mean {st['mean']:g} {y.v['unit']}, median "
            f"{st['percentiles']['p50']:g}, 99th percentile {st['percentiles']['p99']:g}, "
            f"maximum {st['maximum']:g}."),
        "datetime": None,
        "start_datetime": y.start,
        "end_datetime": y.end,
        "proj:code": f"EPSG:{g['epsg']}",
        "proj:shape": g["shape"],
        "proj:transform": g["transform"],
        "gsd": GSD,
        "gss:variable": y.var,
        "gss:year": y.year,
        "renders": renders_for(var),
        "sci:doi": y.st["record_facts"]["doi"],
        "sci:citation": citation(dict(up, **y.st["record_facts"])),
        "updated": utc(up["updated"]),
    }
    # The record version this item's bytes came from (during a multi-run
    # sync, an item not reached yet keeps the older version's facts).
    item_rec = dict(up, **y.st["record_facts"])
    return {
        "type": "Feature",
        "stac_version": "1.1.0",
        "stac_extensions": [PORTOLAN_SCHEMA, EXT["proj"], EXT["file"], EXT["raster"],
                            EXT["render"], EXT["sci"], EXT["classification"]],
        "id": y.id,
        "collection": var.id,
        "bbox": [w, s, e, n],
        "geometry": {"type": "Polygon", "coordinates": [[
            [w, s], [e, s], [e, n], [w, n], [w, s]]]},
        "properties": props,
        "links": [
            {"rel": "root", "href": "../../../catalog.json", "type": "application/json",
             "title": TITLE},
            {"rel": "parent", "href": "../catalog.json", "type": "application/json",
             "title": docs.decade_title(var.var, y.decade)},
            {"rel": "collection", "href": "../../collection.json", "type": "application/json",
             "title": docs.collection_title(var)},
            {"rel": "license", "href": CC_BY, "type": "text/html",
             "title": "Creative Commons Attribution 4.0 International (CC BY 4.0)"},
            via_link(item_rec),
            cite_link(item_rec),
            {"rel": "alternate", "href": browser(f"{y.dir}/{y.id}.json"), "type": "text/html",
             "title": "Open in the data browser"},
        ],
        "assets": {"data": data_asset(y), "classes": classes_asset(y),
                   **{f"web-{k}": web_asset(y, k) for k in sorted(y.web)},
                   "source": source_asset(y)},
    }


# ---------------------------------------------------------------- collection

def style_for(var: Variable, y: Year) -> dict:
    ov_url = f"cog://{PUBLIC}/{var.id}/overview.tif"
    if "classes" not in y.web:
        raise SystemExit(f"{y.id}: no current Web Mercator class COG: run "
                         "tools/make_web_cogs.py")
    # maplibre-cog-protocol reads only EPSG:3857: the display copy, not classes.tif.
    full_url = f"cog://{PUBLIC}/{y.dir}/web-classes.tif"
    attribution = docs.attribution()
    newest = y is var.newest
    sources = {"basemap": BASEMAP}
    layers_ = [{"id": "basemap", "type": "raster", "source": "basemap"}]
    if newest:
        sources["overview"] = {"type": "raster", "tileSize": 256, "url": ov_url,
                               "maxzoom": OVERVIEW_MAXZOOM, "attribution": attribution}
        layers_.append({"id": "overview", "type": "raster", "source": "overview",
                        "maxzoom": OVERVIEW_MAXZOOM + 1,
                        "paint": {"raster-resampling": "nearest", "raster-opacity": 0.9}})
    sources["classes"] = {"type": "raster", "tileSize": 256, "url": full_url,
                          "attribution": attribution}
    layers_.append({"id": "classes", "type": "raster", "source": "classes",
                    **({"minzoom": OVERVIEW_MAXZOOM + 1} if newest else {}),
                    "paint": {"raster-resampling": "nearest", "raster-opacity": 0.9}})
    return {
        "version": 8,
        "name": f"{docs.short(var.var)}, {y.year}, {docs.classes_title(var.var)}",
        "metadata": {"portolan:description": docs.style_description(var, y, newest)},
        "sources": sources,
        "layers": layers_,
    }


# maplibre-cog-protocol ramps for the value styles (it applies the band
# scale, so the range is in the variable's unit).
VALUE_RAMP = {"ECe": "BrewerYlOrBr9", "ESP": "BrewerPuBu9"}


def values_style(var: Variable) -> dict:
    """The newest year's values on a continuous ramp, from the data COG."""
    y = var.newest
    vmax = docs.ramp_max(var)
    if "values" not in y.web:
        raise SystemExit(f"{y.id}: no current Web Mercator values COG: run "
                         "tools/make_web_cogs.py")
    url = (f"cog://{PUBLIC}/{y.dir}/web-values.tif"
           f"#color:{VALUE_RAMP[var.var]},0,{vmax:g},c")
    return {
        "version": 8,
        "name": f"{docs.short(var.var)}, {y.year}, values",
        "metadata": {"portolan:description": docs.values_style_description(
            var, VALUE_RAMP[var.var])},
        "sources": {"basemap": BASEMAP,
                    "values": {"type": "raster", "tileSize": 256, "url": url,
                               "attribution": docs.attribution()}},
        "layers": [{"id": "basemap", "type": "raster", "source": "basemap"},
                   {"id": "values", "type": "raster", "source": "values",
                    "paint": {"raster-resampling": "nearest", "raster-opacity": 0.9}}],
    }


def overview_asset(var: Variable) -> dict:
    ov = var.ov
    a, b, c, d, e, f = ov["transform"]
    rows, cols = ov["shape"]
    return {
        "href": "./overview.tif",
        "type": COG,
        "roles": ["overview", "visual"],
        "title": f"{docs.short(var.var)}, {ov['year']} (newest year), web overview (about 2.4 km)",
        "description": (
            f"8-bit RGBA picture of the {ov['year']} classes ({docs.classes_cite(var.var)}) "
            "in Web Mercator on the zoom 6 grid, in the class COG's colours, alpha 0 where "
            "the source has no data. Each pixel is the most common class of the 1 km pixels "
            "under it (tools/make_overview.py). Its pixels are colours: use an item's data "
            "asset for values."),
        "file:size": ov["size"],
        "file:checksum": sha256_multihash(ov["sha256"]),
        "start_datetime": f"{ov['year']}-01-01T00:00:00Z",
        "end_datetime": f"{ov['year']}-12-31T23:59:59Z",
        "proj:code": "EPSG:3857",
        "proj:shape": [rows, cols],
        "proj:transform": [a, b, c, d, e, f],
        "proj:bbox": [round(c, 3), round(f + e * rows, 3), round(c + a * cols, 3), round(f, 3)],
        "data_type": "uint8",
        "bands": [{"name": "red", "data_type": "uint8"},
                  {"name": "green", "data_type": "uint8"},
                  {"name": "blue", "data_type": "uint8"},
                  {"name": "alpha", "data_type": "uint8",
                   "description": "255 where the source has a value, 0 where it has none"}],
    }


def collection_for(var: Variable, up: dict) -> dict:
    cdir = CATALOG / var.id
    v = var.v
    assets = {
        "items": {"href": "./items.parquet", "type": PARQUET, "roles": ["collection-mirror"],
                  "title": "Item index (stac-geoparquet)",
                  "description": "Every item of this collection, one row per year."},
    }
    if var.ov:
        assets["overview"] = overview_asset(var)
    for key, y, roles in ((f"style-{var.newest.year}", var.newest, ["style", "default"]),
                          (f"style-{var.oldest.year}", var.oldest, ["style"])):
        p = cdir / "styles" / f"{y.year}.json"
        assets[key] = {
            "href": f"./styles/{y.year}.json", "type": STYLE, "roles": roles,
            "title": f"{docs.short(var.var)}, {y.year}, {docs.classes_title(var.var)}",
            "description": style_for(var, y)["metadata"]["portolan:description"],
            **(file_meta(p) if p.exists() else {}),
        }
    p = cdir / "styles" / f"{var.newest.year}-values.json"
    vs = values_style(var)
    assets[f"style-{var.newest.year}-values"] = {
        "href": f"./styles/{p.name}", "type": STYLE, "roles": ["style"],
        "title": vs["name"], "description": vs["metadata"]["portolan:description"],
        **(file_meta(p) if p.exists() else {}),
    }
    thumb = cdir / "thumbnail.png"
    if thumb.exists() and var.ov:
        assets["thumbnail"] = {
            "href": "./thumbnail.png", "type": "image/png", "roles": ["thumbnail"],
            "title": "Thumbnail",
            "description": (f"The {var.ov['year']} web overview of the land between 60 S and "
                            "84 N over Esri World Light Gray, rendered by "
                            "tools/make_thumbnail.py."),
            **file_meta(thumb),
        }
    rel = f"{var.id}/collection.json"
    first = up["creators"][0]
    return {
        "type": "Collection",
        "stac_version": "1.1.0",
        "stac_extensions": [PORTOLAN_SCHEMA, EXT["item_assets"], EXT["file"], EXT["proj"],
                            EXT["raster"], EXT["render"], EXT["sci"], EXT["contacts"],
                            EXT["classification"]],
        "id": var.id,
        "title": docs.collection_title(var),
        "description": docs.collection_description(var, up),
        "keywords": list(dict.fromkeys([
            "soil", v["name"], var.var, v["quantity"].split(" (")[0],
            "salt-affected soils", "land degradation", "agriculture", "1 km",
            "global", "time series", *up.get("keywords", [])])),
        "license": "CC-BY-4.0",
        "providers": [
            {"name": f"{first['name']} ({first.get('affiliation', 'author')})",
             "roles": ["producer", "licensor"],
             "url": record_page(up),
             "description": (f"Made the maps and publishes them on Zenodo (record "
                             f"{up['record']}, version {up['version']}) under CC BY 4.0.")},
            {"name": "Portolan Mirrors", "roles": ["host"], "url": HOSTING, "email": CONTACT,
             "description": ("Hosts lossless COG copies of the GeoTIFFs, class COGs, the STAC "
                             "metadata, an item index, an overview and documentation.")},
        ],
        "contacts": [{"name": "Portolan Mirrors", "organization": "Portolan Mirrors",
                      "roles": ["maintainer"], "emails": [{"value": CONTACT}]}],
        "extent": {"spatial": {"bbox": [var.bbox]},
                   "temporal": {"interval": [[var.oldest.start, var.newest.end]]}},
        "updated": utc(up["updated"]),
        "sci:citation": citation(up),
        "sci:doi": up["doi"],
        "summaries": {
            "gss:variable": [var.var],
            "gss:year": {"minimum": var.oldest.year, "maximum": var.newest.year},
            "gsd": [GSD],
            "proj:code": ["EPSG:4326"],
        },
        "renders": renders_for(var),
        "item_assets": {
            "data": {"type": COG, "roles": ["data"],
                     "title": f"{docs.short(var.var)}, 1 km, uint32 (COG)",
                     "data_type": "uint32", "nodata": layers.NODATA,
                     "raster:spatial_resolution": GSD,
                     "bands": [{"name": v["band"], "data_type": "uint32",
                                "nodata": layers.NODATA, "unit": v["unit"],
                                "raster:scale": layers.SCALE, "raster:offset": 0}]},
            "classes": {"type": COG, "roles": ["visual"],
                        "title": f"{docs.cap(docs.classes_title(var.var))}, 1 km (COG)",
                        "data_type": "uint8", "nodata": 0,
                        "classification:classes": class_entries(var.var)},
            "web-classes": {"type": COG, "roles": ["visual"],
                            "title": "Class COG in Web Mercator for the styles (styled years)",
                            "proj:code": "EPSG:3857", "data_type": "uint8", "nodata": 0,
                            "classification:classes": class_entries(var.var)},
            "web-values": {"type": COG, "roles": ["visual"],
                           "title": "Data COG in Web Mercator for the styles (newest year)",
                           "proj:code": "EPSG:3857", "data_type": "uint32",
                           "nodata": layers.NODATA,
                           "bands": [{"data_type": "uint32", "nodata": layers.NODATA,
                                      "unit": v["unit"], "raster:scale": layers.SCALE,
                                      "raster:offset": 0}]},
            "source": {"type": GEOTIFF, "roles": ["source"],
                       "title": "Zenodo's original GeoTIFF"},
        },
        "links": [
            {"rel": "root", "href": "../catalog.json", "type": "application/json",
             "title": TITLE},
            {"rel": "parent", "href": "../catalog.json", "type": "application/json",
             "title": TITLE},
            *doc_links("Collection README", "Collection agent guide"),
            *license_links(up),
            via_link(up),
            cite_link(up),
            paper_link(),
            {"rel": "related", "href": v["classes_url"], "type": "text/html",
             "title": f"Class source: {v['classes_source'].split(';')[0].split(':')[0]}"},
            *[{"rel": "child", "href": f"./{d}/catalog.json", "type": "application/json",
               "title": docs.decade_title(var.var, d)} for d in var.decades],
            *nav_links(rel),
        ],
        "assets": assets,
    }


def decade_catalog(var: Variable, decade: str, years: list[Year], up: dict) -> dict:
    rel = f"{var.id}/{decade}/catalog.json"
    return {
        "type": "Catalog",
        "stac_version": "1.1.0",
        "stac_extensions": [PORTOLAN_SCHEMA],
        "id": f"{var.id}-{decade}",
        "title": docs.decade_title(var.var, decade),
        "description": (f"The {len(years)} yearly maps of {var.v['name']} "
                        f"({var.var}) for {years[0].year} to {years[-1].year}. Read the "
                        "[agent guide](AGENTS.md) before you script reads."),
        "updated": utc(up["updated"]),
        "links": [
            {"rel": "root", "href": "../../catalog.json", "type": "application/json",
             "title": TITLE},
            {"rel": "parent", "href": "../collection.json", "type": "application/json",
             "title": docs.collection_title(var)},
            *doc_links("Decade README", "Decade agent guide"),
            *[{"rel": "item", "href": f"./{y.id}/{y.id}.json", "type": "application/geo+json",
               "title": y.title} for y in years],
            *nav_links(rel),
        ],
    }


# ---------------------------------------------------------------- root

def root_catalog(vars_: list[Variable], up: dict) -> dict:
    icon = CATALOG / "_assets" / "icon.png"
    return {
        "type": "Catalog",
        "stac_version": "1.1.0",
        "stac_extensions": [PORTOLAN_SCHEMA],
        "id": SLUG,
        "title": TITLE,
        "description": docs.root_description(vars_, up),
        "updated": utc(up["updated"]),
        "gss:zenodo_record": up["record"],
        # Zenodo's last-modified time of the record, so a metadata-only edit
        # (same record id) can be told from an older publication.
        "gss:zenodo_updated": up["updated"],
        "links": [
            {"rel": "root", "href": "./catalog.json", "type": "application/json",
             "title": TITLE},
            {"rel": "self", "href": f"{PUBLIC}/catalog.json", "type": "application/json"},
            *doc_links("Catalog README", "Catalog agent guide"),
            *license_links(up),
            via_link(up),
            cite_link(up),
            paper_link(),
            *[{"rel": "child", "href": f"./{v.id}/collection.json", "type": "application/json",
               "title": docs.collection_title(v)} for v in vars_],
            *nav_links("catalog.json"),
            *([{"rel": "icon", "href": "./_assets/icon.png", "type": "image/png",
                "title": "Catalog icon (the FAO salinity class colours; not a publisher logo)"}]
              if icon.exists() else []),
        ],
    }


# ---------------------------------------------------------------- outputs

def write_items_parquet(items: list[tuple[dict, str]], out: Path) -> None:
    """stac-geoparquet of the items, with absolute hrefs (the file is read
    from anywhere)."""
    import rustac
    absolute = []
    for item, rel_dir in items:
        item = json.loads(json.dumps(item))
        base = f"{PUBLIC}/{rel_dir}/"
        for obj in [*item["assets"].values(), *item["links"]]:
            obj["href"] = urljoin(base, obj["href"])
        absolute.append(item)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "items.parquet"
        rustac.write_sync(str(path), absolute)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, out)


def link_data(vars_: list[Variable], data: Path, partial: bool = False) -> None:
    """Symlink each hosted COG from ``data`` into the tree. ``partial`` (a
    sync runner holding only what it rebuilt) links what is there and leaves
    the rest to publish.py's check against the bucket."""
    pairs = []
    for var in vars_:
        if var.ov:
            pairs.append((data / var.id / "overview.tif", CATALOG / var.id / "overview.tif"))
        for y in var.years:
            for name in ("data.tif", "classes.tif", *(f"web-{k}.tif" for k in y.web)):
                pairs.append((data / y.dir / name, CATALOG / y.dir / name))
    for src, dst in pairs:
        if not src.exists():
            if partial:
                continue
            tool = ("make_web_cogs.py" if src.name.startswith("web-") else
                    "make_overview.py" if src.name == "overview.tif" else "make_cogs.py")
            raise SystemExit(f"{src} is missing: run tools/{tool}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.is_symlink() or dst.exists():
            if dst.is_symlink() and dst.resolve() == src.resolve():
                continue
            dst.unlink()
        dst.symlink_to(src.resolve())


def prune(vars_: list[Variable]) -> None:
    """Remove generated item and decade directories the states no longer hold,
    and styles for years that are no longer the oldest or the newest."""
    keep_dirs = {CATALOG / y.dir for v in vars_ for y in v.years}
    keep_dec = {CATALOG / v.id / d for v in vars_ for d in v.decades}
    for v in vars_:
        keep_styles = {f"{v.oldest.year}.json", f"{v.newest.year}.json",
                       f"{v.newest.year}-values.json"}
        for style in sorted((CATALOG / v.id / "styles").glob("*.json")):
            if style.name not in keep_styles:
                style.unlink()
        for dec in sorted((CATALOG / v.id).glob("*s")):
            if not dec.is_dir() or dec.name == "styles":
                continue
            if dec not in keep_dec:
                shutil.rmtree(dec)
                continue
            for item in sorted(dec.iterdir()):
                if item.is_dir() and item not in keep_dirs:
                    shutil.rmtree(item)


def build(data: Path | None, partial: bool = False) -> list[Variable]:
    up = json.loads((STATE / "upstream.json").read_text())
    vars_ = load(up)
    global TITLE
    TITLE = docs.root_title(vars_)
    prune(vars_)
    if data:
        link_data(vars_, data, partial)
    for var in vars_:
        cdir = CATALOG / var.id
        for y in (var.newest, var.oldest):
            dump(cdir / "styles" / f"{y.year}.json", style_for(var, y))
        dump(cdir / "styles" / f"{var.newest.year}-values.json", values_style(var))
        items = []
        for decade, years in var.decades.items():
            ddir = cdir / decade
            for y in years:
                item = item_for(y, var, up)
                dump(CATALOG / y.dir / f"{y.id}.json", item)
                items.append((item, y.dir))
            dump(ddir / "catalog.json", decade_catalog(var, decade, years, up))
            write_text(ddir / "README.md", docs.decade_readme(var, decade, years, up))
            write_text(ddir / "AGENTS.md", docs.decade_agents(var, decade, years))
        write_items_parquet(items, cdir / "items.parquet")
        coll = collection_for(var, up)
        coll["assets"]["items"].update(file_meta(cdir / "items.parquet"))
        dump(cdir / "collection.json", coll)
        write_text(cdir / "README.md", docs.collection_readme(var, up))
        write_text(cdir / "AGENTS.md", docs.collection_agents(var, up))
    dump(CATALOG / "catalog.json", root_catalog(vars_, up))
    write_text(CATALOG / "README.md", docs.root_readme(vars_, up))
    write_text(CATALOG / "AGENTS.md", docs.root_agents(vars_, up))
    return vars_


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", type=Path, default=None,
                    help="symlink the hosted COGs from this directory (work/data)")
    ap.add_argument("--partial", action="store_true",
                    help="with --data: link only the files that are there")
    args = ap.parse_args()
    vars_ = build(args.data, args.partial)
    print(f"built {len(vars_)} collection(s), "
          f"{sum(len(v.years) for v in vars_)} item(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
