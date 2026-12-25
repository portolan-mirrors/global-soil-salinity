"""Turn each upstream GeoTIFF into the two COGs this mirror hosts, and record them.

Zenodo's files are striped (one-row strips, LZW), not COGs, so the mirror
hosts converted copies. For each ``<VAR>_<YEAR>.tif`` (downloaded whole by
tools/zenodo.py, md5 checked):

1. ``data.tif``: the same uint32 values on the same grid, as a COG (DEFLATE
   with the horizontal predictor, 512 px tiles, averaged overviews), with
   GDAL's scale (0.001) and offset (0) and the nodata (4294967295) in the band
   metadata. Lossless: the band checksum must equal the source's, and GDAL's
   COG check must pass.
2. ``classes.tif``: uint8, the FAO class of each pixel (1 to 5, 0 for
   nodata), with the class colours as an embedded colour table; same grid,
   COG with mode overviews. This is what item pages draw at full resolution.

Statistics (exact, over every valid pixel at full resolution) and the class
histogram go to ``state/cogs/<VAR>_<YEAR>.json`` with the digests of both COGs.
The COGs are written to ``work/data/<collection>/<decade>/<item>/`` (the bucket
layout; tools/build_catalog.py links them into the tree and tools/publish.py
uploads them).

    python tools/make_cogs.py                    # every file without a current state
                                                 # and both COGs in work/data
    python tools/make_cogs.py --only ECe_1980.tif
    python tools/make_cogs.py --src DIR          # where the downloads are (default work/src)
    python tools/make_cogs.py --download         # fetch missing sources first, one at a time
    python tools/make_cogs.py --available        # only the sources already downloaded
    python tools/make_cogs.py --drop-source      # delete each source once converted
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
from osgeo import gdal
from osgeo_utils.samples import validate_cloud_optimized_geotiff as cogcheck

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layers  # noqa: E402
import zenodo  # noqa: E402

gdal.UseExceptions()
ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state" / "cogs"
DATA = ROOT / "work" / "data"
SRC = ROOT / "work" / "src"
ROWS = 1080            # rows per block read for classes and statistics
BINS = 1 << 22         # value histogram length (raw values up to ~4.2 million)
PCTS = [1, 2, 5, 25, 50, 75, 95, 98, 99, 99.9]
THREADS = os.environ.get("GDAL_THREADS", "16")
# Bumped when the COGs this tool writes change; a state from an older
# converter is re-made.
CONVERTER = 2


def digests(path: Path) -> dict:
    sha, md5 = hashlib.sha256(), hashlib.md5()  # noqa: S324
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 << 20), b""):
            sha.update(chunk)
            md5.update(chunk)
    return {"size": path.stat().st_size, "sha256": sha.hexdigest(), "md5": md5.hexdigest()}


def check_cog(path: Path) -> list[str]:
    warnings, errors, _ = cogcheck.validate(str(path), full_check=True)
    if errors:
        raise SystemExit(f"{path}: fails GDAL's COG check: {errors}")
    return warnings


def overviews(ds) -> list[list[int]]:
    b = ds.GetRasterBand(1)
    return [[b.GetOverview(i).YSize, b.GetOverview(i).XSize] for i in range(b.GetOverviewCount())]


def set_stats(band, st: dict) -> None:
    """Embed GDAL's band statistics (validators and readers look for them)."""
    for k in ("minimum", "maximum", "mean", "stddev", "valid_percent"):
        band.SetMetadataItem(f"STATISTICS_{k.upper()}", repr(float(st[k])))


def write_data_cog(src_path: Path, out: Path, var: str, raw_stats: dict) -> dict:
    tmp = out.with_name("data.tmp.tif")
    src = gdal.Open(str(src_path))
    sb = src.GetRasterBand(1)
    if gdal.GetDataTypeName(sb.DataType) != "UInt32" or sb.GetNoDataValue() != layers.NODATA:
        raise SystemExit(f"{src_path}: expected UInt32 with nodata {layers.NODATA}, got "
                         f"{gdal.GetDataTypeName(sb.DataType)} / {sb.GetNoDataValue()}")
    # A VRT carries the scale, offset and unit into the COG's band metadata.
    vrt = gdal.Translate("/vsimem/data.vrt", src, format="VRT")
    vb = vrt.GetRasterBand(1)
    vb.SetScale(layers.SCALE)
    vb.SetOffset(0)
    vb.SetUnitType(layers.VARIABLES[var]["unit"])
    set_stats(vb, raw_stats)    # of the stored integers, as GDAL computes them
    vb = None
    gdal.Translate(str(tmp), vrt, options=gdal.TranslateOptions(
        format="COG",
        creationOptions=["COMPRESS=DEFLATE", "PREDICTOR=YES", "LEVEL=6", "BLOCKSIZE=512",
                         "BIGTIFF=IF_SAFER", "OVERVIEW_RESAMPLING=AVERAGE",
                         f"NUM_THREADS={THREADS}"]))
    vrt = None
    gdal.Unlink("/vsimem/data.vrt")
    warnings = check_cog(tmp)
    cog = gdal.Open(str(tmp))
    cb = cog.GetRasterBand(1)
    if cb.Checksum() != sb.Checksum() or cog.GetGeoTransform() != src.GetGeoTransform():
        raise SystemExit(f"{tmp}: the copy's pixels or grid differ from the source")
    if cb.GetScale() != layers.SCALE or cb.GetNoDataValue() != layers.NODATA \
            or cb.GetUnitType() != layers.VARIABLES[var]["unit"]:
        raise SystemExit(f"{tmp}: scale {cb.GetScale()} / nodata {cb.GetNoDataValue()} not set")
    if cb.GetMetadataItem("STATISTICS_VALID_PERCENT") is None:
        raise SystemExit(f"{tmp}: the statistics were not embedded")
    ovs = overviews(cog)
    cog = cb = None
    verify_lossless(src_path, tmp)
    src = None
    os.replace(tmp, out)
    return {"overviews": ovs, "warnings": warnings, **digests(out)}


def verify_lossless(src_path: Path, cog_path: Path) -> None:
    """Every row of the COG equals the source's."""
    src, cog = gdal.Open(str(src_path)), gdal.Open(str(cog_path))
    sb, cb = src.GetRasterBand(1), cog.GetRasterBand(1)
    nx, ny = src.RasterXSize, src.RasterYSize
    for y in range(0, ny, ROWS):
        h = min(ROWS, ny - y)
        if not np.array_equal(sb.ReadAsArray(0, y, nx, h), cb.ReadAsArray(0, y, nx, h)):
            raise SystemExit(f"{cog_path}: rows {y}-{y + h} differ from {src_path}")


def classes_and_stats(src_path: Path, var: str, tmp_dir: Path) -> tuple[Path, dict]:
    """Classify every pixel and gather exact statistics in one pass."""
    edges = np.array(layers.edges_raw(var), dtype=np.uint32)
    src = gdal.Open(str(src_path))
    band = src.GetRasterBand(1)
    nx, ny = src.RasterXSize, src.RasterYSize
    gtiff = tmp_dir / "classes.raw.tif"
    drv = gdal.GetDriverByName("GTiff")
    out = drv.Create(str(gtiff), nx, ny, 1, gdal.GDT_Byte,
                     options=["COMPRESS=DEFLATE", "TILED=YES", "BLOCKXSIZE=512",
                              "BLOCKYSIZE=512", "BIGTIFF=IF_SAFER"])
    out.SetGeoTransform(src.GetGeoTransform())
    out.SetProjection(src.GetProjection())
    ob = out.GetRasterBand(1)
    ob.SetNoDataValue(0)
    ct = gdal.ColorTable()
    ct.SetColorEntry(0, (0, 0, 0, 0))
    for i, c in enumerate(layers.VARIABLES[var]["classes"], 1):
        ct.SetColorEntry(i, (*layers.rgb(c[4]), 255))
    ob.SetRasterColorTable(ct)
    ob.SetRasterColorInterpretation(gdal.GCI_PaletteIndex)
    hist = np.zeros(BINS, dtype=np.int64)
    over = 0            # valid values beyond the histogram (none expected)
    n = 0
    total = 0.0
    total_sq = 0.0
    vmin, vmax = None, None
    classes = np.zeros(len(edges) + 1, dtype=np.int64)
    cols_any = np.zeros(nx, dtype=bool)
    rows_valid = []
    for y in range(0, ny, ROWS):
        h = min(ROWS, ny - y)
        a = band.ReadAsArray(0, y, nx, h)
        valid = a != layers.NODATA
        v = a[valid]
        cols_any |= valid.any(axis=0)
        r = np.flatnonzero(valid.any(axis=1))
        if r.size:
            rows_valid += [y + int(r[0]), y + int(r[-1])]
        cls = np.zeros(a.shape, dtype=np.uint8)
        cls[valid] = (np.searchsorted(edges, v, side="right") + 1).astype(np.uint8)
        ob.WriteArray(cls, 0, y)
        if v.size:
            n += v.size
            f = v.astype(np.float64)
            total += f.sum()
            total_sq += (f * f).sum()
            lo, hi = int(v.min()), int(v.max())
            vmin = lo if vmin is None else min(vmin, lo)
            vmax = hi if vmax is None else max(vmax, hi)
            inside = v[v < BINS]
            over += v.size - inside.size
            hist += np.bincount(inside, minlength=BINS)[:BINS]
            classes += np.bincount(cls[valid], minlength=len(edges) + 2)[1:]
    if n == 0:
        raise SystemExit(f"{src_path}: no valid pixel")
    if over:
        raise SystemExit(f"{src_path}: {over} valid values exceed {BINS}; raise BINS")
    cum = np.cumsum(hist)
    pct = {}
    for p in PCTS:
        idx = int(np.searchsorted(cum, p / 100 * n, side="left"))
        pct[f"p{p:g}".replace(".", "_")] = round(idx * layers.SCALE, 3)
    mean = total / n
    std = max(0.0, total_sq / n - mean * mean) ** 0.5
    s = layers.SCALE
    stats = {
        "pixels": nx * ny,
        "valid": int(n),
        "valid_percent": round(100 * n / (nx * ny), 3),
        "minimum": round(vmin * s, 3),
        "maximum": round(vmax * s, 3),
        "mean": round(mean * s, 4),
        "stddev": round(std * s, 4),
        "raw": {"minimum": vmin, "maximum": vmax, "mean": round(mean, 2),
                "stddev": round(std, 2), "valid_percent": round(100 * n / (nx * ny), 3)},
        "percentiles": pct,
        "classes": [int(c) for c in classes],
        "class_edges": [int(e) for e in edges],
        # Pixel window holding every valid pixel: [row0, row1, col0, col1], inclusive.
        "window": [min(rows_valid), max(rows_valid), int(np.flatnonzero(cols_any)[0]),
                   int(np.flatnonzero(cols_any)[-1])],
    }
    values = np.arange(1, len(classes) + 1)
    cmean = float((values * classes).sum() / n)
    set_stats(ob, {
        "minimum": int(values[classes > 0].min()), "maximum": int(values[classes > 0].max()),
        "mean": round(cmean, 6),
        "stddev": round(float(((values - cmean) ** 2 * classes).sum() / n) ** 0.5, 6),
        "valid_percent": stats["valid_percent"]})
    ob.FlushCache()
    out = ob = None
    return gtiff, stats


def write_classes_cog(raw: Path, out: Path) -> dict:
    tmp = out.with_name("classes.tmp.tif")
    gdal.Translate(str(tmp), str(raw), options=gdal.TranslateOptions(
        format="COG", creationOptions=[
            "COMPRESS=DEFLATE", "LEVEL=9", "BLOCKSIZE=512", "BIGTIFF=IF_SAFER",
            "OVERVIEW_RESAMPLING=MODE", f"NUM_THREADS={THREADS}"]))
    warnings = check_cog(tmp)
    ds = gdal.Open(str(tmp))
    if ds.GetRasterBand(1).GetColorTable() is None:
        raise SystemExit(f"{tmp}: lost its colour table")
    if ds.GetRasterBand(1).GetMetadataItem("STATISTICS_VALID_PERCENT") is None:
        raise SystemExit(f"{tmp}: the statistics were not embedded")
    ovs = overviews(ds)
    ds = None
    os.replace(tmp, out)
    raw.unlink()
    return {"overviews": ovs, "warnings": warnings, **digests(out)}


def record_facts(up: dict) -> dict:
    """The facts of the record version a state's bytes came from, so an item
    a multi-run sync has not reached yet still cites its own version."""
    return {k: up[k] for k in ("record", "doi", "version", "title", "publication_date",
                               "creators")}


def retarget(st: dict, up: dict) -> dict | None:
    """A state whose bytes are this record's file, with this record's facts
    (a new version with the same file, or an in-place metadata edit); None
    when nothing changes or the bytes are not this record's."""
    f = next((f for f in up["files"] if f["key"] == st["key"]), None)
    if f is None or f["md5"] != st["md5"]:
        return None
    new = dict(st, record=up["record"], record_facts=record_facts(up))
    return None if new == st else new


def convert(up: dict, f: dict, src_dir: Path) -> dict:
    record = up["record"]
    meta = layers.parse(f["key"])
    src_path = src_dir / f["key"]
    if not src_path.exists() or src_path.stat().st_size != f["size"]:
        raise SystemExit(f"{src_path}: missing or incomplete; download it first (--download)")
    if zenodo.md5sum(src_path) != f["md5"]:
        raise SystemExit(f"{src_path}: md5 differs from Zenodo's {f['md5']}")
    outdir = DATA / meta["dir"]
    outdir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    raw, stats = classes_and_stats(src_path, meta["var"], outdir)
    data = write_data_cog(src_path, outdir / "data.tif", meta["var"], stats["raw"])
    classes = write_classes_cog(raw, outdir / "classes.tif")
    src = gdal.Open(str(src_path))
    gt = src.GetGeoTransform()
    md = src.GetMetadata("IMAGE_STRUCTURE")
    b = src.GetRasterBand(1)
    state = {
        "key": f["key"],
        "converter": CONVERTER,
        "record": record,
        "record_facts": record_facts(up),
        "size": f["size"],
        "md5": f["md5"],
        "source": {"compression": md.get("COMPRESSION"), "block": list(b.GetBlockSize()),
                   "overviews": b.GetOverviewCount()},
        "grid": {
            "shape": [src.RasterYSize, src.RasterXSize],
            "transform": [gt[1], gt[2], gt[0], gt[4], gt[5], gt[3]],
            "epsg": int(src.GetSpatialRef().GetAuthorityCode(None)),
            "data_type": "uint32",
            "nodata": layers.NODATA,
        },
        "data": data,
        "classes": classes,
        "stats": stats,
    }
    print(f"{f['key']}: data {data['size'] / 1e6:.0f} MB, classes "
          f"{classes['size'] / 1e6:.1f} MB, {time.time() - t0:.0f} s; valid "
          f"{stats['valid_percent']} %, max {stats['maximum']}", flush=True)
    return state


def save(path: Path, state: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1) + "\n")
    os.replace(tmp, path)


def current(sp: Path, f: dict, record: str) -> dict | None:
    """The saved state when it describes these bytes and both COGs are here
    at their recorded sizes (a fresh clone has the states and no COGs)."""
    if not sp.exists():
        return None
    st = json.loads(sp.read_text())
    if st["md5"] != f["md5"] or st.get("converter") != CONVERTER:
        return None
    out = DATA / layers.parse(f["key"])["dir"]
    for name in ("data", "classes"):
        p = out / f"{name}.tif"
        if not p.exists() or p.stat().st_size != st[name]["size"]:
            return None
    var = layers.parse(f["key"])["var"]
    if st["stats"].get("class_edges") != layers.edges_raw(var):
        return None                  # the class edges changed: re-classify
    return st


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", action="append", default=[], help="a file key (repeatable)")
    ap.add_argument("--src", type=Path, default=SRC)
    ap.add_argument("--download", action="store_true",
                    help="download each missing source from Zenodo first, one at a time")
    ap.add_argument("--drop-source", action="store_true",
                    help="delete each source after it is converted")
    ap.add_argument("--limit", type=int, default=0, help="convert at most this many files")
    ap.add_argument("--available", action="store_true",
                    help="skip files whose download is not complete yet")
    ap.add_argument("--upstream", type=Path, default=ROOT / "state" / "upstream.json")
    args = ap.parse_args()
    up = json.loads(args.upstream.read_text())
    STATE.mkdir(parents=True, exist_ok=True)
    todo = []
    for f in up["files"]:
        if args.only and f["key"] not in args.only:
            continue
        layers.parse(f["key"])           # fail early on a name the catalog cannot place
        sp = STATE / (Path(f["key"]).stem + ".json")
        have = current(sp, f, up["record"])
        if have and not args.only:
            moved = retarget(have, up)
            if moved:
                save(sp, moved)
                print(f"{f['key']}: same bytes; record facts of {up['record']}")
            continue
        if args.available and not args.download:
            got = args.src / f["key"]
            if not got.exists() or got.stat().st_size != f["size"]:
                continue
        todo.append((f, sp))
    if args.limit:
        todo = todo[:args.limit]
    print(f"{len(todo)} file(s) to convert", flush=True)
    for i, (f, sp) in enumerate(todo, 1):
        if args.download:
            zenodo.download(up["record"], f, args.src)
        save(sp, convert(up, f, args.src))
        if args.drop_source:
            (args.src / f["key"]).unlink()
        print(f"[{i}/{len(todo)}] done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
