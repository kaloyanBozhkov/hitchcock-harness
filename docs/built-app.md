# The built app: `next build` + `next start`, swapped in after an update

**Optional.** The documented way to run Hitchcock Harness is `npm run dev` (README). Nothing here runs unless you run
these scripts yourself; nothing in the app calls them, and there is no launchd job, login item or keep-alive service.

`npm run dev` compiles each page on first use and reloads on every change. If you keep the app running all day, you
can run it as a compiled build instead: faster pages, and an update swapped in with the port down for about half a
second. Each build goes into its own folder, is checked on a side port, and is then swapped in. Alma is not touched by
a swap when the keeper is on (docs/keeper.md, `HARNESS_KEEPER=1`); with the keeper off, a swap ends every in-process
Alma (the next message resumes her session), so turn the keeper on first.

Needs: macOS (the scripts use `lsof`, `ps -o lstart`, BSD `stat` and the user's temp folder), bash, `curl`, `perl`,
and `node` on the `PATH` (or `HARNESS_NODE_BIN` set to the folder that holds it). Run them from the harness folder.

## The scripts (all in `scripts/`)

| Script | What it does |
|---|---|
| `build-live.sh` | Builds the folder's code (HEAD plus any uncommitted changes, which it reports) into `.next/builds/<commit>-<time>/`, and bundles the keeper into that folder (`keeper/keeper.cjs`). It deletes the build's own cache (`cache/`, which only a later build of the same folder could use), then smoke-checks the build on a side port (8982, or `SMOKE_PORT`) with a temporary data folder and a dry-run keeper made from that bundle: GET `/`, the first film the app lists, its Edit page, its state, `/settings` and `/api/keeper`. It stops that server and keeper by their pids, marks the build `READY` and writes its id to `.next/builds/current`. It keeps the 3 newest ready builds (`KEEP_BUILDS`) plus any build a running server uses, and deletes the rest. Prints the build id on its last line. Your running app is never touched. |
| `start-live.sh <port> [build]` | Starts `next start -H 127.0.0.1 -p <port>` on a ready build. The port is always given: use the one your dev server used (8800 unless you changed it), so your bookmarks and `$HARNESS_URL` stay right. With no build named it starts the build that port ran last, if its pid file is still there (after a crash or a restart) and that build is still ready; otherwise the one in `current`. It runs from the harness folder with a clean environment (only `HOME`, `USER`, `SHELL`, `LANG`, `TMPDIR` and a plain `PATH`; the app reads its own settings from `.env.local`), plus `HARNESS_DIST` and `HARNESS_KEEPER_BUNDLE`, in its own session so it outlives the shell. Output goes to `~/Library/Logs/hitchcock-harness/live-<port>.log` (`HARNESS_LOG_DIR` for another folder); the pid file is `.next/builds/run-<port>.pid` (pid, start time, port, build). It refuses if anything already listens on the port, and waits for GET `/` to answer 200 (60 s). A start that fails leaves no pid file naming its own dead pid. |
| `swap-live.sh <port> [build]` | The update step. (1) `build-live.sh`, unless a build id is given. (2) Proves the running server from its pid file: alive, same start time, a next server whose working folder is this one, listening on the port. Then TERM. (3) As soon as the old server lets go of the port, starts the new build with `start-live.sh`. (4) Gives the old pid 5 s to finish its last requests, then KILLs that same pid: Next keeps a TERMed server alive while any page's event stream stays open, and the KILL cuts those streams so the pages reconnect to the new server. (5) If the new build does not answer within 60 s, it stops the new build and starts the previous one again, and says so loudly. A probe GETs `/` every 100 ms and prints the longest gap. It refuses to touch a port served by anything without a matching pid file, such as `npm run dev`. It refuses while the running server renders, or does not say, before the build and again just before the stop (Renders, below); `FORCE=1` cuts the render anyway. `RESTART=1` restarts on the same build. After a good swap it says whether the new web app reaches the keeper. |
| `stop-live.sh <port>` | Stops the built app on a port, proven the same way: TERM, wait until the port is free, 5 s to drain, then KILL that same pid. It refuses while the server renders, or does not say, unless `FORCE=1`, and checks afterwards that no ffmpeg of that server is left. The keeper and its Almas are not touched. |

**What they may stop.** Nothing is stopped by name or pattern. Every pid they signal is one a script recorded in a pid
file when it started it, and is checked again against its start time, its command, its working folder and (for the
web app) its port; a stop or swap proves it once more just before the signal, because the render ask before it can
take up to 20 s (`reprove_web_pid` in `live-lib.sh`). The smoke check's keeper is proven by
`hitchcock-harness-keeper <its temp folder> dryrun` on its command line. A render's ffmpeg is ended only by the pid
recorded as a child of that proven server.

- **One at a time per port.** `start-live.sh`, `stop-live.sh` and `swap-live.sh` take a lock for their port
  (`.next/builds/.port-<port>.lock`, holding the script's pid) for their whole run; a second one on the same port
  refuses. The `start-live.sh` a swap runs uses the swap's lock. A lock whose pid is gone is taken over.
  `build-live.sh` has its own lock: one build at a time.
- **Locale.** `ps` prints start times in the shell's locale. The scripts read them with `LC_ALL=C` whatever shell runs
  them, and a pid file written in the en_GB form is accepted too.
- **Renders.** A render runs inside the web server: its queue is in the server's memory and its ffmpeg are the
  server's children, so stopping the server loses the render (the Edit page then shows none). `swap-live.sh` and
  `stop-live.sh` first ask the running app `GET /api/renders` (read-only: `{busy, pid, running, waiting, said}`) and
  look for a scratch folder of that server's pid in `harness/render-tmp/`. If a render is queued or running they stop
  and say which. Wait for it to end (the Edit page shows it), or run again with `FORCE=1` to cut it.
  - **No answer is not "no render".** If `GET /api/renders` does not answer in 5 s it is asked once more for 15 s; if
    it still does not answer (or answers with an error) the scripts refuse, unless `FORCE=1`.
  - **What `FORCE=1` does.** On TERM the web app stops its render itself: the queue starts nothing more, a render
    asked in those seconds is refused ("The app is restarting; ask for the render again in a moment"), and the running
    render's ffmpeg and caption step get TERM (then KILL after 2 s). If the server is KILLed before they have ended,
    the script ends them by the pids it noted as the server's children (same start time, still ffmpeg, parent still
    the server or launchd), then deletes that pid's render scratch folders (partial files, which can be large).
  - **A render's file is whole or not there.** A finished render is copied into `cut/renders/` under a hidden name
    (`.<name>.harness-partial-<pid>`) and linked into place in one step, so a copy cut halfway never sits under the
    master's name.
  - Other short jobs the server runs (a pick's `pick.py`, a frame grab) are not stopped; if the server is KILLed while
    one runs, it finishes by itself and the web app never records what it did.
- **Logs.** `start-live.sh` (and so every swap) caps `live-<port>.log` and the keeper's log when it starts a server:
  above 20 MB (`LOG_MAX_MB`) a log is copied to `<name>.prev.log` and emptied in place. Nothing caps a log between
  starts.

## What the code does differently for a build

- `next.config.ts`: `distDir` comes from `HARNESS_DIST` (`.next` when unset: `npm run dev`, `npm run build` and the
  tests are unchanged); `typescript.tsconfigPath` comes from `HARNESS_TSCONFIG`, so `build-live.sh` type-checks
  against a throwaway copy (`tsconfig.build-live.json`, ignored by git) and `tsconfig.json` never changes under a
  running dev server. A plain `next build` (no `HARNESS_DIST`) is refused in a folder that has
  `.next/builds/current`, because it would empty `.next` and delete the build the running server reads. The data and
  tool folders (`harness/`, `studio/`, `docs/`, `scripts/`, `recipes/`…) are left out of the build's file traces; the
  app reads them from the working folder at run time.
- `src/server/keeper/client.ts`: when the web app starts a keeper it uses `HARNESS_KEEPER_BUNDLE` (the bundle made
  with the build) instead of bundling the keeper from the source on disk. Unset (dev), nothing changes.
- `src/server/edit/render.ts`: on SIGTERM the render queue starts nothing more and the running render's children are
  stopped (only when the process already handles SIGTERM, so it never keeps a process alive).
- `src/server/config.ts`: `HARNESS_DIR` moves the web app's data folder too, so the smoke server writes nothing into
  `harness/`.

## Switching from `npm run dev` to the built app

1. Turn the keeper on first (docs/keeper.md), so Alma is not cut by later swaps.
2. `scripts/build-live.sh`. Your dev server keeps serving; the build takes under a minute and prints its id.
3. Stop the dev server the way you started it (Ctrl-C in its terminal), and check the port is free:
   `lsof -nP -iTCP:<port> -sTCP:LISTEN` prints nothing.
4. `scripts/start-live.sh <port>`. It prints `built app <id> up on 127.0.0.1:<port> … pid N`.
5. Check: a film page opens; `curl -s http://127.0.0.1:<port>/api/keeper` shows `"on": true` and `"clients": 1`;
   `.next/builds/run-<port>.pid` exists.

Messages sent while the port is down show "Not sent · tap to retry"; the retry carries the same key, so it is never
doubled.

## After each update

```
git pull && scripts/swap-live.sh <port>
```
The build happens while the old server serves; the port is then down for about half a second. If the build or its
smoke check fails, nothing is swapped. If a render is running, nothing is swapped and the script says which; once it
is done run `scripts/swap-live.sh <port> <the build id it printed>`, or cut it with `FORCE=1`. If the new build does
not start, the previous one is started again and the script says `PORT <port> IS BACK ON THE PREVIOUS BUILD …`.

If the update changed the keeper or Alma's process code (`src/server/keeper/`, `src/server/claude/`), the keeper still
runs its old bundle: run `npx tsx scripts/keeper-ctl.ts restart-when-idle`. It exits once every Alma is idle, and the
next request starts a new one from the running build's bundle. If the update raised the keeper's `PROTOCOL`, do this
before the swap: a web app of another protocol cannot talk to the old keeper ("wrong keeper").

A swap while Alma is mid-reply is safe with the keeper on: her `claude` process is the keeper's child, not the web
app's. The page's thread stream reconnects and gets exactly what it missed.

## Going back to `npm run dev`

`scripts/stop-live.sh <port>`, then start the dev server as usual (`npm run dev`). The keeper stays and the dev app
reconnects to it. If `stop-live.sh` refuses (a render is running), wait or use `FORCE=1`.

## What needs a swap, what is read live

- **Needs a swap:** any code (`src/`, `next.config.ts`, `package.json` dependencies), and the values Next loads from
  `.env.local` once at start (`HARNESS_TAILNET_USERS`, `HARNESS_TUNNEL_TOKEN`, `HARNESS_OTHER_REPOS`,
  `HARNESS_FINAL_CUTS`, `HARNESS_LIBRARY`, `HARNESS_KEEPER`): `RESTART=1 scripts/swap-live.sh <port> "$(cat
  .next/builds/current)"`. The dev server reloaded `.env.local` by itself; `next start` does not.
- **Needs a swap and then a keeper restart:** `HARNESS_CLAUDE_BIN` and `HARNESS_FILM_REPO`. The keeper keeps the
  environment it started with, and these two are part of its identity: after the swap the new web app is refused by
  the old keeper ("wrong keeper"), and the swap says so. Then `npx tsx scripts/keeper-ctl.ts restart-when-idle`
  (keeper-ctl speaks to the old keeper with its own values).
- **Read live (no swap):** `recipes/*.md` (Alma reads them herself), the studio's tools (run fresh for each job),
  `harness/` and the film folders, and what the code reads from `.env.local` each time (the reserve key,
  `HARNESS_CLAUDE_ACCOUNTS`).

## What behaves differently in production

- **Sample data is for `npm run dev` only.** `NODE_ENV` is `production` in a build, which turns off the sample-data
  hooks and the Edit page's test globals. Run `MOCK=boards` with `npm run dev`.
- **Environment.** Everything but `NODE_ENV` is still read from `process.env` when the code runs; no `NEXT_PUBLIC_*`
  is used.
- **Shutdown.** `next start` waits on TERM for every open request, so a page's stream keeps a TERMed server alive; the
  scripts wait until the port is free, drain 5 s and KILL that same pid.
- **Memory.** Next's own memory restart is dev-only, so `next start` is never restarted by itself. Watch it now and
  then: `ps -o rss= -p $(sed -n 's/^pid=//p' .next/builds/run-<port>.pid)`.
- **Keeper socket path.** A unix socket path is limited to about 104 bytes, so a test `HARNESS_DIR` must be short.

## Risks

- `rm -rf .next` deletes the running build (pages then fail as they load) and every older one. A plain `next build`
  is refused in such a folder.
- After a swap, an open page keeps its old client code until it navigates; if a piece it needs is gone, Next falls
  back to a full page load.
- `.next/builds/current` is the newest ready build, not necessarily the one running: `.next/builds/run-<port>.pid`
  (`build=`) says what runs.
- Nothing watches the app. If it crashes, the page is simply dead until you start it again (next section).
- A build and its smoke server use about 1 GB more memory while they run; a kept build is about 45 MB on disk.

## After a crash or a restart of the Mac

Nothing starts the app by itself.

- **The web app crashed.** The keeper and Alma are separate processes and keep running. `.next/builds/run-<port>.pid`
  is still there, but its pid is gone.
- **The Mac restarted, or you logged out.** Nothing runs: no web app, no keeper, no Alma. A reply under way was cut;
  the first message after the start says so on the thread.

In both cases one command brings it back:
```
scripts/start-live.sh <port>
```
It starts the build that ran last (from the pid file), or `current`. The first request starts the keeper if none is
running. If it says the port is already served, look at what it names before doing anything. To see why it stopped,
read the end of `~/Library/Logs/hitchcock-harness/live-<port>.log`.

## The scripts' own test

`scripts/live-scripts-test.sh <build id>` runs the start, stop and swap scripts against a ready build on a side port
(8981, or `LIVE_TEST_PORT`; never 8800), with its own short data folder, an empty film repo and a dry-run keeper: the
locale, two starts or two swaps at once, a swap or a stop refused while rendering and `FORCE=1` cutting a real render
of a synthetic film, an orphaned ffmpeg ended by its exact pid, the re-proof before a signal, and the log cap. Every
server and keeper it starts is stopped by its exact pid. It needs ffmpeg on the `PATH` (or `HARNESS_FFMPEG`) and
`/usr/bin/python3`.
