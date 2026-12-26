"""Pick up a new version of the Zenodo record, a few files per run.

The change signal is one API request: the newest version of the concept
record (tools/zenodo.py ``latest``), compared with ``state/upstream.json``.

* Same record, nothing in it changed, and every file has a current state:
  nothing to do (exit 0, changed=false).
* A metadata edit, or a new version whose files keep their md5: the record
  facts are rewritten and the tree rebuilt; no file is downloaded. A state
  whose bytes are unchanged takes the new record id.
* A file that is new, or whose md5 differs from its state's, is **due**. Each
  run downloads (tools/zenodo.py, one request at a time) and converts
  (tools/make_cogs.py) at most ``--limit`` due files, newest years first, and
  keeps their COGs in ``work/data/`` for tools/publish.py to upload after the
  gates. A due file that was not reached keeps its old state, so its item
  goes on describing exactly the bytes the bucket holds (with the record
  version they came from); the next run continues. The summary says how many
  remain (``remaining``), and the workflow dispatches itself again.
* A collection overview (and its thumbnail) is re-rendered whenever it is not
  from the newest year's class COG. ``state/sync_pending.json`` marks a run
  that changed states and has not rebuilt the tree yet; the next run then
  finishes the overviews, thumbnails and tree even if Zenodo shows nothing
  new. (In CI a failed run's files are discarded; this is for local runs.)
* A file the new version dropped: its state is removed, so its item goes.
* A file name tools/layers.py cannot place stops the run (exit 1) for a
  person to decide.

Then the tree is rebuilt. The workflow gates, publishes and commits.

    python tools/sync.py --dry-run          # what is due, and why
    python tools/sync.py                    # convert up to --limit files, rebuild
    python tools/sync.py --limit 0          # every due file (a local rebuild)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layers  # noqa: E402
import zenodo  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state"
UPSTREAM = STATE / "upstream.json"
# Written before a run changes any state, removed once the tree is rebuilt:
# while it exists, a rerun finishes the derived work (overviews, thumbnails,
# the tree) even when Zenodo shows nothing new.
PENDING = STATE / "sync_pending.json"
SUMMARY = ROOT / "work" / "sync" / "summary.json"
DATA = ROOT / "work" / "data"
SRC = ROOT / "work" / "src"
LIMIT = 8     # files per CI run: about 3.5 GB of COGs on the runner, under an hour


def state_md5s() -> dict[str, str]:
    """Each state's md5; None for a state an older converter (or other class
    edges) made, so that the file is due again."""
    from make_cogs import CONVERTER
    out = {}
    for p in (STATE / "cogs").glob("*.json"):
        st = json.loads(p.read_text())
        fresh = st.get("converter") == CONVERTER and st["stats"].get("class_edges") == \
            layers.edges_raw(layers.parse(st["key"])["var"])
        out[st["key"]] = st["md5"] if fresh else None
    return out


def newest_first(keys) -> list[str]:
    return sorted(keys, key=lambda k: (-layers.parse(k)["year"], k))


def edges_changed() -> list[str]:
    """States classified with class edges other than tools/layers.py's."""
    out = []
    for p in (STATE / "cogs").glob("*.json"):
        st = json.loads(p.read_text())
        if st["stats"].get("class_edges") != layers.edges_raw(layers.parse(st["key"])["var"]):
            out.append(st["key"])
    return sorted(out)


def stale_facts(probe: dict) -> list[str]:
    """States whose bytes are the probe's file but whose record facts are not."""
    from make_cogs import retarget
    return sorted(json.loads(p.read_text())["key"] for p in (STATE / "cogs").glob("*.json")
                  if retarget(json.loads(p.read_text()), probe))


def plan(probe: dict, state: dict, have: dict[str, str], pending: bool = False,
         facts: list[str] | None = None) -> dict:
    """What a run must do. ``have`` maps each file with a state to its md5 (a
    state from an older converter counts as absent); ``pending``: an earlier
    run stopped before it rebuilt the tree; ``facts``: states whose record
    facts are out of date (fixed without a download)."""
    new = {f["key"]: f for f in probe["files"]}
    for k in new:
        layers.parse(k)  # raises SystemExit on a name the catalog cannot place
    due = newest_first(k for k, f in new.items() if have.get(k) != f["md5"])
    dropped = sorted(k for k in have if k not in new)
    metadata = probe != state
    return {
        "record": {"from": state.get("record"), "to": probe["record"]},
        "metadata_changed": metadata,
        "due": due,
        "dropped": dropped,
        "unfinished": pending,
        "stale_facts": facts or [],
        "changed": bool(metadata or due or dropped or pending or facts),
    }


def set_output(**values) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    with open(path, "a") as out:
        for k, v in values.items():
            out.write(f"{k}={v}\n")


def write_summary(summary: dict) -> None:
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(json.dumps(summary, indent=1) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="print what is due and stop")
    ap.add_argument("--limit", type=int, default=LIMIT,
                    help=f"due files to convert in this run (default {LIMIT}; 0: all)")
    args = ap.parse_args()

    probe = zenodo.describe(zenodo.latest())
    state = json.loads(UPSTREAM.read_text())
    summary = plan(probe, state, state_md5s(), PENDING.exists(), stale_facts(probe))
    take = summary["due"] if args.limit == 0 else summary["due"][:args.limit]
    summary["this_run"] = take
    summary["remaining"] = len(summary["due"]) - len(take)
    print(f"record {summary['record']['from']} -> {summary['record']['to']}; metadata "
          f"changed: {summary['metadata_changed']}")
    print(f"due: {summary['due'] or 'nothing'}; dropped: {summary['dropped'] or 'nothing'}")
    print(f"this run: {take or 'nothing'}; remaining after it: {summary['remaining']}")
    write_summary(summary)
    set_output(changed=str(summary["changed"]).lower(), due=str(len(take)),
               remaining=str(summary["remaining"]))
    redo_edges = edges_changed()
    bounded = redo_edges and args.limit != 0 and len(summary["due"]) > args.limit
    if bounded:
        print(f"note: {len(redo_edges)} file(s) were classified with other class edges; a "
              "real run needs --limit 0 (all at once)")
    if args.dry_run or not summary["changed"]:
        return 0
    if bounded:
        # Items take their class tables from tools/layers.py: a tree with
        # files classified both ways cannot be built, so this cannot be done
        # in bounded runs. Stop before any download or state change.
        raise SystemExit("re-make every file at once from the VM: tools/sync.py --limit 0")

    import build_catalog
    import make_cogs
    import make_overview
    import make_thumbnail
    PENDING.write_text(json.dumps({"record": probe["record"]}) + "\n")
    UPSTREAM.write_text(json.dumps(probe, indent=1) + "\n")
    for key in summary["dropped"]:
        (STATE / "cogs" / f"{Path(key).stem}.json").unlink(missing_ok=True)
    files = {f["key"]: f for f in probe["files"]}
    # Files whose bytes did not change take the new record's id and facts
    # (a new version, or an in-place edit of the same record), with no request.
    for p in (STATE / "cogs").glob("*.json"):
        moved = make_cogs.retarget(json.loads(p.read_text()), probe)
        if moved:
            make_cogs.save(p, moved)
    for i, key in enumerate(take, 1):
        zenodo.download(probe["record"], files[key], SRC)
        make_cogs.save(STATE / "cogs" / f"{Path(key).stem}.json",
                       make_cogs.convert(probe, files[key], SRC))
        (SRC / key).unlink()
        print(f"[{i}/{len(take)}] {key} converted", flush=True)
    redo = make_overview.stale()
    for coll in redo:
        make_overview.render(make_overview.newest_items()[coll])
    # A thumbnail follows its overview; after an interrupted run, redo them all.
    for coll in (sorted(make_overview.newest_items()) if summary["unfinished"] else redo):
        overview = DATA / coll / "overview.tif"
        if not overview.exists():
            make_overview.render(make_overview.newest_items()[coll])
        make_thumbnail.render(overview, ROOT / "catalog" / coll / "thumbnail.png")
    # The styles' Web Mercator display copies follow the newest and oldest years.
    import make_web_cogs
    make_web_cogs.update()
    # Link what this run made; publish.py checks the rest is in the bucket.
    build_catalog.build(DATA, partial=True)
    PENDING.unlink()
    write_summary(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
