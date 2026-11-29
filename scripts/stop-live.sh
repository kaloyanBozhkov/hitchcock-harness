#!/bin/bash
# scripts/stop-live.sh <port> — stop the built app this folder started on that port, by its pid file
# (.next/builds/run-<port>.pid): pid alive, same start time, a next server of this folder, listening on the port; TERM,
# then wait. Refuses anything else, and refuses while another start, stop or swap runs on the port. Refuses while the
# server renders (GET /api/renders), or does not say, unless FORCE=1; then no ffmpeg of that server may be left after
# it (the app ends its own on TERM; any left over is ended by its exact pid). The keeper and its Almas are not touched
# (docs/keeper.md).
source "$(dirname "$0")/live-lib.sh"
PORT="${1:-}"
case "$PORT" in ''|*[!0-9]*) echo "usage: stop-live.sh <port>"; exit 2;; esac
PIDFILE="$BUILDS/run-$PORT.pid"
take_port_lock "$PORT" || exit 1
PID="$(proven_web_pid "$PIDFILE" "$PORT")" || { loud "not stopping anything on $PORT"; exit 1; }
check_no_render "$PORT" "$PID" stop || exit 1
say "stopping the built app on $PORT: pid $PID (build $(sed -n 's/^build=//p' "$PIDFILE"))"
# it stops listening at once on TERM, then waits for its open requests; open event streams never end, so after
# DRAIN_SECS (5) the same pid is KILLed
# proven again just before it is signalled (the render ask above can take up to 20 s): the same pid, with the start
# time of its pid file, still the listener
reprove_web_pid "$PIDFILE" "$PORT" "$PID" || exit 1
STARTED="$(proc_start "$PID")"
# the render's ffmpeg, if one runs: the app ends them itself on TERM; checked after it has gone (live-lib.sh)
note_ffmpeg_children "$PID"
if ! term_until_port_free "$PID" "$PORT" 10; then
  say "pid $PID still listens on $PORT 10 s after TERM; KILL (same pid, start time checked)"
fi
finish_old "$PID" "$STARTED" "${DRAIN_SECS:-5}" || { loud "pid $PID did not stop"; exit 1; }
rm -f "$PIDFILE"
end_ffmpeg_left "$PID" || ffleft=1
clear_render_scratch "$PID"
[ -z "${ffleft:-}" ] || exit 1
say "stopped"
