#!/usr/bin/env python3
"""The generated tree is complete and agrees with the states.

* Every collection that has items has an ``items.parquet`` (stac-geoparquet,
  with ``stac_version``, ``assets``, ``bbox`` and ``geometry``) registered as
  a ``collection-mirror`` asset, one row per item, every href absolute. A
  single-file collection (a collection-level data asset and no items, per
  PORTO-CORE-017 and rashid PTL-COL-001) is exempt.
* Per collection, the ids of the states, the item files, the decade
  subcatalogs' item links and the parquet rows are the same set, with no
  duplicates.
* Each item's data and classes assets are the hosted COGs of its state (size
  and sha256), its source asset is Zenodo's file (content URL, size, md5), the
  data asset carries the scale and nodata, and the item page has a render
  that draws the full-resolution class COG.
* Rebuilding the tree from the states changes no tracked file (the generator,
  not a hand edit, wrote it).

Run after tools/build_catalog.py.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
STATE = ROOT / "state"
REQUIRED = {"id", "stac_version", "assets", "bbox", "geometry", "collection"}
sys.path.insert(0, str(ROOT / "tools"))
import layers  # noqa: E402

failures = []
root = json.loads((CATALOG / "catalog.json").read_text())
children = [link["href"] for link in root["links"] if link["rel"] == "child"]
if not children:
    failures.append("the root catalog has no child collection")

all_states: dict[str, dict[str, dict]] = {}
for p in sorted((STATE / "cogs").glob("*.json")):
    st = json.loads(p.read_text())
    meta = layers.parse(st["key"])
    all_states.setdefault(meta["collection"], {})[meta["item"]] = st
for href in children:
    cpath = CATALOG / href
    cdir = cpath.parent
    coll = json.loads(cpath.read_text())
    cid = coll["id"]
    states = all_states.get(cid, {})
    item_files = sorted(p for p in cdir.rglob("*.json")
                        if p.stem == p.parent.name and p.parent != cdir)
    has_data_asset = any("data" in a.get("roles", []) for a in coll.get("assets", {}).values())
    if not item_files and has_data_asset:
        print(f"ok  {cid}: single-file collection, no items.parquet needed")
        continue
    parquet = cdir / "items.parquet"
    if not parquet.exists():
        failures.append(f"{cid}: items.parquet is missing")
        continue
    if coll["assets"].get("items", {}).get("roles") != ["collection-mirror"]:
        failures.append(f"{cid}: no collection-mirror asset for items.parquet")
    table = pq.read_table(parquet)
    missing = REQUIRED - set(table.column_names)
    if missing:
        failures.append(f"{cid}: items.parquet lacks {sorted(missing)}")
    linked = []
    for sub in sorted(cdir.glob("*/catalog.json")):
        for link in json.loads(sub.read_text())["links"]:
            if link["rel"] == "item":
                linked.append(Path(link["href"]).stem)
    rows = table.column("id").to_pylist()
    sets = {"states": list(states), "item files": [p.stem for p in item_files],
            "item links": linked, "parquet rows": rows}
    for name, ids in sets.items():
        if len(ids) != len(set(ids)):
            failures.append(f"{cid}: duplicate ids among the {name}")
        if set(ids) != set(states):
            failures.append(f"{cid}: the {name} differ from the states: "
                            f"missing {sorted(set(states) - set(ids))}, "
                            f"unexpected {sorted(set(ids) - set(states))}")
    for path in item_files:
        item = json.loads(path.read_text())
        st = states.get(item["id"])
        if st is None:
            continue
        a = item["assets"]
        url = f"https://zenodo.org/api/records/{st['record']}/files/{st['key']}/content"
        for key, part in (("data", "data"), ("classes", "classes")):
            got = a.get(key, {})
            if got.get("href") != f"./{key}.tif" or got.get("file:size") != st[part]["size"] \
                    or got.get("file:checksum") != "1220" + st[part]["sha256"]:
                failures.append(f"{item['id']}: {key} is not the hosted COG of the state")
            if "profile=cloud-optimized" not in got.get("type", ""):
                failures.append(f"{item['id']}: {key} is not typed as a COG")
        src = a.get("source", {})
        if src.get("href") != url or src.get("file:size") != st["size"] \
                or src.get("file:checksum") != "d50110" + st["md5"]:
            failures.append(f"{item['id']}: source is not Zenodo's file of the state")
        band = a.get("data", {}).get("bands", [{}])[0]
        if band.get("raster:scale") != layers.SCALE or band.get("nodata") != layers.NODATA:
            failures.append(f"{item['id']}: the data band lacks the scale or the nodata")
        default = item["properties"].get("renders", {}).get("default", {})
        if default.get("assets") != ["classes"] or not default.get("colormap") \
                or "visual" not in a.get("classes", {}).get("roles", []):
            failures.append(f"{item['id']}: no default render of the visual class COG")
    for col in ("assets", "links"):
        for value in table.column(col).to_pylist():
            hrefs = [x["href"] for x in (value.values() if col == "assets" else value) if x]
            if any("://" not in h for h in hrefs):
                failures.append(f"{cid}: items.parquet holds a relative {col} href")
                break
    print(f"ok  {cid}: {len(rows)} items")


# maplibre-cog-protocol reads only EPSG:3857: every cog:// source in a style
# must be an asset declared in EPSG:3857 (an overview or a web-* display COG).
PUBLIC_BASE = "https://data.source.coop/portolan-mirrors/global-soil-salinity/"
declared = {}
for path in CATALOG.rglob("*.json"):
    if path.parent.name == "styles":
        continue
    obj = json.loads(path.read_text())
    for a in (obj.get("assets") or {}).values():
        href = a.get("href", "")
        if href.startswith("./") and href.endswith(".tif"):
            rel = (path.parent / href[2:]).relative_to(CATALOG).as_posix()
            declared[rel] = a.get("proj:code")
n_cog = 0
for style in CATALOG.glob("*/styles/*.json"):
    for src in json.loads(style.read_text())["sources"].values():
        url = src.get("url", "")
        if not url.startswith("cog://"):
            continue
        n_cog += 1
        rel = url[len("cog://"):].split("#")[0].removeprefix(PUBLIC_BASE)
        if declared.get(rel) != "EPSG:3857":
            failures.append(f"{style.relative_to(ROOT)}: {rel} is not a declared EPSG:3857 "
                            f"asset ({declared.get(rel)!r})")
print(f"ok  {n_cog} cog:// style sources checked for EPSG:3857")


# The tree is the generator's output: a rebuild from state/ changes no byte of
# any JSON or Markdown file under catalog/.
def snapshot() -> dict:
    return {p: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(CATALOG.rglob("*")) if p.suffix in (".json", ".md")}


before = snapshot()
proc = subprocess.run([sys.executable, str(ROOT / "tools" / "build_catalog.py")], cwd=ROOT,
                      capture_output=True, text=True)
if proc.returncode != 0:
    failures.append(f"build_catalog.py failed: {proc.stderr.strip()[-300:]}")
after = snapshot()
changed = sorted(str(p.relative_to(ROOT)) for p in set(before) | set(after)
                 if before.get(p) != after.get(p))
if changed:
    failures.append("rebuilding from state/ changed: " + ", ".join(changed[:10]))

if failures:
    print("\n".join(f"FAIL {f}" for f in failures))
    sys.exit(1)
print("generated tree complete")
