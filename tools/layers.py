"""What each upstream file is: its collection, item and year, and the classes
the class pictures and renders use.

File names are ``<VAR>_<YEAR>.tif``, VAR being ``ECe`` or ``ESP``. A name this
module cannot place stops the build or the sync for a person to decide.
"""
from __future__ import annotations

import re

SCALE = 0.001                 # the record: "the scale factor for ECe and ESP maps is 0.001"
NODATA = 4294967295           # the record's 4.2949673e+09: the uint32 maximum, as GDAL reads it
FAO39 = "https://www.fao.org/4/x5871e/x5871e00.htm"
FAO39_SALINE = "https://www.fao.org/4/x5871e/x5871e04.htm"
FAO39_SODIC = "https://www.fao.org/4/x5871e/x5871e05.htm"

# Class edges are in physical units; a value on an edge belongs to the upper
# class (lower <= value < upper); the last class is open-ended. Colours are
# this mirror's choice (FAO publishes no colours for these tables): a light
# first class, darkening with severity; ESP's sodic class is red.
VARIABLES = {
    "ECe": {
        "collection": "ece",
        "name": "soil salinity",
        "quantity": "electrical conductivity of the saturated soil extract (ECe)",
        "unit": "dS/m",
        "band": "ece",
        "classes_source": ("FAO Soils Bulletin 39 (Abrol, Yadav and Massoud 1988), "
                           "Table 10, \"Soil salinity classes and crop growth\""),
        "classes_url": FAO39_SALINE,
        # Why the quantity matters, quoted from FAO Soils Bulletin 39.
        "why": ("Excess soil salinity causes poor and spotty stands of crops, uneven and "
                "stunted growth and poor yields, the extent depending on the degree of "
                "salinity."),
        "classes": [
            # (lower, upper, name, FAO's effect on crops, colour)
            (0, 2, "Non saline", "Salinity effects negligible", "#ebe8c3"),
            (2, 4, "Slightly saline", "Yields of sensitive crops may be restricted", "#fec44f"),
            (4, 8, "Moderately saline", "Yields of many crops are restricted", "#fd8d3c"),
            (8, 16, "Strongly saline", "Only tolerant crops yield satisfactorily", "#e31a1c"),
            (16, None, "Very strongly saline",
             "Only a few very tolerant crops yield satisfactorily", "#800026"),
        ],
    },
    "ESP": {
        "collection": "esp",
        "name": "soil sodicity",
        "quantity": "exchangeable sodium percentage (ESP)",
        "unit": "%",
        "band": "esp",
        "classes_source": ("FAO Soils Bulletin 39 (Abrol, Yadav and Massoud 1988), "
                           "chapter 4: sodic soils have an ESP above 15; \"for some soils a "
                           "lower ESP (6) has been suggested as a limiting value\"; crop "
                           "yields of sensitive crops are seriously affected above about 10 "
                           "(Table 32). The 2 % split is this mirror's, for legibility: the "
                           "maps hold almost no ESP above 15"),
        "classes_url": FAO39_SODIC,
        "why": ("As the proportion of exchangeable sodium increases, the soil tends to "
                "become more dispersed which results in the breakdown of soil aggregates "
                "and lowers the permeability of the soil to air and water"),
        "classes": [
            (0, 2, "Very low", "Below the lowest FAO 39 limit (this mirror's split)", "#e2ebf3"),
            (2, 6, "Low", "Below the lower limit FAO 39 mentions for some soils (6)", "#9ecae1"),
            (6, 10, "Moderate", "At or above FAO 39's lower limit for some soils (6)", "#4292c6"),
            (10, 15, "High, not sodic",
             "Yields of sensitive crops seriously affected above about 10 (FAO 39, Table 32)",
             "#08519c"),
            (15, None, "Sodic or at the limit",
             "FAO 39 defines sodic soils as ESP above 15; this class also holds pixels at "
             "exactly 15", "#d7301f"),
        ],
    },
}
NAME = re.compile(r"^(ECe|ESP)_(\d{4})\.tif$")


def parse(key: str) -> dict:
    m = NAME.match(key)
    if not m:
        raise SystemExit(f"{key}: not a <ECe|ESP>_<year>.tif name; extend tools/layers.py")
    var, year = m.group(1), int(m.group(2))
    v = VARIABLES[var]
    decade = f"{year // 10 * 10}s"
    item = f"{v['collection']}-{year}"
    return {"var": var, "year": year, "collection": v["collection"], "decade": decade,
            "item": item, "key": key,
            # the item's directory, in the catalog tree and the bucket
            "dir": f"{v['collection']}/{decade}/{item}"}


def edges_raw(var: str) -> list[int]:
    """The class edges as stored integers (value / SCALE), without 0."""
    return [round(c[1] / SCALE) for c in VARIABLES[var]["classes"] if c[1] is not None]


def rgb(hexcolour: str) -> list[int]:
    return [int(hexcolour[i:i + 2], 16) for i in (1, 3, 5)]


# Every class is lower <= value < upper: a value on an edge (exactly 16.000
# dS/m, say) belongs to the upper class. classify() applies this rule and
# range_text() states it, so the rasters and every legend agree.
def classify(raw, var: str):
    """Class numbers 1..n of an array of valid stored integers."""
    import numpy as np
    edges = np.array(edges_raw(var), dtype=np.uint32)
    return (np.searchsorted(edges, raw, side="right") + 1).astype(np.uint8)


def range_text(c: tuple, unit: str = "") -> str:
    """The class range with its bounds explicit, e.g. '2 to < 4 dS/m', '>= 16 dS/m'."""
    lo, hi = c[0], c[1]
    u = f" {unit}" if unit else ""
    return f"{lo:g} to < {hi:g}{u}" if hi is not None else f"≥ {lo:g}{u}"


def class_label(c: tuple, unit: str = "") -> str:
    return f"{c[2]} ({range_text(c, unit)})"
