# SESSIONS

## 2026-12-12 (later)

- Ben asked for the bugs to be fixed and a Kodi-installable release made.
- v1.1.3 fixes:
  - Live & Catch Up `int("")` crash.
  - `PlayNews` undefined `ilist`.
  - Unguarded request.
  - Unresolved playable items.
  - guisettings.xml font check replaced with JSON-RPC.
  - Empty number settings crashing at import.
  - Raw-string regexes.
  - Unclosed stream probes.
- Decided **not** to add `inputstream.adaptive` to `<requires>`. The code now uses it
  only when it is enabled and falls back to Kodi's own player otherwise. That keeps
  installs working on Linux without the IA package.
- Left the artwork alone: the unused `fanart.jpg` is a crop, not an upgrade.
- The validator no longer warns about IA when the code checks for it.
- README install steps now point at the release ZIP.
- Tested with a stub-Kodi harness: 14 checks pass, and upstream code fails them. Not
  tested on a real Kodi.
- Tagged and released `v1.1.3`.

## 2026-12-12

- Forked `usphil/plugin.video.nhkworld` to `zeroesandonesdev/plugin.video.nhkworld`. Ben
  has no push access upstream.
- Added `tools/build_zip.py`, `.github/workflows/build.yml` and `.gitignore` to produce an
  installable `plugin.video.nhkworld-<version>.zip` in `dist/`.
- Add-on code and assets are unchanged (upstream `9cd4b8d`, v1.1.2), per the brief to
  change runtime behaviour only if packaging required it. Nothing did.
- Local validation passed:
  - 13 entries: 10 files plus 3 directories.
  - Single top-level `plugin.video.nhkworld/`.
  - Rebuilds are byte-identical.
  - Negative tests (bad tag, broken XML, missing icon, syntax error, `xbmc.python 3.1.0`,
    junk files) each failed or were excluded as intended.
- Reviewed the code and listed the bugs in HANDOVER.md. None were fixed.
- CI runs on push and on a manual dispatch both passed.
- The CI artifact's SHA-256 matched a local build of the same commit, `d555bea7…`.
- Bumped the actions off the deprecated Node 20 versions.
- Left open:
  - Whether to declare `inputstream.adaptive`.
  - Whether to fix the listed bugs.
  - Not installed or tested in a real Kodi yet.
  - No release tag pushed yet.
