#!/bin/bash
# scripts/start-live.sh — start the built app (docs/built-app.md).
#
#   scripts/start-live.sh <port> [build id]     the port is always given (the dev server's, 8800 by default, when the
#                                               built app takes its place)
#
# The default build: the one the port ran last, when its pid file is still there (the app crashed or the Mac restarted)
# and that build is still ready; otherwise the one in .next/builds/current. After a crash or a restart this one command
# brings the app back as it was.
# Runs `next start -H 127.0.0.1 -p <port>` on a ready build, from this folder (the app reads harness/, .env.local,
# recipes/, scripts/*.py relative to it), with the clean environment of the dev start, in its own session (it outlives
# the shell that started it), logging to ~/Library/Logs/hitchcock-harness/live-<port>.log (HARNESS_LOG_DIR for another folder), its pid in
# .next/builds/run-<port>.pid. Refuses when anything listens on the port, or another start, stop or swap runs on it.
# Caps live-<port>.log and keeper.log at LOG_MAX_MB (20) first. Waits until GET / answers 200 (60 s).
# For tests, LIVE_EXTRA_ENV="K=V …" adds variables (e.g. HARNESS_KEEPER=1 HARNESS_ALMA_DRYRUN=1 HARNESS_DIR=/tmp/x).
source "$(dirname "$0")/live-lib.sh"
PORT="${1:-}"
case "$PORT" in ''|*[!0-9]*) echo "usage: start-live.sh <port> [build id]   (the port the built app listens on, on 127.0.0.1)"; exit 2;; esac
PIDFILE="$BUILDS/run-$PORT.pid"
take_port_lock "$PORT" || exit 1
ID="${2:-}"
if [ -z "$ID" ]; then
  last="$(sed -n 's/^build=//p' "$PIDFILE" 2>/dev/null)"
  if [ -n "$last" ] && [ -f "$BUILDS/$last/READY" ]; then
    ID="$last"; say "starting the build $PORT ran last ($ID, from $PIDFILE)"
  else
    ID="$(cat "$BUILDS/current" 2>/dev/null)"
  fi
fi
[ -n "$ID" ] || { loud "no ready build (.next/builds/current is missing): run scripts/build-live.sh first"; exit 1; }
[ -f "$BUILDS/$ID/READY" ] || { loud "build $ID is not marked ready"; exit 1; }
if [ -n "$(listener "$PORT")" ]; then
  loud "port $PORT is already served (pid $(listener "$PORT"): $(proc_cmd "$(listener "$PORT")")); not starting a second server"
  exit 1
fi
LOG="$LOGDIR/live-$PORT.log"
rotate_log "$LOG"
kl="$(keeper_log)" && rotate_log "$kl"
t0="$(now_ms)"
PID="$(launch_web "$ID" "$PORT" "$LOG" "$PIDFILE")" || exit 1
STARTED="$(sed -n 's/^started=//p' "$PIDFILE")"
# A start that failed leaves no pid file naming its own pid, and no server of its own that never got the port.
forget_own() {
  if [ -n "$STARTED" ] && ps -p "$PID" >/dev/null 2>&1 && same_start "$PID" "$STARTED" && [ "$(listener "$PORT")" != "$PID" ]; then
    say "stopping pid $PID (started here, it does not hold the port)"; stop_pid "$PID" 10
  fi
  if [ "$(sed -n 's/^pid=//p' "$PIDFILE" 2>/dev/null)" = "$PID" ] && ! ps -p "$PID" >/dev/null 2>&1; then rm -f "$PIDFILE"; fi
}
if wait_200 "$PORT" "${START_WAIT:-60}" / "$PID"; then
  if [ "$(listener "$PORT")" != "$PID" ]; then loud "port $PORT answers, but not from the pid started ($PID; listener $(listener "$PORT"))"; forget_own; exit 1; fi
  say "built app $ID up on 127.0.0.1:$PORT in $(( ($(now_ms) - t0) / 1000 )) s — pid $PID (pid file $PIDFILE), log $LOG"
  exit 0
fi
loud "the built app ($ID) did not answer on $PORT within ${START_WAIT:-60} s — pid $PID, log $LOG"
tail -20 "$LOG" >&2
# still running (slow, not dead): its pid file stays, so stop-live.sh or the swap's rollback can stop it
ps -p "$PID" >/dev/null 2>&1 || forget_own
exit 1
