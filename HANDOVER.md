# HANDOVER — plugin.video.nhkworld (fork)

## What this is

A Kodi video add-on that plays NHK World live TV, catch-up, shows and news from NHK's
public APIs. It targets **Kodi 20 (Nexus) and Kodi 21 (Omega)**.

- This repo is a **fork** of the original add-on, `usphil/plugin.video.nhkworld`.
- `origin` is the fork, `zeroesandonesdev/plugin.video.nhkworld`.
- `upstream` is `usphil/plugin.video.nhkworld`. We have read access only.
- The fork exists to add **packaging and CI**. The add-on code itself is unchanged from
  upstream commit `9cd4b8d`.

## Current state

- Add-on version: **1.1.2** (from `addon.xml`).
- Packaging script and GitHub Actions workflow are in place and passing.
- CI uses the Node 24 action versions: checkout@v7, setup-python@v7, upload-artifact@v7
  and download-artifact@v8.
- CI builds are byte-identical to local builds of the same commit.
- No release tag has been pushed yet.

## Layout

| Path | What |
|---|---|
| `addon.xml` | Add-on manifest. The id and version here drive the ZIP name. |
| `default.py` | Entry point. It calls `resources/lib/plugin.py`. |
| `resources/lib/plugin.py` | All menus, API calls and playback. |
| `resources/lib/helper.py` | Base class with list-item helpers and view-mode focus. |
| `resources/lib/dict.py` | UI strings and language table. |
| `resources/settings.xml` | Settings, in the old (pre-Kodi 19) format, which Kodi 20 and 21 still accept. |
| `tools/build_zip.py` | Builds and validates the ZIP. Standard library only. |
| `.github/workflows/build.yml` | CI: builds the ZIP, uploads the artifact, and attaches it to a Release on tags. |

## Build / validate

```bash
python3 tools/build_zip.py              # validate, build dist/plugin.video.nhkworld-<version>.zip, validate the ZIP
python3 tools/build_zip.py --check      # validate sources only
python3 tools/build_zip.py --tag v1.1.2 # also require the tag to match addon.xml
python3 -m zipfile -l dist/*.zip        # list contents (no `unzip` on this WSL box)
```

The ZIP contains a single top-level folder, `plugin.video.nhkworld/`. Kodi requires the
folder name to equal the add-on id. GitHub's "Download ZIP" names it
`plugin.video.nhkworld-main`, which is why this fork exists.

The script takes its file list from `git ls-files`, so untracked junk can't leak into a
build. It excludes `.git*`, `.github`, `tools/`, `dist/`, `*.md`, caches, `*.pyc` and temp
files. ZIP entry timestamps come from the last commit time (or `SOURCE_DATE_EPOCH`), so
the same commit always gives a byte-identical ZIP.

The script **fails** on:
- invalid `addon.xml` or `resources/*.xml`
- a missing referenced file
- a Python syntax error
- `xbmc.python` outside 3.0.0–3.0.1 (Kodi 20 and 21 provide 3.0.1)
- a third-party import with no matching `script.module.*` requirement
- a bad ZIP structure
- a tag that doesn't match the version

It **warns** (and does not fail) on:
- unused images
- SyntaxWarnings
- `inputstream.adaptive` being used but not declared

## Releasing

On this fork, a push from a new account didn't trigger the workflow. The first run was
started by hand with `gh workflow run build.yml -R zeroesandonesdev/plugin.video.nhkworld`.

1. Bump `version` (and `<news>`) in `addon.xml`. Commit and push.
2. `git tag v<version> && git push origin v<version>`.
3. The workflow refuses the tag if it doesn't match `addon.xml`. Otherwise it creates the
   GitHub Release with the ZIP attached, or updates the ZIP if the release already exists.

## Known add-on problems (upstream code, deliberately not fixed)

The brief was to leave runtime behaviour alone unless packaging required a change. These
are candidates for fixes, or for pull requests to upstream:

1. **`inputstream.adaptive` is used but not declared in `addon.xml`.** Declaring it would
   block installs on Linux machines that don't have the package, so this was left as a
   decision for later.
2. **Likely Live & Catch Up error (`helper.py:115`).** The `custom_view_mode` default is
   `""`, so the code runs `int("")` and raises ValueError after the list is drawn.
3. **`plugin.py:915`.** `PlayNews` runs `return ilist`, but `ilist` is undefined. It only
   happens on the error path.
4. **`plugin.py:584`.** It reads `special://home/userdata/guisettings.xml` (should be
   `special://userdata/...`). `setting_font` is unbound if the font setting is absent.
5. **`plugin.py:20` and `:23`.** Invalid `'\['` escapes raise a SyntaxWarning on Python
   3.12 and later. They should be raw strings.
6. **Minor issues:**
   - `resources/fanart.jpg` (1280×720) is unused. `addon.xml` points at `fanart.png`
     (800×450).
   - `requests` calls with `stream=True` never close their responses.
   - Some variables are assigned but never used.
7. **README install steps (clone and copy) are wrong.** Users should install the release
   ZIP instead.
