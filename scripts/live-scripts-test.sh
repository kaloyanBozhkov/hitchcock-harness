#!/bin/bash
# scripts/live-scripts-test.sh <build id>   (docs/built-app.md) — the start, stop and swap scripts on a side port only
# (8981, or LIVE_TEST_PORT).
# Needs a ready build in this folder's .next/builds/ (scripts/build-live.sh). Uses its own short data folder and an
# empty film repo (LIVE_EXTRA_ENV), a dry-run keeper, and its own keeper log; never port 8800, never the real harness/.
# Checks: the start time is read the same from a C shell and an en_GB shell, and a pid file of either form is accepted;
# two starts at once give one server and a pid file naming it; two swaps at once: one refuses, the other swaps; a
# swap or a stop refuses while the server is rendering and FORCE=1 cuts it and removes the render's scratch folder;
# GET /api/renders answers from the server's own pid; a real render (a synthetic film, real ffmpeg) cut by a FORCE=1 swap
# leaves no ffmpeg, no scratch folder and no file; an ffmpeg orphaned by a KILLed parent is ended by its exact pid and
# nothing else of that parent is touched; a stop or swap proves its server again after the render ask (reprove_web_pid); a server that does not answer GET /api/renders is refused unless FORCE=1;
# the build carries no build cache and no trace of harness/; logs above the cap are copied to .prev.log and emptied.
# Every server and keeper it started is stopped by its exact pid (pid file + start time / command line checked).
set -u
HERE="$(cd "$(dirname "$0")" && pwd -P)"
ID="${1:?usage: live-scripts-test.sh <build id>}"
PORT="${LIVE_TEST_PORT:-8981}"
[ "$PORT" != 8800 ] || { echo "not on 8800, the app's default port"; exit 2; }
FFMPEG="${HARNESS_FFMPEG:-$(command -v ffmpeg)}"; [ -x "$FFMPEG" ] || { echo "no ffmpeg on the PATH (or HARNESS_FFMPEG)"; exit 2; }
export FFMPEG
T="$(mktemp -d /tmp/hh-lt.XXXXXX)"; T="$(cd "$T" && pwd -P)"
mkdir -p "$T/h" "$T/repo/assets/films/synth/media" "$T/repo/assets/films/synth/cut/renders"; echo synth > "$T/repo/films.txt"
# a synthetic film: v1 is a 90 s master at 1080 x 1920 (long enough to be cut while it renders)
"$FFMPEG" -hide_banner -nostdin -v error -f lavfi -i testsrc2=s=480x854:r=24:d=90 -f lavfi -i sine=frequency=440:sample_rate=48000:duration=90 \
  -c:v libx264 -preset ultrafast -pix_fmt yuv420p -c:a aac -shortest -y "$T/repo/assets/films/synth/media/long.mp4" || exit 2
cat > "$T/repo/assets/films/synth/cut/v1.json" <<JSON
{"version":"v1","fps":24,"width":1080,"height":1920,"by":"user","at":"2026-11-29T00:00:00.000Z","note":"v1","markers":[],
 "tracks":[{"id":"V1","kind":"video","name":"Picture","clips":[{"id":"c1","src":"media/long.mp4","in":0,"out":90,"at":0}]},
  {"id":"A1","kind":"audio","name":"Dialogue","clips":[{"id":"c1a","src":"media/long.mp4","in":0,"out":90,"at":0}]}]}
JSON
export LIVE_EXTRA_ENV="HARNESS_KEEPER=1 HARNESS_ALMA_DRYRUN=1 HARNESS_DIR=$T/h HARNESS_FILM_REPO=$T/repo HARNESS_KEEPER_LOG=$T/keeper.log"
source "$HERE/live-lib.sh"
PIDFILE="$BUILDS/run-$PORT.pid"
LOG="$LOGDIR/live-$PORT.log"
[ -f "$BUILDS/$ID/READY" ] || { echo "build $ID is not ready"; exit 2; }
[ -z "$(listener $PORT)" ] || { echo "port $PORT is taken"; exit 2; }
rm -f "$PIDFILE" "$LOG" "${LOG%.log}.prev.log"

n=0; bad=0
check() { n=$((n + 1)); if eval "$2"; then echo "ok · $1"; else echo "FAIL · $1"; bad=$((bad + 1)); fi; }
cleanup() {
  local p kp
  if [ -f "$PIDFILE" ]; then p="$(proven_web_pid "$PIDFILE" "$PORT" 2>/dev/null)" && stop_pid "$p" 10; rm -f "$PIDFILE"; fi
  kp="$(/usr/bin/grep -o '"pid": *[0-9]*' "$T/h/keeper-dryrun.json" 2>/dev/null | /usr/bin/grep -o '[0-9]*$')"
  if [ -n "$kp" ] && proc_cmd "$kp" | /usr/bin/grep -qF "hitchcock-harness-keeper $T/h dryrun"; then stop_pid "$kp" 10; echo "stopped the test keeper $kp"; fi
  # what the orphan check started, if it stopped midway: each by its pid, its command line checked
  if [ -n "${NP:-}" ] && proc_cmd "$NP" | /usr/bin/grep -qF "$T/parent.cjs"; then kill -KILL "$NP"; fi
  if [ -n "${OFF:-}" ] && proc_cmd "$OFF" | /usr/bin/grep -q "ffmpeg .*-progress pipe:1 -f null"; then kill "$OFF"; fi
  if [ -n "${OSL:-}" ] && proc_cmd "$OSL" | /usr/bin/grep -qx "/bin/sleep 120"; then kill "$OSL"; fi
  if [ -n "${MU:-}" ] && proc_cmd "$MU" | /usr/bin/grep -qF "$T/mute.py"; then kill "$MU"; fi
  rm -rf "$T" "$LOG" "${LOG%.log}.prev.log"
}
trap cleanup EXIT

echo "== the logs are capped at start"
for i in $(seq 100); do echo "OLD-KEEPER-LINE-$i"; done > "$T/keeper.log"
for i in $(seq 100); do echo "OLD-WEB-LINE-$i"; done > "$LOG"
out="$(LOG_MAX_MB=0 LANG=en_GB.UTF-8 "$HERE/start-live.sh" $PORT "$ID" 2>&1)"; rc=$?
echo "$out" | tail -3
check "the server starts (from an en_GB shell)" '[ $rc -eq 0 ]'
check "keeper log copied to keeper.prev.log and emptied" '[ "$(/usr/bin/grep -c OLD-KEEPER-LINE "$T/keeper.prev.log")" = 100 ] && ! /usr/bin/grep -q OLD-KEEPER-LINE "$T/keeper.log"'
check "web log copied to live-$PORT.prev.log and the new one starts fresh" '[ "$(/usr/bin/grep -c OLD-WEB-LINE "${LOG%.log}.prev.log")" = 100 ] && ! /usr/bin/grep -q OLD-WEB-LINE "$LOG" && /usr/bin/grep -q "next start on $PORT" "$LOG"'
P1="$(sed -n 's/^pid=//p' "$PIDFILE")"

echo "== the start time, from both locales"
check "proven from a C shell" '[ "$(env -u LC_ALL LANG= bash -c "source $HERE/live-lib.sh; proven_web_pid $PIDFILE $PORT")" = "$P1" ]'
check "proven from an en_GB shell" '[ "$(env -u LC_ALL LANG=en_GB.UTF-8 bash -c "source $HERE/live-lib.sh; proven_web_pid $PIDFILE $PORT")" = "$P1" ]'
check "its build counts as in use from an en_GB shell" 'env -u LC_ALL LANG=en_GB.UTF-8 bash -c "source $HERE/live-lib.sh; builds_in_use" | /usr/bin/grep -qxF "$ID"'
cp "$PIDFILE" "$T/pid.saved"
gb="$(LC_ALL=en_GB.UTF-8 ps -p "$P1" -o lstart= | sed 's/  */ /g;s/^ //;s/ $//')"
sed "s/^started=.*/started=$gb/" "$T/pid.saved" > "$PIDFILE"
check "a pid file written in the en_GB form ($gb) is still accepted" '[ "$(proven_web_pid "$PIDFILE" $PORT)" = "$P1" ]'
sed "s/^started=.*/started=Mon Jan 1 00:00:00 2024/" "$T/pid.saved" > "$PIDFILE"
check "a pid file with another start time is refused" '! proven_web_pid "$PIDFILE" $PORT 2>/dev/null'
cp "$T/pid.saved" "$PIDFILE"

echo "== GET /api/renders on the built app"
r="$(curl -s -m 5 "http://127.0.0.1:$PORT/api/renders")"
check "answers not busy, from the listening pid ($r)" 'echo "$r" | /usr/bin/grep -q "\"busy\":false" && echo "$r" | /usr/bin/grep -q "\"pid\":$P1,"'

echo "== a render running: the swap and the stop refuse"
SCR="$T/h/render-tmp/synth-v1-master-$P1-1764380000000"
mkdir -p "$SCR"; echo partial > "$SCR/out.mp4"
out="$(RESTART=1 "$HERE/swap-live.sh" $PORT "$ID" 2>&1)"; rc=$?
echo "$out" | /usr/bin/grep -m1 "not doing"
check "swap refuses (exit $rc)" '[ $rc -eq 1 ] && echo "$out" | /usr/bin/grep -q "not doing the swap" && echo "$out" | /usr/bin/grep -q FORCE=1'
check "the same server still runs" '[ "$(listener $PORT)" = "$P1" ] && [ -d "$SCR" ]'
out="$("$HERE/stop-live.sh" $PORT 2>&1)"; rc=$?
check "stop refuses (exit $rc)" '[ $rc -eq 1 ] && echo "$out" | /usr/bin/grep -q "not doing the stop" && [ "$(listener $PORT)" = "$P1" ]'
out="$(FORCE=1 RESTART=1 "$HERE/swap-live.sh" $PORT "$ID" 2>&1)"; rc=$?
echo "$out" | tail -4
P2="$(sed -n 's/^pid=//p' "$PIDFILE")"
check "FORCE=1 swaps (exit $rc), says the render is cut, once" '[ $rc -eq 0 ] && [ "$(echo "$out" | /usr/bin/grep -c "FORCE=1: the swap cuts")" = 1 ] && [ "$(listener $PORT)" = "$P2" ] && [ "$P2" != "$P1" ]'
check "the cut render's scratch folder is removed" '[ ! -d "$SCR" ]'
check "the old server is gone" '! ps -p "$P1" >/dev/null 2>&1'
check "the swap reports the keeper" 'echo "$out" | /usr/bin/grep -q "keeper: on"'

echo "== a real render cut by FORCE=1: the app ends its ffmpeg, the swap checks none is left"
ffkids() { ps -A -o pid=,ppid=,comm= | awk -v p="$1" '$2 == p && $3 ~ /\/ffmpeg$/ { print $1 }'; }
code="$(curl -s -o "$T/render.json" -w '%{http_code}' -m 30 -X POST -H 'content-type: application/json' -d '{"version":"v1","kind":"master"}' "http://127.0.0.1:$PORT/api/films/synth/cut/render")"
for i in $(seq 150); do [ -n "$(ffkids "$P2")" ] && break; sleep 0.2; done
FF="$(ffkids "$P2" | tr '\n' ' ')"
check "the render runs: POST answered $code, ffmpeg $FF is a child of pid $P2" '[ "$code" = 202 ] && [ -n "$FF" ]'
sleep 1
check "GET /api/renders says it is rendering" 'curl -s -m 5 "http://127.0.0.1:$PORT/api/renders" | /usr/bin/grep -q "\"busy\":true"'
out="$(FORCE=1 RESTART=1 "$HERE/swap-live.sh" $PORT "$ID" 2>&1)"; rc=$?
echo "$out" | /usr/bin/grep -E "ffmpeg|FORCE" | head -5
P2B="$(sed -n 's/^pid=//p' "$PIDFILE")"
check "FORCE=1 swaps (exit $rc)" '[ $rc -eq 0 ] && [ "$(listener $PORT)" = "$P2B" ] && [ "$P2B" != "$P2" ]'
gone=1; for f in $FF; do ps -p "$f" >/dev/null 2>&1 && gone=0; done
check "no ffmpeg of the old server is left, and the swap says so" '[ $gone = 1 ] && echo "$out" | /usr/bin/grep -q "no ffmpeg of pid $P2 is left"'
check "no scratch folder of the old server, nothing in cut/renders" '[ -z "$(ls "$T/h/render-tmp" 2>/dev/null | /usr/bin/grep -- "-$P2-")" ] && [ -z "$(ls "$T/repo/assets/films/synth/cut/renders" | /usr/bin/grep -v "\.log$")" ]'
check "the new server is not rendering" 'curl -s -m 5 "http://127.0.0.1:$PORT/api/renders" | /usr/bin/grep -q "\"busy\":false"'

echo "== the server is proven again just before it is signalled (stop-live and swap-live call reprove_web_pid after the render ask)"
out="$(reprove_web_pid "$PIDFILE" $PORT "$P2B" 2>&1)"; rc=$?
check "the same server, its pid file unchanged: proven (exit $rc)" '[ $rc -eq 0 ]'
cp -p "$PIDFILE" "$T/pid.bak"
sed -i '' 's/^started=.*/started=Mon Jan 1 00:00:00 2001/' "$PIDFILE"
out="$(reprove_web_pid "$PIDFILE" $PORT "$P2B" 2>&1)"; rc=$?
cp -p "$T/pid.bak" "$PIDFILE"
check "its pid file now names another start time: refused, loudly (exit $rc)" '[ $rc -eq 1 ] && echo "$out" | /usr/bin/grep -q "no longer the server its pid file names"'
out="$(reprove_web_pid "$PIDFILE" $PORT 99999 2>&1)"; rc=$?
check "another pid than the one asked about: refused (exit $rc)" '[ $rc -eq 1 ]'
check "the server still runs, its pid file back" '[ "$(listener $PORT)" = "$P2B" ] && [ "$(proven_web_pid "$PIDFILE" $PORT)" = "$P2B" ]'
P2="$P2B"

echo "== a swap after .env.local changed the claude binary: the swap says the keeper refuses the new web app"
out="$(LIVE_EXTRA_ENV="$LIVE_EXTRA_ENV HARNESS_CLAUDE_BIN=/bin/echo" RESTART=1 "$HERE/swap-live.sh" $PORT "$ID" 2>&1)"; rc=$?
echo "$out" | /usr/bin/grep -m1 "refused by the running keeper"
check "swapped (exit $rc), and says so loudly with the keeper-ctl command" '[ $rc -eq 0 ] && echo "$out" | /usr/bin/grep -q "refused by the running keeper: wrong keeper: claudeBin differs" && echo "$out" | /usr/bin/grep -q "keeper-ctl.ts restart-when-idle"'
RESTART=1 "$HERE/swap-live.sh" $PORT "$ID" > /dev/null 2>&1

echo "== two swaps at once"
( RESTART=1 "$HERE/swap-live.sh" $PORT "$ID" > "$T/s1" 2>&1; echo "rc=$?" >> "$T/s1" ) &
( RESTART=1 "$HERE/swap-live.sh" $PORT "$ID" > "$T/s2" 2>&1; echo "rc=$?" >> "$T/s2" ) &
wait
ok1="$(/usr/bin/grep -c '^rc=0' "$T/s1" "$T/s2" | awk -F: '{s+=$2} END {print s}')"
check "exactly one swaps, the other refuses because of the lock" '[ "$ok1" = 1 ] && cat "$T/s1" "$T/s2" | /usr/bin/grep -q "another start, stop or swap is running on port $PORT"'
P3="$(sed -n 's/^pid=//p' "$PIDFILE")"
check "the pid file names the listener" '[ "$(listener $PORT)" = "$P3" ] && [ "$(proven_web_pid "$PIDFILE" $PORT)" = "$P3" ]'
check "no lock left behind" '[ ! -d "$BUILDS/.port-$PORT.lock" ]'

echo "== two starts at once (nothing running)"
"$HERE/stop-live.sh" $PORT > /dev/null 2>&1
check "stopped" '[ -z "$(listener $PORT)" ] && [ ! -f "$PIDFILE" ]'
( "$HERE/start-live.sh" $PORT "$ID" > "$T/a1" 2>&1; echo "rc=$?" >> "$T/a1" ) &
( "$HERE/start-live.sh" $PORT "$ID" > "$T/a2" 2>&1; echo "rc=$?" >> "$T/a2" ) &
wait
ok2="$(/usr/bin/grep -c '^rc=0' "$T/a1" "$T/a2" | awk -F: '{s+=$2} END {print s}')"
check "exactly one starts" '[ "$ok2" = 1 ]'
P4="$(sed -n 's/^pid=//p' "$PIDFILE")"
check "the pid file names the listener" '[ "$(listener $PORT)" = "$P4" ] && [ "$(proven_web_pid "$PIDFILE" $PORT)" = "$P4" ]'
check "no stray pid temp file" '! ls "$BUILDS"/run-$PORT.pid.?????? >/dev/null 2>&1'

echo "== a stale lock (its pid gone) is taken over"
mkdir "$BUILDS/.port-$PORT.lock"; echo 999999 > "$BUILDS/.port-$PORT.lock/pid"
out="$("$HERE/stop-live.sh" $PORT 2>&1)"; rc=$?
check "the stop takes it over and stops (exit $rc)" '[ $rc -eq 0 ] && echo "$out" | /usr/bin/grep -q "taking over a stale lock" && [ -z "$(listener $PORT)" ] && [ ! -d "$BUILDS/.port-$PORT.lock" ]'

echo "== after a crash: start-live with no build named starts the build that ran last"
"$HERE/start-live.sh" $PORT "$ID" > /dev/null 2>&1
P5="$(sed -n 's/^pid=//p' "$PIDFILE")"
check "running" '[ "$(listener $PORT)" = "$P5" ]'
cleanup_keep="$(cat "$PIDFILE")"
"$HERE/stop-live.sh" $PORT > /dev/null 2>&1
printf '%s\n' "$cleanup_keep" > "$PIDFILE"   # the pid file a crash leaves behind (its pid is gone)
out="$("$HERE/start-live.sh" $PORT 2>&1)"; rc=$?
check "start-live $PORT alone brings back build $ID (exit $rc)" '[ $rc -eq 0 ] && echo "$out" | /usr/bin/grep -q "starting the build $PORT ran last ($ID" && [ "$(sed -n "s/^build=//p" "$PIDFILE")" = "$ID" ]'

echo "== the app says it is rendering (a stand-in answering GET /api/renders on $PORT)"
"$HERE/stop-live.sh" $PORT > /dev/null 2>&1
cat > "$T/stand-in.py" <<'PY'
import http.server, sys
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        b = b'{"busy":true,"pid":1,"running":{"film":"synth","version":"v3","kind":"master","percent":40},"waiting":[],"said":"rendering the master of v3 (synth, 40%)"}'
        self.send_response(200); self.send_header('content-type', 'application/json'); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
http.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
PY
/usr/bin/python3 "$T/stand-in.py" $PORT & SI=$!
for i in $(seq 50); do [ -n "$(listener $PORT)" ] && break; sleep 0.1; done
said="$(render_busy $PORT "$SI")"; rc=$?
check "render_busy reads it: busy, in its words ($said)" '[ $rc -eq 0 ] && [ "$said" = "rendering the master of v3 (synth, 40%)" ]'
out="$(check_no_render $PORT "$SI" swap 2>&1)"; rc=$?
check "check_no_render refuses without FORCE" '[ $rc -eq 1 ] && echo "$out" | /usr/bin/grep -q "busy: rendering the master of v3"'
out="$(FORCE=1 check_no_render $PORT "$SI" swap 2>&1)"; rc=$?
check "and lets it through with FORCE=1, loudly" '[ $rc -eq 0 ] && echo "$out" | /usr/bin/grep -q "FORCE=1: the swap cuts"'
# the stand-in by its own pid ($!: /usr/bin/python3 execs the real Python in the same pid), its command line checked
if proc_cmd "$SI" | /usr/bin/grep -qF "$T/stand-in.py $PORT"; then kill "$SI"; wait "$SI" 2>/dev/null; else echo "stand-in pid $SI not recognised: $(proc_cmd "$SI")"; fi

echo "== the app does not answer GET /api/renders (a stand-in that accepts and never answers)"
cat > "$T/mute.py" <<'PY'
import http.server, sys, time
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self): time.sleep(30)
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
PY
/usr/bin/python3 "$T/mute.py" $PORT & MU=$!
for i in $(seq 50); do [ -n "$(listener $PORT)" ] && break; sleep 0.1; done
said="$(RENDERS_ASK_SECS="1 2" render_busy $PORT "$MU")"; rc=$?
check "render_busy cannot tell, and says the server did not answer (rc $rc: $said)" '[ $rc -eq 2 ] && echo "$said" | /usr/bin/grep -q "did not answer GET /api/renders (asked for 1 s, then 2 s)" && ! echo "$said" | /usr/bin/grep -q "no render is running"'
out="$(RENDERS_ASK_SECS="1 1" check_no_render $PORT "$MU" swap 2>&1)"; rc=$?
check "check_no_render refuses without FORCE" '[ $rc -eq 1 ] && echo "$out" | /usr/bin/grep -q "not doing the swap: the server did not answer"'
out="$(FORCE=1 RENDERS_ASK_SECS="1 1" check_no_render $PORT "$MU" swap 2>&1)"; rc=$?
check "and goes ahead with FORCE=1, loudly" '[ $rc -eq 0 ] && echo "$out" | /usr/bin/grep -q "FORCE=1: doing the swap without knowing about renders"'
if proc_cmd "$MU" | /usr/bin/grep -qF "$T/mute.py $PORT"; then kill "$MU"; wait "$MU" 2>/dev/null; else echo "mute stand-in pid $MU not recognised: $(proc_cmd "$MU")"; fi

echo "== an ffmpeg orphaned by a KILLed parent (the server KILLed before it could end it)"
cat > "$T/parent.cjs" <<'JS'
const { spawn } = require('node:child_process');
const ff = spawn(process.env.FFMPEG, ['-hide_banner', '-nostdin', '-f', 'lavfi', '-i', 'testsrc2=s=320x240:r=24', '-t', '600', '-progress', 'pipe:1', '-f', 'null', '-'], { stdio: ['ignore', 'pipe', 'pipe'] });
ff.stdout.resume(); ff.stderr.resume();
const sl = spawn('/bin/sleep', ['120'], { stdio: 'ignore' });
console.log(`${ff.pid} ${sl.pid}`);
setInterval(() => {}, 1000);
JS
"$NODE_BIN/node" "$T/parent.cjs" "$T" > "$T/parent.out" & NP=$!
for i in $(seq 50); do [ -s "$T/parent.out" ] && break; sleep 0.1; done
read -r OFF OSL < "$T/parent.out"
FF_KIDS=""; note_ffmpeg_children "$NP" > /dev/null
check "the ffmpeg child is noted, the sleep is not ($FF_KIDS)" '[ "${FF_KIDS%%|*}" = "$OFF" ] && ! printf "%s" "$FF_KIDS" | /usr/bin/grep -q "^$OSL|"'
if proc_cmd "$NP" | /usr/bin/grep -qF "$T/parent.cjs"; then kill -KILL "$NP"; wait "$NP" 2>/dev/null; fi
sleep 0.5
check "after the parent is KILLed, ffmpeg $OFF runs on as an orphan" 'ps -p "$OFF" >/dev/null 2>&1 && [ "$(ps -p "$OFF" -o ppid= | tr -d " ")" = 1 ]'
out="$(end_ffmpeg_left "$NP" 2>&1)"; rc=$?
check "end_ffmpeg_left ends it by its pid (exit $rc)" '[ $rc -eq 0 ] && ! ps -p "$OFF" >/dev/null 2>&1 && echo "$out" | /usr/bin/grep -q "ffmpeg pid $OFF outlived its server pid $NP; TERM"'
check "the parent's other child (sleep $OSL) is untouched" 'ps -p "$OSL" >/dev/null 2>&1'
if proc_cmd "$OSL" | /usr/bin/grep -qx "/bin/sleep 120"; then kill "$OSL"; fi

echo "== what a build keeps"
check "no build cache in the build (cache/turbopack)" '[ ! -d "$BUILDS/$ID/cache/turbopack" ]'
check "no trace lists a file of harness/" '! find "$BUILDS/$ID/server" -name "*.nft.json" -print0 | xargs -0 /usr/bin/grep -l "\.\./harness/" >/dev/null 2>&1'

echo
echo "$((n - bad)) of $n checks passed"
[ $bad -eq 0 ]
