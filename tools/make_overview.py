"""Render each collection's web overview from its newest item's class COG.

The overview is an 8-bit RGBA COG in Web Mercator on the zoom 6 grid (16384 x
16384 px, about 2.4 km at the equator), between 85.05 S and 85.05 N: the FAO
class colours of the newest year, with alpha 0 where the source has no data.
Each output pixel takes the most common class of the 1 km pixels under it
(mode). The data browser draws it on the collection page and the styles use it
below zoom 7; above that they draw the 1 km class COG.

Output: ``work/data/<collection>/overview.tif`` and its digests in
``state/overviews/<collection>.json``.

    python tools/make_overview.py                 # every collection
    python tools/make_overview.py --collection ece
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

from osgeo import gdal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layers  # noqa: E402

gdal.UseExceptions()
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "work" / "data"
STATE = ROOT / "state"
PUBLIC = "https://data.source.coop/portolan-mirrors/global-soil-salinity"
HALF = 20037508.342789244
ZOOM = 6
SIZE = 256 * 2 ** ZOOM


def digests(path: Path) -> dict:
    sha, md5 = hashlib.sha256(), hashlib.md5()  # noqa: S324
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 << 20), b""):
            sha.update(chunk)
            md5.update(chunk)
    return {"size": path.stat().st_size, "sha256": sha.hexdigest(), "md5": md5.hexdigest()}


def newest_items() -> dict[str, dict]:
    best: dict[str, dict] = {}
    for p in sorted((STATE / "cogs").glob("*.json")):
        st = json.loads(p.read_text())
        meta = layers.parse(st["key"])
        if meta["collection"] not in best or meta["year"] > best[meta["collection"]]["year"]:
            best[meta["collection"]] = {**meta, "state": st}
    return best


def stale() -> list[str]:
    """Collections whose overview is missing or not from the newest year."""
    out = []
    for coll, item in sorted(newest_items().items()):
        sp = STATE / "overviews" / f"{coll}.json"
        if not sp.exists() or json.loads(sp.read_text())["source_sha256"] != \
                item["state"]["classes"]["sha256"]:
            out.append(coll)
    return out


def class_cog(item: dict) -> Path:
    """The newest year's class COG: the local copy, or (a sync runner that did
    not convert it in this run) the published one, fetched and checked."""
    src = DATA / item["dir"] / "classes.tif"
    want = item["state"]["classes"]["sha256"]
    if not src.exists() or hashlib.sha256(src.read_bytes()).hexdigest() != want:
        import urllib.request
        url = f"{PUBLIC}/{item['dir']}/classes.tif"
        data = urllib.request.urlopen(url, timeout=300).read()
        if hashlib.sha256(data).hexdigest() != want:
            raise SystemExit(f"{src} is missing and {url} does not match its state: run "
                             "tools/make_cogs.py")
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_bytes(data)
    return src


def render(item: dict) -> dict:
    coll = item["collection"]
    src = class_cog(item)
    out = DATA / coll / "overview.tif"
    warped = out.with_name("overview.warp.tif")
    gdal.Warp(str(warped), str(src), options=gdal.WarpOptions(
        format="GTiff", dstSRS="EPSG:3857", outputBounds=[-HALF, -HALF, HALF, HALF],
        width=SIZE, height=SIZE, resampleAlg="mode", srcNodata=0, dstNodata=0,
        creationOptions=["TILED=YES", "COMPRESS=DEFLATE", "BIGTIFF=IF_SAFER"],
        multithread=True, warpOptions=["NUM_THREADS=16"]))
    tmp = out.with_name("overview.tmp.tif")
    gdal.Translate(str(tmp), str(warped), options=gdal.TranslateOptions(
        format="COG", rgbExpand="rgba", stats=True,
        creationOptions=["COMPRESS=DEFLATE", "BLOCKSIZE=512",
                         "OVERVIEW_RESAMPLING=NEAREST", "NUM_THREADS=16"]))
    warped.unlink()
    aux = tmp.with_name(tmp.name + ".aux.xml")
    if aux.exists():
        aux.unlink()
    os.replace(tmp, out)
    ds = gdal.Open(str(out))
    gt = ds.GetGeoTransform()
    state = {
        "collection": coll,
        "item": item["item"],
        "year": item["year"],
        "source_sha256": item["state"]["classes"]["sha256"],
        "shape": [ds.RasterYSize, ds.RasterXSize],
        "transform": [gt[1], gt[2], gt[0], gt[4], gt[5], gt[3]],
        "zoom": ZOOM,
        **digests(out),
    }
    ds = None
    (STATE / "overviews" / f"{coll}.json").write_text(json.dumps(state, indent=1) + "\n")
    print(f"{out.relative_to(ROOT)}: {state['size'] / 1e6:.1f} MB from {item['item']}")
    return state


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--collection", action="append", default=[])
    ap.add_argument("--if-stale", action="store_true",
                    help="only collections whose overview is not from the newest item")
    args = ap.parse_args()
    (STATE / "overviews").mkdir(parents=True, exist_ok=True)
    todo = stale() if args.if_stale else sorted(newest_items())
    for coll, item in sorted(newest_items().items()):
        if coll in todo and (not args.collection or coll in args.collection):
            render(item)
    return 0


if __name__ == "__main__":
    sys.exit(main())
