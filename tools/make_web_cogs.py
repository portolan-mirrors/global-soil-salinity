"""Build the Web Mercator display COGs that the styles draw.

maplibre-cog-protocol, the renderer the styles name, reads only EPSG:3857
COGs and does not reproject. The data and class COGs stay on Zenodo's
EPSG:4326 grid for analysis, so the styled years also get display copies on
the GoogleMapsCompatible tiling scheme at zoom 8 (about 611 m at the equator,
finer than the 30 arc-second source everywhere), warped with nearest
neighbour so every display pixel holds a source value:

* ``web-classes.tif``: the class COG (uint8, its colour table, 0 nodata),
  mode overviews; for the newest and the oldest year of each collection.
* ``web-values.tif``: the data COG (uint32, the same scale, unit and nodata),
  average overviews; for the newest year, for the continuous style.

Each output is checked: EPSG:3857, the tiling, the colour table or the scale,
embedded statistics, and that its pixels at known land points equal the
source's. ``state/web/<item>.json`` records the source digest and the
output's digests; a COG is rebuilt when its source changes.

    python tools/make_web_cogs.py            # every stale one, or missing from work/data
    python tools/make_web_cogs.py --check    # list what is stale, build nothing
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

from osgeo import gdal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layers  # noqa: E402

gdal.UseExceptions()
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "work" / "data"
STATE = ROOT / "state"
PUBLIC = "https://data.source.coop/portolan-mirrors/global-soil-salinity"
ZOOM = 8
THREADS = os.environ.get("GDAL_THREADS", "16")
# Land points (lon, lat) where every year of both variables has a value: the
# outputs must hold the source's pixel there.
PROBES = [(45.6, 38.1), (60.0, 44.5), (-69.77, -21.65), (84.35, 40.81)]


def digests(path: Path) -> dict:
    sha, md5 = hashlib.sha256(), hashlib.md5()  # noqa: S324
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 << 20), b""):
            sha.update(chunk)
            md5.update(chunk)
    return {"size": path.stat().st_size, "sha256": sha.hexdigest(), "md5": md5.hexdigest()}


def years() -> dict[str, list[dict]]:
    """Per collection, its states sorted by year."""
    out: dict[str, list[dict]] = {}
    for p in sorted((STATE / "cogs").glob("*.json")):
        st = json.loads(p.read_text())
        meta = layers.parse(st["key"])
        out.setdefault(meta["collection"], []).append({**meta, "state": st})
    return {k: sorted(v, key=lambda m: m["year"]) for k, v in out.items()}


def targets() -> list[tuple[dict, str]]:
    """(item, kind) pairs the styles draw: classes of the newest and the oldest
    year, values of the newest."""
    out = []
    for coll, ys in sorted(years().items()):
        out += [(ys[-1], "classes"), (ys[-1], "values")]
        if ys[0]["year"] != ys[-1]["year"]:
            out.append((ys[0], "classes"))
    return out


def state_path(item: dict) -> Path:
    return STATE / "web" / f"{item['item']}.json"


def source_name(kind: str) -> str:
    return {"classes": "classes", "values": "data"}[kind]


def stale(local: bool = False) -> list[tuple[dict, str]]:
    """Targets whose state is missing or from another source COG; with
    ``local``, also those whose file is not in work/data at its recorded size
    (a fresh clone has the states and no files). A sync runner leaves
    ``local`` off: the files it does not rebuild are already in the bucket."""
    out = []
    for item, kind in targets():
        sp = state_path(item)
        have = json.loads(sp.read_text()).get(kind) if sp.exists() else None
        want = item["state"][source_name(kind)]["sha256"]
        f = DATA / item["dir"] / f"web-{kind}.tif"
        if not have or have["source_sha256"] != want or (
                local and (not f.exists() or f.stat().st_size != have["size"])):
            out.append((item, kind))
    return out


def source(item: dict, kind: str) -> Path:
    """The item's local COG, or the published one fetched and checked."""
    name = source_name(kind)
    want = item["state"][name]
    path = DATA / item["dir"] / f"{name}.tif"
    if path.exists() and path.stat().st_size == want["size"] and \
            digests(path)["sha256"] == want["sha256"]:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".fetch")
    url = f"{PUBLIC}/{item['dir']}/{name}.tif"
    with urllib.request.urlopen(url, timeout=600) as r, open(tmp, "wb") as fh:  # noqa: S310
        while chunk := r.read(8 << 20):
            fh.write(chunk)
    if digests(tmp)["sha256"] != want["sha256"]:
        tmp.unlink()
        raise SystemExit(f"{url} does not match state/cogs ({item['key']}): run make_cogs.py")
    os.replace(tmp, path)
    return path


def _transform(a: int, b: int):
    from osgeo import osr
    out = []
    for code in (a, b):
        srs = osr.SpatialReference()
        srs.ImportFromEPSG(code)
        srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        out.append(srs)
    return osr.CoordinateTransformation(*out)


def pixel(path: Path, x: float, y: float) -> tuple[int, float, float]:
    """The value of the pixel holding (x, y), and that pixel's centre."""
    ds = gdal.Open(str(path))
    gt = ds.GetGeoTransform()
    col, row = int((x - gt[0]) / gt[1]), int((y - gt[3]) / gt[5])
    v = int(ds.GetRasterBand(1).ReadAsArray(col, row, 1, 1)[0, 0])
    return v, gt[0] + (col + 0.5) * gt[1], gt[3] + (row + 0.5) * gt[5]


def check_probe(src: Path, web: Path, lon: float, lat: float) -> int:
    """The display pixel at (lon, lat) must equal the source pixel under its
    centre (nearest-neighbour warp)."""
    x, y, _ = _transform(4326, 3857).TransformPoint(lon, lat)
    got, cx, cy = pixel(web, x, y)
    clon, clat, _ = _transform(3857, 4326).TransformPoint(cx, cy)
    want = pixel(src, clon, clat)[0]
    if got != want:
        raise SystemExit(f"{web}: {got} at {lon}, {lat}; the source has {want}")
    return got


def build(item: dict, kind: str) -> dict:
    src = source(item, kind)
    out = DATA / item["dir"] / f"web-{kind}.tif"
    tmp = out.with_name(f"web-{kind}.tmp.tif")
    subprocess.run([
        "gdal_translate", "-q", "-of", "COG", "-stats",
        "-co", "TILING_SCHEME=GoogleMapsCompatible", "-co", f"ZOOM_LEVEL={ZOOM}",
        "-co", "WARP_RESAMPLING=NEAREST",
        "-co", f"OVERVIEW_RESAMPLING={'MODE' if kind == 'classes' else 'AVERAGE'}",
        "-co", "COMPRESS=DEFLATE", "-co", "LEVEL=9", "-co", "BIGTIFF=YES",
        "-co", "ADD_ALPHA=NO", "-co", "SPARSE_OK=TRUE", "-co", f"NUM_THREADS={THREADS}",
        "--config", "GDAL_NUM_THREADS", THREADS, "--config", "GDAL_CACHEMAX", "4096",
        str(src), str(tmp)], check=True)
    aux = tmp.with_name(tmp.name + ".aux.xml")
    if aux.exists():
        raise SystemExit(f"{aux}: statistics went to a sidecar, not the COG")
    ds = gdal.Open(str(tmp))
    b = ds.GetRasterBand(1)
    srs = ds.GetSpatialRef()
    if srs is None or srs.GetAuthorityCode(None) != "3857" or b.GetBlockSize() != [256, 256]:
        raise SystemExit(f"{tmp}: not an EPSG:3857 COG on 256-pixel tiles")
    if b.GetMetadataItem("STATISTICS_VALID_PERCENT") is None:
        raise SystemExit(f"{tmp}: no embedded statistics")
    if kind == "classes":
        if b.GetColorTable() is None or b.GetNoDataValue() != 0:
            raise SystemExit(f"{tmp}: lost its colour table or nodata")
    elif b.GetScale() != layers.SCALE or b.GetNoDataValue() != layers.NODATA \
            or b.GetUnitType() != layers.VARIABLES[item["var"]]["unit"]:
        raise SystemExit(f"{tmp}: lost its scale, unit or nodata")
    gt, shape = ds.GetGeoTransform(), [ds.RasterYSize, ds.RasterXSize]
    stats = {k: float(b.GetMetadataItem(f"STATISTICS_{k.upper()}"))
             for k in ("minimum", "maximum", "mean", "stddev", "valid_percent")}
    ds = b = None
    nodata = 0 if kind == "classes" else layers.NODATA
    got = [check_probe(src, tmp, lon, lat) for lon, lat in PROBES]
    if all(v == nodata for v in got):
        raise SystemExit(f"{tmp}: no value at any probe point")
    os.replace(tmp, out)
    rec = {"source_sha256": item["state"][source_name(kind)]["sha256"], "zoom": ZOOM,
           "shape": shape, "transform": [gt[1], gt[2], gt[0], gt[4], gt[5], gt[3]],
           "stats": stats, **digests(out)}
    print(f"{out}: {rec['size'] / 1e6:.0f} MB")
    return rec


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="list what is stale")
    args = ap.parse_args()
    todo = stale(local=True)
    if args.check:
        for item, kind in todo:
            print(item["item"], kind)
        return 0
    update(todo)
    return 0


def update(todo: list[tuple[dict, str]] | None = None) -> None:
    """Build what is stale and drop the states of years no longer styled."""
    todo = stale() if todo is None else todo
    (STATE / "web").mkdir(parents=True, exist_ok=True)
    for item, kind in todo:
        rec = build(item, kind)
        sp = state_path(item)
        have = json.loads(sp.read_text()) if sp.exists() else {}
        have[kind] = rec
        tmp = sp.with_suffix(".tmp")
        tmp.write_text(json.dumps(have, indent=1) + "\n")
        os.replace(tmp, sp)
    keep = {state_path(item).name for item, _ in targets()}
    for sp in (STATE / "web").glob("*.json"):
        if sp.name not in keep:
            sp.unlink()     # a year no longer styled; the bucket keeps its file


if __name__ == "__main__":
    sys.exit(main())
