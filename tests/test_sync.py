#!/usr/bin/env python3
"""The sync's change detection, and the Zenodo client's block handling, offline.

* plan(): an identical record with every file converted is no change; a
  metadata-only edit is a change with nothing due; a new version that keeps
  every md5 is a change with nothing due; a new or re-made file is due, and so
  is a file with no state (an interrupted run); a dropped file is listed; a
  file name the catalog cannot place stops the plan.
* zenodo.request(): a 403 stops the run at once (no retry, no other route); a
  long Retry-After stops it rather than retrying early.
"""
import copy
import io
import sys
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import sync  # noqa: E402
import zenodo  # noqa: E402

failures = []


def check(name, got, want):
    if got != want:
        failures.append(f"{name}: got {got!r}, want {want!r}")
    else:
        print(f"ok  {name}")


def rec(record, files, updated="2025-07-26T00:00:00+00:00"):
    return {"record": record, "concept": "15829524", "doi": f"10.5281/zenodo.{record}",
            "title": "t", "version": "2.0", "license": "cc-by-4.0",
            "publication_date": "2025-07-26", "updated": updated, "creators": [],
            "keywords": [], "description": "",
            "files": [{"key": k, "size": 1, "md5": m} for k, m in files]}


A, B = "ECe_2024.tif", "ESP_2024.tif"
state = rec("100", [(A, "a"), (B, "b")])
have = {A: "a", B: "b"}

p = sync.plan(copy.deepcopy(state), state, have)
check("no change", (p["changed"], p["due"], p["dropped"]), (False, [], []))

probe = dict(copy.deepcopy(state), updated="2026-01-01T00:00:00+00:00")
p = sync.plan(probe, state, have)
check("metadata edit", (p["changed"], p["due"], p["metadata_changed"]), (True, [], True))

probe = rec("300", [(A, "a"), (B, "b")])
p = sync.plan(probe, state, have)
check("new version, same bytes", (p["changed"], p["due"], p["record"]),
      (True, [], {"from": "100", "to": "300"}))

probe = rec("300", [(A, "a2"), ("ECe_2025.tif", "n")])
p = sync.plan(probe, state, have)
check("re-made and new files are due, newest first; dropped listed", (p["due"], p["dropped"]),
      (["ECe_2025.tif", A], [B]))

p = sync.plan(copy.deepcopy(state), state, {A: "a"})
check("a file with no state is due", (p["changed"], p["due"]), (True, [B]))

p = sync.plan(copy.deepcopy(state), state, have, pending=True)
check("an unfinished earlier run is a change", (p["changed"], p["due"]), (True, []))

p = sync.plan(copy.deepcopy(state), state, {A: "a", B: None})
check("a state from an older converter is due", p["due"], [B])

sys.path.insert(0, str(ROOT / "tools"))
import make_cogs  # noqa: E402

st = {"key": A, "md5": "a", "record": "100",
      "record_facts": make_cogs.record_facts(dict(state, creators=[{"name": "One"}]))}
edited = dict(copy.deepcopy(state), title="new title", creators=[{"name": "One"}])
moved = make_cogs.retarget(st, edited)
check("an in-place title edit reaches the state",
      (moved or {}).get("record_facts", {}).get("title"), "new title")
check("a retargeted state is not retargeted again", make_cogs.retarget(moved, edited), None)
newer = rec("300", [(A, "a2")])
check("bytes of an older record keep their facts", make_cogs.retarget(st, newer), None)
moved = make_cogs.retarget(st, dict(rec("300", [(A, "a")]), creators=[{"name": "Two"}]))
check("same bytes in a new version take its creators",
      moved["record_facts"]["creators"], [{"name": "Two"}])

p = sync.plan(copy.deepcopy(state), state, have, facts=[A])
check("out-of-date record facts are a change with nothing due", (p["changed"], p["due"]),
      (True, []))

try:
    sync.plan(rec("300", [("SAR_2024.tif", "x")]), state, have)
    failures.append("an unknown file name did not stop the plan")
except SystemExit:
    print("ok  an unknown file name stops the plan")


class Opener:
    def __init__(self, code, retry_after=None):
        self.code, self.retry_after, self.calls = code, retry_after, 0

    def __call__(self, req, timeout=None):
        self.calls += 1
        hdrs = {"Retry-After": self.retry_after} if self.retry_after else {}
        raise urllib.error.HTTPError(req.full_url, self.code, "x", hdrs, io.BytesIO())


real = zenodo.urllib.request.urlopen
zenodo.time.sleep = lambda *_: None
zenodo.MIN_INTERVAL = 0
for code, ra, name in ((403, None, "a 403 stops at once"),
                       (429, "3600", "a long Retry-After stops")):
    op = Opener(code, ra)
    zenodo.urllib.request.urlopen = op
    try:
        zenodo.request("https://zenodo.org/api/records/1")
        failures.append(f"{name}: no stop")
    except SystemExit:
        check(name, op.calls, 1)
zenodo.urllib.request.urlopen = real

if failures:
    print("\n".join(f"FAIL {f}" for f in failures))
    sys.exit(1)
print("sync planning ok")
