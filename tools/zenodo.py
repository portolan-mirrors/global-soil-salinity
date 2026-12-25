"""Polite access to the Zenodo record this mirror copies.

Zenodo throttles heavy readers (its API answers ``X-RateLimit-*`` and
``Retry-After``), and other mirrors read it from the same machine. Every
request here goes through one throttle: one request at a time, at least
``MIN_INTERVAL`` seconds apart. A 429 or 5xx waits for ``Retry-After`` (or
backs off) and retries. A 403 is a block: it stops the run, and nothing
retries it from anywhere else. Never add a thread pool.

    python tools/zenodo.py      # print the newest version and its files
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://zenodo.org/api/records"
# Every version of the record shares this concept id. Version 2.0 is
# 16430116 (2025-07-26).
CONCEPT = "15829524"
USER_AGENT = ("portolan-mirrors-global-soil-salinity/1.0 "
              "(+https://github.com/portolan-mirrors/global-soil-salinity)")
MIN_INTERVAL = 1.1
ATTEMPTS = 6
MAX_WAIT = 900   # seconds: a longer Retry-After ends the run instead
_last = 0.0


def _wait() -> None:
    global _last
    gap = time.monotonic() - _last
    if gap < MIN_INTERVAL:
        time.sleep(MIN_INTERVAL - gap)
    _last = time.monotonic()


def backoff(retry_after: str | None, attempt: int) -> float:
    """How long to wait before the next try. Never shorter than Retry-After
    asks; a wait longer than MAX_WAIT stops the run (the next scheduled run
    tries again) rather than retrying early."""
    if retry_after and retry_after.strip().isdigit():
        delay = float(retry_after)
        if delay > MAX_WAIT:
            raise SystemExit(f"Zenodo asks to wait {delay:.0f} s (Retry-After); stopping")
        return delay
    return 10 * 2 ** attempt


def request(url: str, headers: dict | None = None, timeout: float = 120):
    """urlopen through the throttle, honouring Retry-After on 429 and 5xx.
    A 403 (Zenodo's "unusual traffic" block) stops the run at once."""
    hdrs = {"User-Agent": USER_AGENT, **(headers or {})}
    for attempt in range(1, ATTEMPTS + 1):
        _wait()
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=hdrs),
                                          timeout=timeout)
        except urllib.error.HTTPError as exc:
            if exc.code == 403:
                raise SystemExit(f"{url}: HTTP 403 from Zenodo (blocked); stopping. Do not "
                                 "retry from another machine: wait, then run again.")
            if exc.code != 429 and exc.code < 500 or attempt == ATTEMPTS:
                raise
            time.sleep(backoff(exc.headers.get("Retry-After"), attempt))
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == ATTEMPTS:
                raise
            time.sleep(10 * 2 ** attempt)
    raise AssertionError("unreachable")


def get_json(url: str) -> dict:
    with request(url, headers={"Accept": "application/json"}) as resp:
        return json.load(resp)


def content_url(record: str, key: str) -> str:
    return f"{API}/{record}/files/{key}/content"


def latest() -> dict:
    """The newest published version of the concept record (one request)."""
    hits = get_json(f"{API}?q=conceptrecid:{CONCEPT}&all_versions=false&size=5")["hits"]["hits"]
    if len(hits) != 1:
        raise SystemExit(f"concept {CONCEPT}: expected one latest version, got {len(hits)}")
    return hits[0]


def describe(rec: dict) -> dict:
    """The facts the mirror keeps about a record version."""
    files = []
    for f in rec["files"]:
        algo, _, digest = f["checksum"].partition(":")
        if algo != "md5":
            raise SystemExit(f"{rec['id']}/{f['key']}: checksum {f['checksum']!r} is not md5")
        files.append({"key": f["key"], "size": f["size"], "md5": digest})
    m = rec["metadata"]
    return {
        "record": str(rec["id"]),
        "concept": str(rec["conceptrecid"]),
        "doi": rec["doi"],
        "title": m["title"],
        "version": m.get("version"),
        "license": m["license"]["id"],
        "publication_date": m["publication_date"],
        "updated": rec["updated"],
        "creators": [{k: c[k] for k in ("name", "affiliation", "orcid") if c.get(k)}
                     for c in m["creators"]],
        "keywords": m.get("keywords", []),
        "description": m.get("description", ""),
        "files": sorted(files, key=lambda f: f["key"]),
    }


def md5sum(path: Path) -> str:
    h = hashlib.md5()  # noqa: S324 - compared with Zenodo's md5, not a security use
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(record: str, f: dict, dest: Path) -> Path:
    """One file, whole, in one streamed GET, resumed with a Range request when
    a partial copy is there; the md5 must match Zenodo's. Returns the path."""
    out = dest / f["key"]
    if out.exists() and out.stat().st_size == f["size"] and md5sum(out) == f["md5"]:
        return out
    dest.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".part")
    for attempt in range(1, ATTEMPTS + 1):
        have = part.stat().st_size if part.exists() else 0
        headers = {"Range": f"bytes={have}-"} if have else {}
        try:
            with request(content_url(record, f["key"]), headers=headers, timeout=300) as resp:
                mode = "ab" if have and resp.status == 206 else "wb"
                with open(part, mode) as fh:
                    while chunk := resp.read(1 << 20):
                        fh.write(chunk)
        except urllib.error.URLError:
            raise              # request() already retried what it should; stop
        except OSError as exc:   # a broken body: resume from what arrived
            print(f"{f['key']}: {type(exc).__name__}: {exc}; resuming", file=sys.stderr)
            time.sleep(10 * 2 ** attempt)
            continue
        if part.stat().st_size == f["size"]:
            break
        print(f"{f['key']}: {part.stat().st_size} of {f['size']} bytes; resuming",
              file=sys.stderr)
    else:
        raise SystemExit(f"{f['key']}: incomplete after {ATTEMPTS} tries")
    got = md5sum(part)
    if got != f["md5"]:
        part.unlink()
        raise SystemExit(f"{f['key']}: md5 {got} is not Zenodo's {f['md5']}")
    os.replace(part, out)
    return out


def main() -> int:
    print(json.dumps(describe(latest()), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
