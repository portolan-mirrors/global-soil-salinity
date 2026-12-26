<!-- ops-sync:begin — synced from portolan-sdi/portolan-ops. Edit there, not here. -->
# Portolan agent norms

All agents MUST read this document before starting work, with no exceptions, ever. (Claude Code does not read `AGENTS.md` but imports this file via a one-line `CLAUDE.md`.) Most of this content is synced downstream from `portolan-ops`. Put repo-specific instructions in `AGENTS.md`, never in `CLAUDE.md`, which the sync overwrites.

## Ground rules

Before you start work, read [norms/repos.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/repos.md). Also read each norm the task touches: [norms/ci.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/ci.md) for a workflow or CI change, [norms/prose.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/prose.md) for prose you publish, and [norms/docs.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/docs.md) for docs. The [policies](https://github.com/portolan-sdi/portolan-ops/blob/main/policies/) cover contribution, conduct, AI use, and security. Read the policy a task touches. Report a vulnerability as [SECURITY.md](https://github.com/portolan-sdi/portolan-ops/blob/main/policies/SECURITY.md) says.

The [portolan-spec](https://github.com/portolan-sdi/portolan-spec) repo is the absolute ground truth for the Portolan spec. All other tools are downstream of it.

Before documenting any command, flag, or API, verify that it exists.

Use conventional commits always.

All tickets and PRs MUST follow the [templates](https://github.com/portolan-sdi/portolan-ops/blob/main/templates/).

GitHub applies issue forms only in the web UI. With `gh issue create`, write each form field as a `### <field label>` heading, in the form's order. Include each field the selected form requires. When the form has a Priority field, give one of `P0` to `P3` from the [priority rubric](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/repos.md#priority). Pass the form's type label with `--label`, and pass the body with `--body-file`.

## Org-wide facts

The canonical homepage is <https://www.portolan-sdi.org/>.

Community discussion happens in the [Portolan Google Group](https://groups.google.com/g/portolan) and the [Portolan channel](https://cloudnativegeo.slack.com/archives/C0A1JBH9529) in Cloud-Native Geo Slack. Planning happens in [org-level GitHub projects](https://github.com/orgs/portolan-sdi/projects/1).

Files between `ops-sync` markers are synced from [portolan-ops](https://github.com/portolan-sdi/portolan-ops). They are overwritten on every sync run. To change one, edit it in portolan-ops.

One canonical home per fact. If a value like a color, URL, or policy line exists in portolan-ops, link to it rather than copying it.
<!-- ops-sync:end -->

# Global soil salinity and sodicity 1980-2024: git-backed Portolan mirror

The tools and the tracked metadata of a Portolan catalog of Tiantian Wang's
yearly 1 km global maps of soil salinity (ECe, dS/m) and sodicity (ESP, %),
1980-2024, from [Zenodo record 16430116](https://zenodo.org/records/16430116)
(version 2.0, CC BY 4.0). Published to Source Cooperative at
`s3://portolan-mirrors/global-soil-salinity` and served at
<https://data.source.coop/portolan-mirrors/global-soil-salinity/catalog.json>.
Tracking issue: [portolan-data#68](https://github.com/portolan-sdi/portolan-data/issues/68).
Contact: nissim@radiant.earth.

Zenodo's 90 GeoTIFFs (38.4 GB) are striped (one-row LZW strips, no
overviews), not COGs, so the bucket hosts lossless COG copies (same uint32
values, scale 0.001, nodata 4294967295) and a uint8 class COG per year that
the data browser draws. The items link Zenodo's originals as `source` assets.

### Be gentle with Zenodo

Every request to Zenodo goes through `tools/zenodo.py`: one at a time, at
least 1.1 s apart, honouring `Retry-After`; a 403 stops the run. Never add a
thread pool or a second reader, and never route around a 429 or a block (for
example, when Zenodo blocks this VM, by pushing so that CI downloads from
GitHub's machines instead). Other mirrors read
Zenodo from the same VM.

### Edit the generator, not its output

`tools/build_catalog.py` writes every STAC object, the styles and the
`items.parquet` files under `catalog/` from `state/`; `tools/docs.py` writes
every README.md and AGENTS.md; `tools/layers.py` holds the file-name rules,
the scale, the nodata and the class tables. `tools/make_thumbnail.py`
renders the thumbnails and `tools/icon.py` the icon. Nothing under `catalog/`
is hand-written: edit the generator, run it, and commit its output.
`tests/test_generated.py` fails when a rebuild would change a tracked file.

### State

* `state/upstream.json`: the newest version of the record, with each file's
  size and md5 (`tools/zenodo.py`).
* `state/cogs/<VAR>_<YEAR>.json`: per file, the grid, the digests of its two
  COGs, and exact statistics and class counts over every valid pixel
  (`tools/make_cogs.py`).
* `state/web/<item>.json`: for the years the styles draw, the source digest,
  grid, statistics and digests of the Web Mercator display COGs
  (`tools/make_web_cogs.py`; maplibre-cog-protocol reads only EPSG:3857).
* `state/overviews/<collection>.json`: the collection overview's digests
  (`tools/make_overview.py`).
* `state/doc_outputs.json`: what the documented recipes printed against the
  publication (`tools/doc_outputs.py`).

Never hand-edit them. A clone with no data rebuilds every metadata file from
them.

### Rebuild from nothing

About 38 GB downloaded (2 to 4 MB/s from Zenodo: 3 to 6 hours) and 40 GB
written. On the build VM `work/` is a symlink into `/scratch`.

```bash
uv venv --system-site-packages --python /usr/bin/python3 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python tools/zenodo.py > state/upstream.json
.venv/bin/python tools/make_cogs.py --download   # one file at a time
.venv/bin/python tools/make_web_cogs.py
.venv/bin/python tools/make_overview.py
.venv/bin/python tools/make_thumbnail.py
.venv/bin/python tools/icon.py
.venv/bin/python tools/build_catalog.py --data work/data
```

### Publishing

CI publishes: `.github/workflows/sync.yml` (weekly) and
`.github/workflows/publish.yml` (every push to main, while that commit is the
tip), both with the org's OIDC role. By hand from the VM, through the
`source-coop-proxy` AWS profile (`credential_process = source-coop creds`; do
not export credentials into the shell):

```bash
.venv/bin/python tools/build_catalog.py --data work/data
env -u AWS_PROFILE .venv/bin/python tools/publish.py --via-proxy --confirm
```

`publish.py` runs `tools/preflight.py` first, uploads only changed files (the
COGs and overviews, leaf metadata, indexes, then the root catalog) and never
deletes. After a publish that changed the data, run `tools/doc_outputs.py`,
rebuild, and publish again so the quoted recipe outputs match. This
repository does not use `portolan push`.

### Sync

`tools/sync.py --dry-run` prints what changed on Zenodo. When the sync issue
opens, read the failed run's log: a Zenodo 429 or 5xx after the retries is
retried by the next run; a 403 is a block, so wait for the next run and do
not rerun it from elsewhere; an unknown file name stops the run on purpose
and needs a person to extend `tools/layers.py`. A run converts at most eight
files (`tools/sync.py --limit`) and the workflow dispatches the next run
while files remain due, so a new version that changes all 90 files takes
about twelve runs. From the VM, `tools/sync.py --limit 0` converts every due
file in one go; publish with `tools/publish.py --via-proxy --confirm`
afterwards.

### Validation

`CI_LIGHT=1 python3 tests/run_all.py` after a build (without CI_LIGHT the
link check needs every COG locally, after `build_catalog.py --data
work/data`). `tests/test_doc_queries.py` runs the documented queries against
the publication (`DOCS_BASE=catalog` for the local item indexes). rashid's
data scope reads every COG: use `--no-data` for a quick check.
