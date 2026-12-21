# Testing Hitchcock Harness

The checks are the unit scripts in `scripts/*-test.ts`. Each runs in its own process with `npx tsx`, needs no server
and no browser, works in a temp folder of its own and exits 1 when a check fails. `tests/run.mjs` runs them.

## Which command

| when | command | about |
|---|---|---|
| after a change, before you say it works | `npm run test:changed` | seconds to 2 min |
| a broad change | `npm run test:quick` | about 10 s |
| one or a few checks you named | `node tests/run.mjs render refs` | as long as they take |
| before a release | `npm run test:slow` | 1 to 2 min |

Run each once. Run it again only after a fix.

## What they do

- **`test:quick`** runs the fast checks (`tier: 'quick'` in `tests/map.mjs`, a few seconds each at most).
- **`test:changed`** compares your branch with `main` (committed, staged, not staged and new files) and runs every check
  whose row in `tests/map.mjs` covers a changed file, and every check you changed. When nothing matches, it runs the
  quick tier. `-- --base HEAD` tests only what is not committed yet.
- **`test:slow`** runs every check, with the slow ones: `render-test` (makes real renders with ffmpeg, about a minute),
  `files-test`, `ondemand-test`, `alma-drop-test`, the film watch checks `state-kept-test` and `watch-guard-test`, the
  ffmpeg checks `cancel-render-test`, `cleaned-dialogue-test`, `fadefrom-test`, `frame-render-test`, `realres-test`
  and `render-term-test`, the keeper's `keeper-test` (a stand-in for the claude CLI, web servers on 127.0.0.1:8991
  and 8992, or the two ports in `KEEPER_TEST_PORTS`; it also makes a production build in `.next`) and `keeper-ctl-test`,
  the cuts inside a take (`take-cut-test` and `take-cut-recut-test`, on takes drawn with ffmpeg), the phone's cut
  stream (`cut-stream-test`), `cut-check-test`, `render-wait-test`, `fullsize-live-test`, `optional-folders-test`, the
  Mac's job runner on stand-ins (`blender-runner-test`), and the checks of Alma's start: `alma-start-test`,
  `flow-card-test` (the flow's card, read from `studio/flow`) and `chest-test`.

The checks run four at a time, the longest first, each with `HARNESS_ALMA_DRYRUN=1`, so none reaches a real Alma.
`--plan` says what would run and runs nothing. The log goes to a folder under the system's temp folder (`TEST_OUT` to
choose); the last line names it.

`render-test` needs ffmpeg and the studio's Python: `studio/.venv` (made by `setup.sh`), or `HARNESS_PYTHON`. The
ffmpeg checks take ffmpeg from the PATH, or from `HARNESS_FFMPEG`.

## When you add or change a check

- Give it a row in `tests/map.mjs`: its tier, the source files it checks (`covers`, as globs) and its time in seconds.
- A check needs no arguments, makes its own temp folder (`mkdtemp`) and deletes it, and sets `HARNESS_ALMA_DRYRUN=1`
  itself if it loads anything that can send to Alma.

## Not checks

These are hand tools, and no tier runs them:

- `npm run smoke:thread` sends a real message to Alma.
- `npm run films:check` reads the films in the studio.
- `node scripts/switch-timing.mjs <address> <filmA,filmB,filmC,filmD> <threadFilm> <warmFilm>` times switching
  between films on a running app (GET requests only).
- `scripts/cut-stream-measure.ts`, `scripts/cut-stream-avplayer.swift` and `scripts/word-subs-render-check.ts` time or
  look at the phone's cut stream and word-by-word subtitles by hand.
- `scripts/story-waits-films.ts`, `scripts/release-waits-films.ts` and `scripts/quiet-turns-calibrate.ts` read the
  films in the studio or a running app.
- `scripts/live-scripts-test.sh <build id>` checks the built app's scripts against a build made by
  `scripts/build-live.sh`, on a side port (docs/built-app.md).
