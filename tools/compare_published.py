"""Compare the publication with this checkout.

Default: every tracked, publishable file under catalog/ (``git ls-files``,
less the dotfiles tools/publish.py never uploads) must equal its published
copy. Used by the sync's verify job and the weekly docs check.

``--ahead``: fail only when the bucket describes Zenodo record versions this
checkout has no state for (a newer record, or a later edit of the same record). That happens when a sync published and its commit
job failed; publishing main then would roll the bucket back to the older
versions. publish.yml runs it before any upload.

    python tools/compare_published.py
    python tools/compare_published.py --ahead
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from build_catalog import PUBLIC  # noqa: E402


def fetch(url: str) -> bytes:
    return urllib.request.urlopen(url, timeout=60).read()


def tracked() -> list[str]:
    out = subprocess.run(["git", "ls-files", "catalog/"], cwd=ROOT, check=True,
                         capture_output=True, text=True).stdout.split()
    return [p for p in out if not any(part.startswith(".") for part in Path(p).parts)]


def ahead() -> int:
    try:
        root = json.loads(fetch(f"{PUBLIC}/catalog.json"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            print("nothing published yet")
            return 0
        raise
    published = root.get("gss:zenodo_record")
    up = json.loads((ROOT / "state" / "upstream.json").read_text())
    local = up["record"]
    if not published:
        print("the published root names no record")
        return 0
    # Zenodo numbers a new version above the old one: the bucket is ahead when
    # it names a higher record id than this checkout does. A metadata-only
    # edit keeps the id and moves Zenodo's "updated"; ISO 8601 times in one
    # zone (Zenodo writes +00:00) compare as strings.
    pub_updated = root.get("gss:zenodo_updated") or ""
    if int(published) > int(local) or (published == local and pub_updated > up["updated"]):
        print(f"the bucket is ahead of this checkout: record {published} updated "
              f"{pub_updated}, this checkout {local} updated {up['updated']}. A sync "
              "published and did not commit: rerun its commit job before publishing main.")
        return 1
    print(f"published record {published} matches this checkout")
    return 0


def same() -> int:
    files = tracked()
    if not files:
        sys.exit("git lists no file under catalog/")
    stale = []
    for path in files:
        rel = path.removeprefix("catalog/")
        try:
            published = fetch(f"{PUBLIC}/{rel}")
        except urllib.error.HTTPError as exc:
            stale.append(f"{rel}: HTTP {exc.code}")
            continue
        if published != (ROOT / path).read_bytes():
            stale.append(f"{rel}: the published copy differs from main")
    for line in stale:
        print(f"FAIL {line}")
    print(f"{len(files) - len(stale)}/{len(files)} published copies equal main")
    return 1 if stale else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ahead", action="store_true",
                    help="only check that the bucket describes no newer Zenodo version")
    args = ap.parse_args()
    return ahead() if args.ahead else same()


if __name__ == "__main__":
    raise SystemExit(main())
