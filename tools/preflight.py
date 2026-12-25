"""Refuse to publish a catalog tree that is incomplete or does not match its files.

tools/publish.py calls ``problems()`` before any upload, dry run included:

* the root is this catalog, not the template placeholder, and no
  ``TODO(setup)`` survives in the root documents;
* every state is of a file in ``state/upstream.json`` (a file with no state
  yet is one a multi-run sync has not reached), every state has an item, and
  every item a state;
* each collection's ``items.parquet`` exists and holds exactly its item ids;
* every local file an asset declares has the declared size and, up to
  HASH_LIMIT, the declared sha256 (the data COGs, about 0.4 GB each, are
  checked on size here; tools/make_cogs.py hashed them when it wrote them).

``declared_files()`` lists every hosted file the tree declares (Zenodo's
``source`` files are absolute hrefs and are not), so that publish.py can
check that each one is either local or already in the bucket with the
declared size: a CI run holds only the files it rebuilt, and must not publish
metadata for a file that is nowhere.

    python tools/preflight.py      # prints the problems, exits 1 if any
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state"
PLACEHOLDER_IDS = {"example-catalog"}
HASH_LIMIT = 64 * 1024 * 1024


def sha256_multihash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return "1220" + digest.hexdigest()


def item_files(base: Path) -> list[Path]:
    """Item JSON: <collection>/<decade>/<item>/<item>.json."""
    return sorted(p for p in base.glob("*/*/*/*.json") if p.parent.name == p.stem)


def stac_files(base: Path) -> list[Path]:
    out = [base / "catalog.json"]
    out += sorted(base.glob("*/collection.json"))
    out += sorted(base.glob("*/*/catalog.json"))
    out += item_files(base)
    return out


def declared_files(base: Path) -> list[tuple[Path, dict]]:
    """(local path, asset) for every asset with a relative href."""
    out = []
    for doc in stac_files(base):
        if not doc.exists():
            continue
        data = json.loads(doc.read_text())
        for asset in (data.get("assets") or {}).values():
            href = asset.get("href", "")
            if "://" in href:
                continue
            out.append(((doc.parent / href).absolute(), asset))
    return out


def problems(base: Path) -> list[str]:
    out = []
    root_path = base / "catalog.json"
    if not root_path.exists():
        return [f"{root_path} is missing"]
    root = json.loads(root_path.read_text())
    if root.get("id") in PLACEHOLDER_IDS:
        out.append(f"the root catalog is the template placeholder {root['id']!r}")
    for name in ("catalog.json", "README.md", "AGENTS.md"):
        path = base / name
        if path.exists() and "TODO(setup)" in path.read_text():
            out.append(f"{name} still holds TODO(setup)")
    sys.path.insert(0, str(ROOT / "tools"))
    import layers
    up = json.loads((STATE / "upstream.json").read_text())
    keys = {f["key"] for f in up["files"]}
    have = {json.loads(p.read_text())["key"] for p in (STATE / "cogs").glob("*.json")}
    # A file with no state yet is one a multi-run sync has not reached: no
    # item describes it, which is consistent. A state for a file Zenodo no
    # longer lists is not.
    for k in sorted(have - keys):
        out.append(f"state/cogs/{Path(k).stem}.json: {k} is not in state/upstream.json")
    states = {layers.parse(k)["item"] for k in have}
    items = {p.stem: p for p in item_files(base)}
    for missing in sorted(states - set(items)):
        out.append(f"{missing} has a state but no item; run tools/build_catalog.py")
    for extra in sorted(set(items) - states):
        out.append(f"{items[extra].relative_to(base)} has no state in state/cogs/")
    import pyarrow.parquet as papq
    for coll in sorted(base.glob("*/collection.json")):
        cdir = coll.parent
        want = {i for i, p in items.items() if p.parent.parent.parent == cdir}
        pq = cdir / "items.parquet"
        if not pq.exists():
            out.append(f"{cdir.name}/items.parquet is missing; run tools/build_catalog.py")
            continue
        ids = set(papq.read_table(pq, columns=["id"]).column("id").to_pylist())
        if ids != want:
            out.append(f"{cdir.name}/items.parquet holds {len(ids)} ids, the tree {len(want)}")
    for path, asset in declared_files(base):
        if not path.exists():
            continue
        size = path.stat().st_size
        rel = path.relative_to(base.absolute())
        if "file:size" in asset and size != asset["file:size"]:
            out.append(f"{rel} is {size} bytes, its asset says {asset['file:size']}")
        elif "file:checksum" in asset and size <= HASH_LIMIT \
                and sha256_multihash(path) != asset["file:checksum"]:
            out.append(f"{rel} does not match its file:checksum")
    return out


def main() -> int:
    found = problems(ROOT / "catalog")
    for p in found:
        print(p)
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
