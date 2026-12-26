"""Run each collection's documented recipes against the publication and keep
what they print in ``state/doc_outputs.json``; tools/docs.py quotes it under
each recipe, and tests/test_doc_queries.py checks the quotes still hold.

An output is quoted only while its recipe and the files it reads are
unchanged (tools/docs.py), so a sync that adds a year drops the quotes until
this runs again. Run after a publish that changed the data, then rebuild:

    python tools/doc_outputs.py && python tools/build_catalog.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_catalog  # noqa: E402
import docs  # noqa: E402


def sql(code: str) -> str:
    con = duckdb.connect()
    con.sql("INSTALL httpfs; LOAD httpfs;")
    return "\n".join(repr(r) for r in con.sql(code.rstrip().rstrip(";")).fetchall())


def py(code: str) -> str:
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                          check=True, timeout=900)
    return proc.stdout.strip()


def main() -> int:
    up = json.loads((ROOT / "state" / "upstream.json").read_text())
    out = {}
    vars_ = build_catalog.load(up)
    code = docs.join_recipe(vars_)
    out["_root"] = {"join": {"code": code, "inputs": docs.join_inputs(vars_),
                             "output": py(code)}}
    print("_root", out["_root"]["join"]["output"])
    for var in vars_:
        out[var.id] = {}
        for name, recipe in docs.RECIPES.items():
            code = recipe(var)
            out[var.id][name] = {"code": code, "inputs": docs.recipe_inputs(var, name),
                                 "output": sql(code) if name == "duckdb" else py(code)}
        print(var.id, json.dumps(out[var.id], indent=1))
    (ROOT / "state" / "doc_outputs.json").write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
