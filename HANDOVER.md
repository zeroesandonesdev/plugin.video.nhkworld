# HANDOVER — plugin.video.nhkworld (fork)

## What this is

A Kodi video add-on that plays NHK World live TV, catch-up, shows and news from NHK's
public APIs. It targets **Kodi 20 (Nexus) and Kodi 21 (Omega)**.

- This repo is a **fork** of the original add-on, `usphil/plugin.video.nhkworld`.
- `origin` is the fork, `zeroesandonesdev/plugin.video.nhkworld`.
- `upstream` is `usphil/plugin.video.nhkworld`. We have read access only.
- The fork adds **packaging and CI**, plus the bug fixes in v1.1.3. Upstream base is
  commit `9cd4b8d` (v1.1.2).

## Current state

- Add-on version: **1.1.3** (from `addon.xml`).
- Released as GitHub Release `v1.1.3`, which has the installable ZIP attached.
- Packaging script and GitHub Actions workflow are in place and passing.
- CI uses the Node 24 action versions: checkout@v7, setup-python@v7, upload-artifact@v7
  and download-artifact@v8.
- CI builds are byte-identical to local builds of the same commit.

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

Every push to `main` builds the ZIP and uploads it as an artifact. To start a build by
hand, run `gh workflow run build.yml -R zeroesandonesdev/plugin.video.nhkworld`.

1. Bump `version` (and `<news>`) in `addon.xml`. Commit and push.
2. `git tag v<version> && git push origin v<version>`.
3. The workflow refuses the tag if it doesn't match `addon.xml`. Otherwise it creates the
   GitHub Release with the ZIP attached, or updates the ZIP if the release already exists.

## Fixes made in v1.1.3

These upstream bugs were found while packaging and fixed in v1.1.3:

1. **Playback without `inputstream.adaptive`.** Playback goes through
   `helper.myAddon.resolve()`. It sets `inputstream.adaptive` only when
   `System.AddonIsEnabled(inputstream.adaptive)` is true, and otherwise falls back to
   Kodi's own HLS player. `addon.xml` still doesn't require IA, deliberately, because a
   hard dependency would block installs on Linux machines without the package.
2. **Live & Catch Up focus (`helper.endDirectory`).** An empty or non-numeric
   `custom_view_mode` used to raise ValueError (`int("")`). Now only a positive number
   overrides the view.
3. **`PlayNews`.**
   - Removed the undefined `return ilist`.
   - Page fetch errors are caught.
   - An empty stream URL is caught.
   - Failures call `resolveFailed()`, which runs `setResolvedUrl(False)` and shows a
     notification, so Kodi doesn't sit on "Working…".
4. **`PlayEpisode`.** The "not yet available" and missing-URL cases also call
   `resolveFailed()`.
5. **CJK font check (`changeLanguageAndFont`).** It now reads `lookandfeel.font` over
   JSON-RPC instead of parsing `special://home/userdata/guisettings.xml`. The old code
   crashed with `setting_font` unbound when the font setting was absent.
6. **Empty `days_past` / `days_future` settings.** These used to crash at import. They
   now fall back to 3 and 1.
7. **Smaller fixes:**
   - Raw strings for the `\[` regexes.
   - Stream probes use `with requests.get(...)`, so connections close.
   - The query-string parser splits on the first `=` only.
8. **README.** Install steps now point at the release ZIP.

### How the fixes were tested

There's no Kodi on the dev box. The tests are a stub-module harness: fake `xbmc*` modules
and a fake `requests`. It is not in the repo; the last copy was in the session
scratchpad. Each fixed path was exercised, and the unmodified upstream code fails the
same harness. **Not yet tried in a real Kodi.**

### Still open

- `resources/fanart.jpg` is unused. It's a cropped logo, so it wasn't swapped in for
  `fanart.png`.
- Some variables are assigned but never used.
- `settings.xml` is in the old format.
- `addon.xml` text still points `<source>` at upstream.
