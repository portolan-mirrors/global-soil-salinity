"""Render each collection's framed 3:2 PNG thumbnail from its web overview.

The frame is the land between about 59 S and 84 N, all longitudes, at
1024 x 683 px in Web Mercator, over the Esri World Light Gray canvas, from
the collection's RGBA overview (tools/make_overview.py), nearest-neighbour so
the class colours stay exact. Where the overview's alpha is 0 the basemap
shows. The render fails, keeping the previous thumbnail, when the overview
colours less than MIN_COVER of the frame (a blank probe).

    python tools/make_thumbnail.py                 # every collection
    python tools/make_thumbnail.py --collection ece
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
from osgeo import gdal
from PIL import Image

gdal.UseExceptions()
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "work" / "data"
W, H = 1024, 683
HALF = 20037508.342789244
CENTRE_Y = 5.19e6          # metres: midway between 60 S and 84 N in Web Mercator
MIN_COVER = 0.15           # land is about a quarter of this frame
BASEMAP = """<GDAL_WMS><Service name="TMS"><ServerUrl>https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/${z}/${y}/${x}</ServerUrl></Service>
<DataWindow><UpperLeftX>-20037508.34</UpperLeftX><UpperLeftY>20037508.34</UpperLeftY><LowerRightX>20037508.34</LowerRightX><LowerRightY>-20037508.34</LowerRightY><TileLevel>15</TileLevel><TileCountX>1</TileCountX><TileCountY>1</TileCountY><YOrigin>top</YOrigin></DataWindow>
<Projection>EPSG:3857</Projection><BlockSizeX>256</BlockSizeX><BlockSizeY>256</BlockSizeY><BandsCount>3</BandsCount><Cache><Path>{cache}</Path></Cache></GDAL_WMS>"""
BASEMAP = BASEMAP.replace("{cache}", str(ROOT / "work" / "gdalwmscache"))


def frame() -> list[float]:
    half_h = HALF * H / W
    return [-HALF, CENTRE_Y - half_h, HALF, CENTRE_Y + half_h]


def warp(src: str, b: list[float], alg: str) -> np.ndarray:
    ds = gdal.Warp("", src, options=gdal.WarpOptions(
        format="MEM", dstSRS="EPSG:3857", outputBounds=b, width=W, height=H,
        resampleAlg=alg))
    return ds.ReadAsArray()


def render(overview: Path, out: Path) -> float:
    b = frame()
    with tempfile.TemporaryDirectory() as tmp:
        wms = Path(tmp) / "basemap.xml"
        wms.write_text(BASEMAP)
        base = warp(str(wms), b, "bilinear").transpose(1, 2, 0).astype(np.float32)
    rgba = warp(str(overview), b, "mode").transpose(1, 2, 0).astype(np.float32)
    alpha = rgba[..., 3:4] / 255
    img = base[..., :3] * (1 - alpha) + rgba[..., :3] * alpha
    cover = float((alpha[..., 0] > 0).mean())
    if cover < MIN_COVER:
        raise SystemExit(f"{overview}: only {cover:.0%} of the frame is coloured; keeping the "
                         "previous thumbnail")
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(out, optimize=True)
    print(f"{out.relative_to(ROOT)}: {cover:.0%} coloured")
    return cover


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--collection", action="append", default=[])
    args = ap.parse_args()
    for sp in sorted((ROOT / "state" / "overviews").glob("*.json")):
        coll = json.loads(sp.read_text())["collection"]
        if args.collection and coll not in args.collection:
            continue
        render(DATA / coll / "overview.tif", ROOT / "catalog" / coll / "thumbnail.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
