# SESSIONS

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
- First CI run passed (started by hand, because the push didn't trigger it on the new
  fork).
- The CI artifact's SHA-256 matched a local build of the same commit, `d555bea7…`.
- Bumped the actions off the deprecated Node 20 versions.
- Left open:
  - Whether to declare `inputstream.adaptive`.
  - Whether to fix the listed bugs.
  - Not installed or tested in a real Kodi yet.
  - No release tag pushed yet.
