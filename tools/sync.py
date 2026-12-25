"""Pick up a new version of the Zenodo record, and only what it changed.

The change signal is one API request: the newest version of the concept
record (tools/zenodo.py ``latest``), compared with ``state/upstream.json``.

* Same record and nothing in it changed: nothing to do (exit 0, changed=false).
* A metadata edit, or a new version whose files keep their md5: the state is
  rewritten and the tree rebuilt; no file is downloaded.
* A file that is new or whose md5 changed (or that has no state yet) is
  **due**: it is downloaded whole (tools/zenodo.py, one request at a time),
  converted (tools/make_cogs.py), and its two COGs are uploaded at once and
  deleted from the runner, so the runner's disk holds one year at a time.
  The collection overview and thumbnail are re-rendered when the newest year
  changed.
* A file the new version dropped: its state is removed, so its item goes.
* A file name tools/layers.py cannot place stops the run (exit 1) for a
  person to decide.

Then the tree is rebuilt. The workflow gates, publishes the metadata and
commits ``state/``.

    python tools/sync.py --dry-run              # what is due, and why
    python tools/sync.py                        # CI: uploads with the job's role
    python tools/sync.py --via-proxy            # from the VM, through data.source.coop
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layers  # noqa: E402
import zenodo  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state"
UPSTREAM = STATE / "upstream.json"
SUMMARY = ROOT / "work" / "sync" / "summary.json"
DATA = ROOT / "work" / "data"
SRC = ROOT / "work" / "src"


def state_md5s() -> dict[str, str]:
    out = {}
    for p in (STATE / "cogs").glob("*.json"):
        st = json.loads(p.read_text())
        out[st["key"]] = st["md5"]
    return out


def plan(probe: dict, state: dict, have: dict[str, str]) -> dict:
    """What a run must do. ``have`` maps each file with a state to its md5."""
    new = {f["key"]: f for f in probe["files"]}
    for k in new:
        layers.parse(k)  # raises SystemExit on a name the catalog cannot place
    due = sorted(k for k, f in new.items() if have.get(k) != f["md5"])
    dropped = sorted(k for k in have if k not in new)
    metadata = probe != state
    return {
        "record": {"from": state.get("record"), "to": probe["record"]},
        "metadata_changed": metadata,
        "due": due,
        "dropped": dropped,
        "changed": bool(metadata or due or dropped),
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


def uploader(via_proxy: bool):
    """A function that uploads files under work/data/ to their bucket keys."""
    import publish
    config = publish.load_config()
    if via_proxy:
        config = publish.via_proxy(config)
    bucket, prefix = publish.split_s3_uri(config["write_prefix"])
    session = publish.aws_session(config)

    def upload(paths: list[Path]) -> None:
        ups = [publish.Upload(p, f"{prefix}/{p.relative_to(DATA).as_posix()}",
                              publish.content_type_for(p)) for p in paths]
        failed = publish.upload_all(session, bucket, ups, config)
        if failed:
            raise SystemExit(f"upload failed: {failed}")
    return upload


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="print what is due and stop")
    ap.add_argument("--via-proxy", action="store_true",
                    help="upload through the data.source.coop gateway (local runs)")
    ap.add_argument("--keep", action="store_true",
                    help="keep the converted COGs and sources (a local rebuild)")
    args = ap.parse_args()

    probe = zenodo.describe(zenodo.latest())
    state = json.loads(UPSTREAM.read_text())
    summary = plan(probe, state, state_md5s())
    print(f"record {summary['record']['from']} -> {summary['record']['to']}; metadata "
          f"changed: {summary['metadata_changed']}")
    print(f"due: {summary['due'] or 'nothing'}; dropped: {summary['dropped'] or 'nothing'}")
    write_summary(summary)
    set_output(changed=str(summary["changed"]).lower(), due=str(len(summary["due"])))
    if args.dry_run or not summary["changed"]:
        return 0

    UPSTREAM.write_text(json.dumps(probe, indent=1) + "\n")
    for key in summary["dropped"]:
        (STATE / "cogs" / f"{Path(key).stem}.json").unlink(missing_ok=True)

    import build_catalog
    import make_cogs
    import make_overview
    import make_thumbnail
    # Files whose bytes did not change take the new record id, with no request.
    files = {f["key"]: f for f in probe["files"]}
    for p in (STATE / "cogs").glob("*.json"):
        st = json.loads(p.read_text())
        f = files.get(st["key"])
        if f and f["md5"] == st["md5"] and st["record"] != probe["record"]:
            make_cogs.save(p, dict(st, record=probe["record"]))
    upload = None if args.keep else uploader(args.via_proxy)
    newest = {}
    for key in files:
        m = layers.parse(key)
        if m["collection"] not in newest or m["year"] > newest[m["collection"]]["year"]:
            newest[m["collection"]] = m
    for i, key in enumerate(summary["due"], 1):
        f = files[key]
        m = layers.parse(key)
        zenodo.download(probe["record"], f, SRC)
        make_cogs.save(STATE / "cogs" / f"{Path(key).stem}.json",
                       make_cogs.convert(probe["record"], f, SRC))
        if not args.keep:
            (SRC / key).unlink()
        out = DATA / m["dir"]
        if upload and newest[m["collection"]]["key"] != key:
            upload([out / "data.tif", out / "classes.tif"])
            shutil.rmtree(out)
        print(f"[{i}/{len(summary['due'])}] {key} synced", flush=True)
    # The newest year's class COG feeds the overview: it is uploaded with the
    # rest of the tree (tools/publish.py), after the overview is rendered.
    for coll, m in sorted(newest.items()):
        if m["key"] in summary["due"]:
            make_overview.render({**m, "state": json.loads(
                (STATE / "cogs" / f"{Path(m['key']).stem}.json").read_text())})
            make_thumbnail.render(DATA / coll / "overview.tif",
                                  ROOT / "catalog" / coll / "thumbnail.png")
    build_catalog.build(DATA, partial=True)
    summary["synced"] = summary["due"]
    write_summary(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
