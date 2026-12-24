# The keeper: Almas that outlive the web app

By default the web server owns every Alma (`src/server/claude/process.ts`): her `claude -p` child is a child of the
Next.js process, and a restart of the web app cuts a running turn. The keeper is a small plain Node process that owns
the Almas instead, so the web app can be restarted (or run as a built app and swapped, docs/built-app.md) without
touching them.

**Optional, and off unless you turn it on.** Switch: `HARNESS_KEEPER=1` in `.env.local`, read once when the web app
starts. Unset (the default), everything runs exactly as before, in process: no keeper process is started, and no
socket, lock file or bundle is made. Under `MOCK=…` there is no keeper at all: the sample thread routes never reach an
`AlmaSession`. macOS (or another unix) only: it speaks over a unix socket.

**Where it stands.** The keeper itself is done and tested (`scripts/keeper-test.ts`, below): sends, keys, restarts of
the web app and of the keeper, crashes, account moves and going back all work with a stand-in for the claude CLI.
Not done yet:
- Nothing on the pages shows the keeper. A thread's info carries `keeper: "reconnecting"` while the web app has lost
  it, but no page draws it yet (see "Where it logs, and what the app shows").
- Turning it on or off ends the idle Almas once (the next message resumes each session), so do it when every Alma is
  idle.
- Treat it as an advanced setting.

## Process model

```
browser ──HTTP/SSE──▶ web app (next dev / next start) ──unix socket, NDJSON──▶ keeper ──stdin/stdout──▶ claude -p (one per film)
```

- **The keeper** (`src/server/keeper/main.ts`) runs the same `AlmaSession` code (`process.ts`, `procs.ts`,
  `accounts.ts`, `stream.ts`, `tasks.ts`, `quietTurns.ts`, `transcript.ts`…): nothing is forked or copied. It owns
  the children, their pipes, the pump, the idle close, the account moves and fallback, the sub-agent cards, the quiet
  turn hiding, the one-Alma-per-film check and the orphan sweep at its start. Each film's live event buffer (the same
  3000-event buffer an in-process `AlmaSession` keeps, with the same emission numbers) lives here.
- **The web app** keeps everything that reads film folders: the transcript reader for history, the notify hub
  (turn, task and "Waiting for you" notices, the working orbs), film state, every page and route. It holds a mirror
  of each film's session (`RemoteAlma`, `src/server/keeper/client.ts`): the keeper's buffer with the keeper's own
  emission numbers, the `ThreadInfo`, and `busy` / `midTurn` / session id. Everything that read an `AlmaSession`
  synchronously reads the mirror; everything that changed one is a call to the keeper.
- The code the web app uses is chosen in one place, `src/server/claude/almas.ts` (`alma(film)`, `almaList()`,
  `taskOwner(id)`, `reserveChangedAll()`, `startAlmaLayer()`). With the switch off those return the in-process
  `AlmaSession`s themselves.

## The connection

- A unix domain socket in the harness data folder: `<HARNESS_DIR>/keeper.sock`, or `keeper-dryrun.sock` when
  `HARNESS_ALMA_DRYRUN=1`. Mode 600. Nothing on a TCP port.
- Beside it `keeper.json` (or `keeper-dryrun.json`), mode 600: the keeper's pid, its `ps` start time, its boot id and
  a random token. The first line on a connection must carry the token.
- The hello also carries the client's harness folder, film repo, claude binary and dry-run flag. A keeper whose own
  values differ answers "wrong keeper" and closes; the client never talks to it and never starts a second one on the
  same socket. So a builder's sample server (its own data folder, dry run) can never reach the real keeper.
- Newline-delimited JSON. Client → keeper: `hello`, `sub` (every film), `call {id, op, film, args}`. Keeper →
  client: `hello`, `snap` (a film's whole state), `ev` (one thread event with its emission number), `info`, `st`
  (busy, midTurn, alive, session id), `res {id, ok, value | error, code}`.
- Ops: `open`, `send`, `interrupt`, `setModel`, `stopTask`, `messageTask`, `tellNext`, `hide`, `learnEnded`, `findTaskOwner`,
  `reserveChanged`, `status`, `restartWhenIdle`. `open` with `fresh` (a page that opens) also answers the thread's info, read again.
- A client that falls far behind (64 MB unread on its socket) is cut off; it reconnects and gets fresh snapshots.

## Start, lock and adoption

- With the switch on, the web app connects at start (instrumentation) and on any use. When nothing listens on the
  socket (no file, or connection refused) it starts a keeper: the keeper's code is bundled with the repo's esbuild into
  `<HARNESS_DIR>/keeper/keeper.cjs` (so the keeper runs one frozen copy of the code, plain `node`, no tsx), then
  spawned detached (its own session and process group), cwd = the harness folder's repo, stdio to
  `~/Library/Logs/hitchcock-harness/keeper.log` (`HARNESS_KEEPER_LOG` overrides; a dry run logs inside its own data
  folder), environment = the web app's
  without the server secrets (`childEnv`), `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` and `NODE_OPTIONS`.
  Alma's own environment is then built from that exactly as in process (`almaEnv`, `accountEnv`).
- The keeper keeps that environment until it exits. A web app restart or a swap does not change it. So a value Next
  loaded from `.env.local` into the web app at the time (`HARNESS_CLAUDE_BIN`, `HARNESS_FILM_REPO`, `HARNESS_KEEPER`,
  and `NODE_ENV` for a keeper started by `next dev`, which sets it to `development`) stays as it was in the keeper and
  in every Alma it starts, until the keeper restarts (`keeper-ctl.ts restart-when-idle`). `HARNESS_CLAUDE_BIN` and
  `HARNESS_FILM_REPO` are also part of the keeper's identity: a web app started with other values is refused ("wrong
  keeper: claudeBin differs (… asked, this keeper has …)") until then. `keeper-ctl.ts` reads the keeper's values from
  that refusal and asks again with them, so it can still reach the keeper and tell it to restart. Settings read from
  the file each time (`HARNESS_CLAUDE_ACCOUNTS`, the reserve key) apply in the keeper at once, as long as the line
  is in `.env.local`. If the line is removed, the keeper falls back to the value in its environment.
- One keeper per socket: `keeper.json` is created with O_EXCL. If it exists and its pid is alive, is a keeper of this
  folder (command line) and has the recorded start time, the newcomer exits. Otherwise the file is stale and taken
  over. Then the socket: if it answers, the newcomer exits; if not, it is removed and listened on. Two web apps that
  both start a keeper at once end with one.
- If something holds the socket but does not answer the hello within 5 s, the client does not start another keeper;
  it reports the keeper as not answering.

## Messages: none lost, none doubled

- A `send` carries a client key. The keeper remembers each key's event for 10 minutes; the same key again returns the
  same event and queues nothing. The browser sends its pending bubble's key, and "tap to retry" re-sends the same key,
  so a message the keeper took just before the web app died is not doubled by the retry.
- The web app waits up to 10 s for the keeper (a keeper starting takes about a second). If the call cannot be made,
  the POST answers 503 with the words "Alma's keeper is not answering; the message was not sent" and the page shows
  its "Not sent · tap to retry". If the connection drops after the call went out, the web app retries the same key
  once the same keeper (same boot id) is back; if a different keeper answers, the message is reported not sent,
  because the old keeper may or may not have taken it.
- A keeper that is closing for a restart takes a send as usual: the message calls the closing off (see Restarts). Its
  last line before it exits is `bye`: it reads nothing after it, so a send still waiting for its answer was not taken
  and the client sends it to the next keeper. (An older keeper refused sends while closing with a code that means
  "not taken"; the client still waits for the next keeper and sends there.)
- The browser cannot reach a web app that is down: its POST fails and it shows "Not sent · tap to retry". That is the
  only answer possible while the web app is restarting.

## Restarts

- **The web app**: free. The keeper and its Almas do not notice. The new web app connects, gets every film's buffer
  with the same emission numbers, so a page's thread stream that reconnects with `Last-Event-ID` gets exactly what it
  missed (the in-process way sends it everything again). The notify hub counts what finished while no web app was
  connected as news (the keeper says when its last client left).
- **The keeper** (to load new code): only when asked, never by itself. `POST /api/keeper {"restart": "when-idle"}`
  marks it; `GET /api/keeper` shows `restartPending`. It closes once no film has a turn in flight (one the CLI started
  by itself, for a sub-agent's end or her own schedule, included), a message queued or being taken, a sub-agent or a
  background job running, and no Alma has said anything for a quiet moment (`HARNESS_KEEPER_RESTART_QUIET_MS`, 5 s):
  every Alma's stdin is closed (as an idle close, never a kill) and waited for, then it exits. If anything means work
  while it closes (a message, a sub-agent's message or stop, an Alma starting a turn of her own), the closing is called
  off: the keeper stays, the restart stays pending and is tried at the next quiet moment; a message for an Alma whose
  stdin was already closed waits for her to exit and resumes the session in a fresh process. A restart when idle never
  cuts a turn and never refuses a message (an Alma closed 0.5 s into a turn her CLI took for a sub-agent's end would
  otherwise be waited on for 120 s and killed). The next request starts a fresh keeper; the next
  message resumes each session with `--resume`.

## Crashes

- **The web app dies**: nothing happens to the Almas.
- **The keeper dies** (SIGKILL, crash): its children lose their stdin and stdout. On the next keeper's start the
  orphan sweep of `procs.ts` runs unchanged (a recorded Alma whose server is gone is proven by pid, binary, prompt
  marker and start time, then stopped; the thread says "An earlier Alma session from before a restart was still
  running and was stopped."). The keeper also keeps `keeper-live.json`: the films with a turn, a queue or a sub-agent
  in flight. A keeper that finds entries left by another boot says in each of those threads "Alma's keeper stopped
  while she was working; her turn was cut…", and her next message carries the same note as an earlier Alma's.
- A SIGTERM to the keeper stops its Almas (the same handler the web server has). Nobody should send one.

## Moving from the in-process way

- Turn the switch on only when every Alma is idle (no orb glowing). Restarting the in-process web app ends its idle
  Almas (SIGTERM, as every restart does); nothing is lost, the next message resumes the session in the keeper.
- An Alma the old web app left behind (it crashed) is swept by the keeper's start with the existing rule.
- An Alma still run by a live in-process web app on the same data folder is never touched: `endEarlier` answers
  "other-server" and the keeper starts no second Alma for that film (the thread says so). The reverse holds too. The
  two ways must not run side by side on one data folder; nothing in this design needs them to.

## What stays in the web app's memory

- `__almaSessions` stays empty in keeper mode (the keeper has its own); `__keeperClient` holds the mirrors.
- `__notifyHub` stays in the web app, attached to the mirrors.
- `__almaAccounts`: the keeper writes `alma-accounts.json`; the web app only reads it and, in keeper mode, re-reads
  it when the file changes (a move made by the keeper must show in the paths the web app reads transcripts from).
- `__historyKept` (the transcript reader's cache): in the web app for pages, and in the keeper for the quiet-turn
  check, as in one process.

## Going back

1. Wait until every Alma is idle (no orb glowing).
2. Stop the web app.
3. `npx tsx scripts/keeper-ctl.ts restart-when-idle`: the keeper closes its idle Almas and exits; with no web app
   running nothing starts it again (`keeper-ctl.ts status` answers "no keeper" once it is gone).
4. Start the web app without `HARNESS_KEEPER`. The next message resumes each session in process, as before.

Checked by `keeper-test.ts unit` part 7: the keeper and her Alma exit, `status` says no keeper, the socket, the lock
and the Alma's record are gone, so the in-process way starts clean. If step 3 is skipped, nothing doubles: the
in-process app finds the keeper's live Alma on record and says in the thread "This film's Alma (pid …) is still run by
another Hitchcock Harness server (pid …)", and starts none for that film until the keeper is stopped.

## Watchers and the "while no web app" gap

`keeper-ctl.ts` and the tests connect as watchers (`watch: true` in the hello). A watcher never counts as a web app:
the moment the last web app left (`clientLeftAt`) is set only by web apps, and it is given only to a web app that
connects while no other web app is connected. So a second web app (the built app started beside the old one during a
swap) does not take old turns for news, and a `keeper-ctl status` during a restart does not hide the gap.

## Where it logs, and what the app shows

- The keeper's log: `~/Library/Logs/hitchcock-harness/keeper.log` for the app's own `harness/` folder
  (`HARNESS_KEEPER_LOG` overrides; another data folder in live mode: `keeper-<hash>.log` beside it; a dry run:
  `keeper-dryrun.log` inside its own data folder, so a test leaves nothing in the logs folder). It has its start ("listening on
  …"), a refused client, a cut turn found at start, "restart when idle" and anything uncaught. `scripts/start-live.sh`
  caps it when it starts the built app (docs/built-app.md): above 20 MB it is copied to `keeper.prev.log` and emptied
  in place. The keeper keeps writing to it, because it opened the file for appending.
- Its files in the harness folder: `keeper.sock`, `keeper.json` (pid, start time, boot, token), `keeper-live.json`,
  `keeper/keeper.cjs` (the bundle made at its start). The bundle and the socket are in .gitignore.
- `GET /api/keeper`: `{on: false}` with the switch off; else the keeper's pid, boot, start, clients, `restartPending`
  and every film's session (pid, busy, alive, working). 503 with the reason when it cannot be reached.
  `npx tsx scripts/keeper-ctl.ts status` says the same from a terminal, without starting a keeper.
- Nothing on the pages shows the keeper yet (not built). A thread's info carries `keeper: "reconnecting"` while the
  web app has lost it. The smallest status line, proposed: the sidebar foot's "Alma · this Mac" reads
  "Alma · reconnecting to her keeper" with the amber dot while `info.keeper === "reconnecting"`; with the switch off
  the field never appears, so the line stays as it is.

## How it is started and stopped

An ordinary process, no launchd, no keep-alive: the web app starts it (detached, its own session and process group)
the first time it needs it when nothing answers on the socket, and again after it died, as long as a web app with
`HARNESS_KEEPER=1` runs. The web app's own restarts, crashes and swaps do not reach it. It is stopped by `keeper-ctl.ts restart-when-idle` (or `POST /api/keeper
{"restart":"when-idle"}`), which waits for every Alma to be idle; a SIGTERM to its exact pid also stops it and its
Almas at once (a running turn is cut). A Mac restart or log out ends it; the next web app start brings it back.

## Turning it on

1. Check every Alma is idle: no orb glowing in the sidebar, nothing in flight.
2. Add one line to `.env.local`: `HARNESS_KEEPER=1`. Nothing changes yet: the running server read the switch once at
   its start (and keeps it across a reload of `.env.local`).
3. Restart the app the way you started it (for `npm run dev`: Ctrl-C in its terminal, then `npm run dev` again). The
   old server ends its idle Almas as every restart does; the next message resumes each session in the keeper.
4. Check: `curl -s "$HARNESS_URL/api/keeper"` (or the app's address, `http://127.0.0.1:<port>/api/keeper`) answers
   `"on": true` with a `pid` and `"clients": 1`. `npx tsx scripts/keeper-ctl.ts status` says the same from a terminal.
   The log's last line says "listening on …/harness/keeper.sock (live; …)".
5. Send one short message. The reply arrives; `/api/keeper` lists that film `alive: true` with a pid, whose parent
   (`ps -o ppid= -p <that pid>`) is the keeper's pid, not the web server's.

## Turning it off

1. Every Alma idle. 2. Stop the web app. 3. `npx tsx scripts/keeper-ctl.ts restart-when-idle`, then
`npx tsx scripts/keeper-ctl.ts status` until it says "no keeper answered". 4. Remove `HARNESS_KEEPER=1` from
`.env.local`. 5. Start the app the usual way. The next message resumes each session in process.

## With the built app

docs/built-app.md runs the app as a compiled build and swaps a new build in after an update. The build step bundles
the keeper into the build folder (`keeper/keeper.cjs`), and `start-live.sh` points the web app at it
(`HARNESS_KEEPER_BUNDLE`), so a keeper it starts runs the same code as the pages. A keeper already running keeps its
own bundle and environment until it restarts (`keeper-ctl.ts restart-when-idle`); a change to the keeper's messages
raises its `PROTOCOL`, and a web app of another protocol is refused ("wrong keeper") until then. With the keeper off,
a swap ends every in-process Alma, so the built app is meant to run with the keeper on.

## Tests

`npx tsx scripts/keeper-test.ts unit|web|built` (tests/map.mjs): its own data folder under `.keeper-test/`, the
stand-in CLI `scripts/fixtures/fake-claude.mjs`, every pid it starts stopped by its exact pid at the end; the web
servers on 127.0.0.1:8991 (dev) and 8992 (built), or the two ports in `KEEPER_TEST_PORTS=<dev>,<built>`. It is in
`npm run test:slow`. `scripts/keeper-ctl-test.ts` and `scripts/keeper-paths-test.ts` check keeper-ctl against an older
keeper and that a dry-run keeper logs inside its own data folder.

- unit (39 checks): a turn through the keeper equals the in-process one; a send's key makes it once (only for the
  same film and words); a keeper that does not answer refuses the message in the words every caller shows; two web
  apps on one folder start one keeper and one Alma per film; idle close, resume, interrupt, the early account switch
  and the limit fallback; the web side's client gone mid-turn and back; tellNext's note once on her next message; the keeper killed mid-turn (orphan swept,
  the thread told, the note on her next message); going back with keeper-ctl.
- web (29 checks, `next dev`): the web app stopped mid-turn and started again (no reply lost or doubled, the stream's
  Last-Event-ID, the "reply landed" notice once); Next's own restart of its server child mid-turn (the same exit 77
  as the memory restart, made by touching `next.config.ts`'s time); the keeper SIGKILLed and a message sent at once
  (delivered once by a new keeper, the old Alma swept); the page key twice through the route; a message sent while
  the keeper restarts.
- built: `next build` + `next start` with the keeper, a turn, the memory of both. (It builds into `.next`: run it in a
  folder that does not run the built app, where a plain `next build` is refused anyway.)
