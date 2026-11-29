#!/bin/bash
# scripts/swap-live.sh — the after-merge step (docs/built-app.md): build, then swap the running built app to it.
#
#   scripts/swap-live.sh <port> [build id]    with a build id, no build: swap to that ready build
#   RESTART=1 scripts/swap-live.sh <port> "$(cat .next/builds/current)"   restart on the same build (.env.local changed)
#
# 1. build-live.sh (a new folder, smoke-checked on a side port, marked ready) — unless a build id is given.
# 2. The running server on the port, proven by .next/builds/run-<port>.pid (pid alive, same start time, a next server
#    of this folder, listening on the port): TERM, wait for it to go.
# 3. start-live.sh on the new build; it must answer GET / with 200 within 60 s.
# 4. If it does not: its pid is stopped and the previous build is started again, and the script says so loudly.
# A probe GETs / every 100 ms throughout; the gap (the longest time the port did not answer 200) is printed.
# Refuses to touch a port served by anything without a matching pid file (e.g. `next dev`: switch that by hand once).
# Refuses while another start, stop or swap runs on the port (one lock per port, .next/builds/.port-<port>.lock).
# Refuses while the running server renders (GET /api/renders, asked before the build and again just before the stop):
# a swap would cut the render; also when the app does not say (no answer). FORCE=1 cuts it anyway: the app ends the
# render's ffmpeg on TERM, the script checks none of them is left (and ends any by its exact pid), then removes the
# render's scratch folder.
source "$(dirname "$0")/live-lib.sh"
PORT="${1:-}"
NEW="${2:-}"
case "$PORT" in ''|*[!0-9]*) echo "usage: swap-live.sh <port> [build id]"; exit 2;; esac
PIDFILE="$BUILDS/run-$PORT.pid"
HERE="$(dirname "$0")"
take_port_lock "$PORT" || exit 1

# ---- what runs now (checked before the build, and again after it)
check_old() {
  OLD_PID=""; OLD_BUILD=""
  local l; l="$(listener "$PORT")"
  [ -z "$l" ] && return 0
  OLD_PID="$(proven_web_pid "$PIDFILE" "$PORT")" || { loud "port $PORT is served by pid $l ($(proc_cmd "$l")), which is not the built app this script started; not touching it"; exit 1; }
  OLD_BUILD="$(sed -n 's/^build=//p' "$PIDFILE")"
}
check_old
if [ -n "$OLD_PID" ]; then say "now on $PORT: pid $OLD_PID, build $OLD_BUILD"; else say "nothing runs on $PORT"; fi
# a render running now: say so before spending time on a build (with a build id given there is no build: the one ask
# below, just before the stop, is enough, and FORCE=1's warning is said once)
if [ -n "$OLD_PID" ] && [ -z "$NEW" ]; then check_no_render "$PORT" "$OLD_PID" swap || exit 1; fi

# ---- 1. the build
if [ -z "$NEW" ]; then
  out="$(set -o pipefail; "$HERE/build-live.sh" | tee /dev/stderr)"; rc=$?
  [ $rc -eq 0 ] || { loud "the build failed: nothing was swapped; $PORT still runs ${OLD_BUILD:-nothing}"; exit 1; }
  NEW="$(printf '%s\n' "$out" | tail -1)"
fi
[ -f "$BUILDS/$NEW/READY" ] || { loud "build $NEW is not ready; nothing swapped"; exit 1; }
if [ -n "$OLD_BUILD" ] && [ "$NEW" = "$OLD_BUILD" ] && [ "${RESTART:-}" != "1" ]; then say "$PORT already runs $NEW; nothing to do (RESTART=1 restarts it on the same build)"; exit 0; fi
check_old
# a render may have started during the build: asked again, just before the stop
if [ -n "$OLD_PID" ]; then check_no_render "$PORT" "$OLD_PID" swap || { say "build $NEW is ready; swap to it later: scripts/swap-live.sh $PORT $NEW"; exit 1; }; fi

# ---- the probe: GET / every 100 ms, "<ms> <status>" per line, until told to stop
PROBE="$BUILDS/.probe-$PORT.$$"
PROBE_STOP="$PROBE.stop"
: > "$PROBE"; rm -f "$PROBE_STOP"
( while [ ! -e "$PROBE_STOP" ]; do
    s="$(curl -s -o /dev/null -m 1 -w '%{http_code}' "http://127.0.0.1:$PORT/" 2>/dev/null)"
    echo "$(now_ms) ${s:-000}" >> "$PROBE"
    sleep 0.1
  done ) &
PROBER=$!
stop_probe() {
  # the prober is the subshell started above: it stops when it sees the stop file (it is never signalled)
  touch "$PROBE_STOP"
  wait "$PROBER" 2>/dev/null
  PROBE_DATA="$(cat "$PROBE" 2>/dev/null)"; rm -f "$PROBE" "$PROBE_STOP"
}
gap_report() {
  printf '%s\n' "$PROBE_DATA" | awk '
    { t=$1; ok=($2=="200") }
    ok && down { g=t-start; if (g>max) max=g; down=0 }
    !ok && !down { down=1; start=(last?last:t) }
    ok { last=t }
    END { if (down) { g=t-start; if (g>max) max=g; open=1 }
          printf "%d %d\n", max, open }'
}
sleep 0.5

# ---- 2. stop the old server
if [ -n "$OLD_PID" ]; then
  # proven again just before it is signalled (the render ask above can take up to 20 s): the same pid, with the start
  # time of its pid file, still the listener
  reprove_web_pid "$PIDFILE" "$PORT" "$OLD_PID" || { stop_probe; exit 1; }
  OLD_STARTED="$(proc_start "$OLD_PID")"
  # the render's ffmpeg, if one runs: the app ends them itself on TERM; checked after it has gone (live-lib.sh)
  note_ffmpeg_children "$OLD_PID"
  say "stopping pid $OLD_PID (build $OLD_BUILD) on $PORT"
  if ! term_until_port_free "$OLD_PID" "$PORT" 10; then
    # it was TERMed and will stop serving whatever happens next: KILL the same pid (start time checked) and go on
    say "pid $OLD_PID still listens on $PORT 10 s after TERM; KILL (same pid, start time checked)"
    finish_old "$OLD_PID" "$OLD_STARTED" 0
    for ((i = 0; i < 30; i++)); do [ "$(listener "$PORT")" != "$OLD_PID" ] && break; sleep 0.1; done
    if [ "$(listener "$PORT")" = "$OLD_PID" ]; then
      stop_probe
      loud "pid $OLD_PID still holds $PORT after TERM and KILL; the new build was not started. When the port is free: scripts/start-live.sh $PORT $NEW"
      exit 1
    fi
  fi
  [ -z "$(listener "$PORT")" ] || { stop_probe; loud "port $PORT is held by pid $(listener "$PORT") after the old server let go of it"; exit 1; }
fi
# the old pid may still be draining its open streams: it is finished (or KILLed) once the new server is up
finish_old_server() {
  [ -n "$OLD_PID" ] && finish_old "$OLD_PID" "$OLD_STARTED" "${DRAIN_SECS:-5}" && { end_ffmpeg_left "$OLD_PID"; clear_render_scratch "$OLD_PID"; }
  return 0
}

# ---- 3. start the new one
if "$HERE/start-live.sh" "$PORT" "$NEW"; then
  sleep 0.5; stop_probe
  finish_old_server
  read -r gap open < <(gap_report)
  say "swapped $PORT: ${OLD_BUILD:-nothing} → $NEW; the port did not answer for $gap ms"
  keeper_report "$PORT"
  echo "gap_ms=$gap"
  exit 0
fi

# ---- 4. the new build did not come up: back to the previous one
loud "the new build $NEW did not answer on $PORT — going back to ${OLD_BUILD:-nothing}"
if [ -f "$PIDFILE" ] && [ "$(sed -n 's/^build=//p' "$PIDFILE")" = "$NEW" ]; then
  np="$(proven_web_pid "$PIDFILE")" && { say "stopping the new server pid $np"; stop_pid "$np" 15; }
fi
for ((i = 0; i < 100; i++)); do [ -z "$(listener "$PORT")" ] && break; sleep 0.1; done
finish_old_server
if [ -n "$OLD_BUILD" ] && "$HERE/start-live.sh" "$PORT" "$OLD_BUILD"; then
  stop_probe; read -r gap open < <(gap_report)
  loud "PORT $PORT IS BACK ON THE PREVIOUS BUILD $OLD_BUILD (the new build $NEW failed to start; see $LOGDIR/live-$PORT.log); the port did not answer for $gap ms"
  exit 1
fi
stop_probe
loud "PORT $PORT IS DOWN: the new build $NEW failed and the previous build ${OLD_BUILD:-(none)} did not come back. Start by hand: scripts/start-live.sh $PORT <build> — or the dev server (docs/built-app.md, Going back)"
exit 2
