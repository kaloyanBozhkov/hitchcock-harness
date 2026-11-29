# Shared by build-live.sh, start-live.sh and swap-live.sh (docs/built-app.md). Sourced, not run.
# Every process these scripts stop is one they started: its pid is in a pid file written at its start, together with
# its start time; before any signal the pid must be alive, have that start time, be a node process of this folder's
# next, and (for a web server) listen on its port. Nothing is ever stopped by name or pattern.

set -u
# ps prints start times in the shell's locale ("Sun Nov 29 03:28:42 2026" under C, "Sun 29 Nov 03:28:42 2026" under
# en_GB, for one): the pid files and every check use C, whatever shell runs the scripts. Servers get their
# own locale from clean_env (env -i), so this changes nothing for them.
export LC_ALL=C
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
BUILDS="$ROOT/.next/builds"
# macOS only (lsof, ps -o lstart, stat -f, the user's temp folder by getconf), as the app itself is.
LOGDIR="${HARNESS_LOG_DIR:-$HOME/Library/Logs/hitchcock-harness}"
# The node the servers run on: HARNESS_NODE_BIN (its folder), else the node on the PATH of the shell running the script.
NODE_BIN="${HARNESS_NODE_BIN:-}"
if [ -z "$NODE_BIN" ]; then NODE_BIN="$(command -v node 2>/dev/null)" && NODE_BIN="$(dirname "$NODE_BIN")"; fi
if [ -z "$NODE_BIN" ] || [ ! -x "$NODE_BIN/node" ]; then
  echo "no node found: put node on the PATH, or set HARNESS_NODE_BIN to the folder that holds it" >&2; exit 2
fi
export PATH="$NODE_BIN:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
mkdir -p "$BUILDS" "$LOGDIR"

say() { printf '%s %s\n' "$(date '+%H:%M:%S')" "$*"; }
loud() { printf '\n%s\n%s !!! %s\n%s\n\n' '!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!' "$(date '+%H:%M:%S')" "$*" '!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!' >&2; }
now_ms() { perl -MTime::HiRes=time -e 'printf "%d\n", time()*1000'; }

# A clean environment for the servers (nothing of the calling shell leaks in but these), as arguments for env -i.
# The app's own settings come from .env.local, which Next reads at start.
clean_env() {
  local me; me="${USER:-$(id -un)}"
  printf '%s\n' "HOME=$HOME" "USER=$me" "LOGNAME=${LOGNAME:-$me}" "SHELL=${SHELL:-/bin/zsh}" "LANG=${LANG:-en_US.UTF-8}" \
    "TMPDIR=$(getconf DARWIN_USER_TEMP_DIR)" \
    "PATH=$NODE_BIN:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:$HOME/.local/bin"
}

# The pid listening on a TCP port of 127.0.0.1, or nothing.
listener() { lsof -nP -iTCP:"$1" -sTCP:LISTEN -t 2>/dev/null | head -1; }

# Answers HTTP at all within 2 s (any status): the port is serving.
answers() { curl -s -o /dev/null -m 2 -w '%{http_code}' "http://127.0.0.1:$1${2:-/}" 2>/dev/null | /usr/bin/grep -qv '^000$'; }

# The HTTP status of a GET.
status_of() { curl -s -o /dev/null -m "${3:-30}" -w '%{http_code}' "http://127.0.0.1:$1$2" 2>/dev/null; }

proc_start() { LC_ALL=C ps -p "$1" -o lstart= 2>/dev/null | sed 's/  */ /g;s/^ //;s/ $//'; }
# Does pid $1 still have the start time $2 written in its pid file? A pid file written before the locale was fixed
# (by a run from a shell in another locale) holds the en_GB form: that form is accepted too, for the same instant.
same_start() {
  local now; now="$(proc_start "$1")"
  [ -n "$now" ] || return 1
  [ "$now" = "$2" ] && return 0
  [ "$(LC_ALL=en_GB.UTF-8 ps -p "$1" -o lstart= 2>/dev/null | sed 's/  */ /g;s/^ //;s/ $//')" = "$2" ]
}
proc_cmd() { ps -p "$1" -o command= 2>/dev/null; }
proc_cwd() { lsof -a -p "$1" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' | head -1; }

# The web server a pid file names, proven: alive, same start time, a next server whose working folder is $ROOT,
# and (when a port is given) the one listening on it. Prints the pid, or nothing and says why on stderr.
proven_web_pid() {
  local file="$1" port="${2:-}" pid started cmd cwd
  [ -f "$file" ] || { echo "no pid file $file" >&2; return 1; }
  pid="$(sed -n 's/^pid=//p' "$file")"; started="$(sed -n 's/^started=//p' "$file")"
  case "$pid" in ''|*[!0-9]*) echo "pid file $file has no pid" >&2; return 1;; esac
  if ! ps -p "$pid" >/dev/null 2>&1; then echo "pid $pid (from $file) is not running" >&2; return 1; fi
  if ! same_start "$pid" "$started"; then echo "pid $pid is running but started at $(proc_start "$pid"), not $started: another process" >&2; return 1; fi
  cmd="$(proc_cmd "$pid")"
  case "$cmd" in *next-server*|*node_modules/.bin/next\ start*) ;; *) echo "pid $pid is not a next server: $cmd" >&2; return 1;; esac
  cwd="$(proc_cwd "$pid")"
  if [ "$cwd" != "$ROOT" ]; then echo "pid $pid works in $cwd, not $ROOT" >&2; return 1; fi
  if [ -n "$port" ] && [ "$(listener "$port")" != "$pid" ]; then echo "pid $pid does not listen on $port (listener: $(listener "$port"))" >&2; return 1; fi
  echo "$pid"
}

# TERM a proven pid, wait up to $2 s for it to go; KILL the same pid (start time checked again) if it stays.
stop_pid() {
  local pid="$1" wait="${2:-20}" started i
  started="$(proc_start "$pid")"
  [ -n "$started" ] || return 0
  kill -TERM "$pid" 2>/dev/null || true
  for ((i = 0; i < wait * 10; i++)); do ps -p "$pid" >/dev/null 2>&1 || return 0; sleep 0.1; done
  if [ "$(proc_start "$pid")" = "$started" ]; then
    say "pid $pid did not stop on TERM in ${wait} s; KILL"
    kill -KILL "$pid" 2>/dev/null || true
    sleep 0.5
  fi
  ! ps -p "$pid" >/dev/null 2>&1
}

# `next start` on TERM stops listening at once but then waits for every open request to end, and a page's event
# streams never end: so it can linger for as long as a browser stays open. This TERMs a proven pid and returns as soon
# as nothing listens on its port (or it exited), within $3 s (default 10). Prints the start time it saw.
term_until_port_free() {
  local pid="$1" port="$2" secs="${3:-10}" i
  kill -TERM "$pid" 2>/dev/null || true
  for ((i = 0; i < secs * 10; i++)); do
    ps -p "$pid" >/dev/null 2>&1 || return 0
    [ "$(listener "$port")" != "$pid" ] && return 0
    sleep 0.1
  done
  return 1
}

# After term_until_port_free: give the old pid $3 s (default 5) to finish its last requests, then KILL it if it is
# still the same process (start time $2), which cuts its open streams so the pages reconnect to the new server.
finish_old() {
  local pid="$1" started="$2" grace="${3:-5}" i
  for ((i = 0; i < grace * 10; i++)); do ps -p "$pid" >/dev/null 2>&1 || return 0; sleep 0.1; done
  if [ "$(proc_start "$pid")" = "$started" ]; then
    note_ffmpeg_children "$pid"
    say "pid $pid still holds open streams after ${grace} s; KILL (the pages reconnect to the new server)"
    kill -KILL "$pid" 2>/dev/null || true
    sleep 0.3
  fi
  ! ps -p "$pid" >/dev/null 2>&1
}

# Starts `next start` on a build, detached in its own session, from $ROOT, with the clean env plus the build's own
# variables and any extra K=V words in $LIVE_EXTRA_ENV (tests: HARNESS_KEEPER=1 HARNESS_ALMA_DRYRUN=1 HARNESS_DIR=…).
# Writes the pid file. Args: build id, port, log file, pid file. Prints the pid.
launch_web() {
  local id="$1" port="$2" log="$3" pidfile="$4" pid i
  local dist=".next/builds/$id"
  [ -f "$ROOT/$dist/BUILD_ID" ] || { echo "build $id has no BUILD_ID in $ROOT/$dist" >&2; return 1; }
  local envs=()
  while IFS= read -r l; do envs+=("$l"); done < <(clean_env)
  envs+=("HARNESS_DIST=$dist" "HARNESS_KEEPER_BUNDLE=$ROOT/$dist/keeper/keeper.cjs")
  # shellcheck disable=SC2206
  [ -n "${LIVE_EXTRA_ENV:-}" ] && envs+=(${LIVE_EXTRA_ENV})
  printf '\n===== %s next start on %s (build %s) =====\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$port" "$id" >> "$log"
  cd "$ROOT" || return 1
  # perl: a new session (no terminal, not in the caller's process group), then exec env, then exec node: one pid.
  perl -MPOSIX=setsid -e 'setsid(); exec @ARGV or die "exec: $!"' \
    env -i "${envs[@]}" "$NODE_BIN/node" "$ROOT/node_modules/.bin/next" start -H 127.0.0.1 -p "$port" \
    >> "$log" 2>&1 < /dev/null &
  pid=$!
  for ((i = 0; i < 20; i++)); do [ -n "$(proc_start "$pid")" ] && break; sleep 0.05; done
  # written whole under a name of this run's own, then moved into place
  local tmp; tmp="$(mktemp "$pidfile.XXXXXX")" || return 1
  printf 'pid=%s\nstarted=%s\nport=%s\nbuild=%s\nlog=%s\n' "$pid" "$(proc_start "$pid")" "$port" "$id" "$log" > "$tmp"
  mv "$tmp" "$pidfile"
  echo "$pid"
}

# Waits until a port answers GET $3 with 200 (default /), for up to $2 s. Returns 0 when it does; gives up at once
# when the server's pid ($4, optional) has exited.
wait_200() {
  local port="$1" secs="$2" path="${3:-/}" pid="${4:-}" i
  for ((i = 0; i < secs * 4; i++)); do
    [ "$(status_of "$port" "$path" 5)" = "200" ] && return 0
    if [ -n "$pid" ] && ! ps -p "$pid" >/dev/null 2>&1; then echo "pid $pid exited" >&2; return 1; fi
    sleep 0.25
  done
  return 1
}

# The builds that are ready, newest first.
ready_builds() { ls -1t "$BUILDS" 2>/dev/null | while read -r d; do [ -f "$BUILDS/$d/READY" ] && echo "$d"; done; }

# The build ids a running server of this folder uses (their pid files, proven alive).
builds_in_use() {
  local f
  for f in "$BUILDS"/run-*.pid; do
    [ -f "$f" ] || continue
    if proven_web_pid "$f" >/dev/null 2>&1; then sed -n 's/^build=//p' "$f"; fi
  done
}

# ---- one start, stop or swap per port at a time
# A lock folder .next/builds/.port-<port>.lock holding the pid of the script that took it. swap-live.sh takes it for
# its whole run and the start-live.sh it calls inherits it (LIVE_LOCK_OWNER). A lock whose pid is gone, or is no longer
# one of these scripts, is stale and taken over. Released when the script exits.
take_port_lock() {
  local port="$1" lock="$BUILDS/.port-$1.lock" other
  if [ -n "${LIVE_LOCK_OWNER:-}" ] && [ "$(cat "$lock/pid" 2>/dev/null)" = "$LIVE_LOCK_OWNER" ]; then return 0; fi
  if ! mkdir "$lock" 2>/dev/null; then
    other="$(cat "$lock/pid" 2>/dev/null)"
    case "$other" in ''|*[!0-9]*) other="";; esac
    if [ -n "$other" ] && proc_cmd "$other" | /usr/bin/grep -qE '(start|stop|swap)-live\.sh'; then
      loud "another start, stop or swap is running on port $port (pid $other: $(proc_cmd "$other")); wait for it to end"
      return 1
    fi
    say "taking over a stale lock for port $port (pid ${other:-none} is gone)"
    rm -rf "$lock"; mkdir "$lock" 2>/dev/null || { loud "could not take the lock $lock"; return 1; }
  fi
  echo $$ > "$lock/pid"
  PORT_LOCK="$lock"
  export LIVE_LOCK_OWNER=$$
  trap release_port_lock EXIT
}
release_port_lock() {
  [ -n "${PORT_LOCK:-}" ] && [ "$(cat "$PORT_LOCK/pid" 2>/dev/null)" = "$$" ] && rm -rf "$PORT_LOCK"
  PORT_LOCK=""
}

# ---- logs: a size cap, applied by the scripts when a server starts (no launchd, nothing in the background)
# Above $LOG_MAX_MB (default 20) the log is copied to <name>.prev.log (replacing the one before) and emptied in place.
# Emptied, not moved: the processes that write it (a server still draining, the keeper) opened it for appending, so
# they keep writing to it, from its new start. A few lines written in the instant between copy and emptying can be lost.
rotate_log() {
  local f="$1" max=$(( ${LOG_MAX_MB:-20} * 1024 * 1024 )) size prev
  [ -f "$f" ] || return 0
  size="$(stat -f %z "$f" 2>/dev/null || echo 0)"
  [ "$size" -gt "$max" ] || return 0
  prev="${f%.log}.prev.log"
  cp -p "$f" "$prev" && : > "$f" && say "log $f was $(( size / 1024 / 1024 )) MB: moved to $prev, started fresh"
}

# The value of NAME in $LIVE_EXTRA_ENV (tests), or nothing.
extra_env_value() {
  local w
  for w in ${LIVE_EXTRA_ENV:-}; do case "$w" in "$1="*) printf '%s\n' "${w#*=}"; return 0;; esac; done
  return 1
}
# The data folder the servers of these scripts use: HARNESS_DIR from $LIVE_EXTRA_ENV, else this folder's harness/.
harness_dir() { extra_env_value HARNESS_DIR || echo "$ROOT/harness"; }
# The keeper's log for these servers (protocol.ts keeperPaths): HARNESS_KEEPER_LOG, else keeper.log for the real
# harness/ folder; a test's own HARNESS_DIR has a log of its own that these scripts leave alone.
keeper_log() {
  extra_env_value HARNESS_KEEPER_LOG && return 0
  extra_env_value HARNESS_DIR >/dev/null && return 1
  echo "$LOGDIR/keeper.log"
}

# ---- renders: a server's renders end with it (their queue is in its memory, their ffmpeg are its children, which it
#      ends itself on TERM; the scripts check that none is left, below)
# The scratch folders of renders a server pid ran: <harness>/render-tmp/<film>-<version>-<kind>-<pid>-<ms> (render.ts).
render_scratch_of() {
  local pid="$1" d
  for d in "$(harness_dir)/render-tmp/"*"-$pid-"[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]; do
    [ -d "$d" ] && printf '%s\n' "$d"
  done
  return 0
}
# Is the server (pid $2) on port $1 rendering, or holding renders in its queue? Asks GET /api/renders (read-only),
# 5 s, then once more with 15 s if it did not answer (a busy server; RENDERS_ASK_SECS="5 15" for tests). A build
# from before that route answers 404, and then only its scratch folders tell. Prints what it found in words.
# Returns 0 when busy, 1 when not, 2 when it cannot tell (no answer, or an error answer, and no scratch folder).
render_busy() {
  local port="$1" pid="$2" body="" code="" said scratch t
  for t in ${RENDERS_ASK_SECS:-5 15}; do
    body="$(curl -s -m "$t" -w '\n%{http_code}' "http://127.0.0.1:$port/api/renders" 2>/dev/null)"
    code="$(printf '%s\n' "$body" | tail -1)"; body="$(printf '%s\n' "$body" | sed '$d')"
    [ -n "$code" ] && [ "$code" != "000" ] && break
  done
  scratch="$(render_scratch_of "$pid")"
  if [ "$code" = "200" ] && printf '%s' "$body" | /usr/bin/grep -q '"busy":true'; then
    said="$(printf '%s' "$body" | sed -n 's/.*"said":"\([^"]*\)".*/\1/p')"
    echo "${said:-a render is queued or running}"; return 0
  fi
  if [ -n "$scratch" ]; then
    echo "a render is running: its scratch folder $(basename "$(printf '%s\n' "$scratch" | head -1)") is in $(harness_dir)/render-tmp"; return 0
  fi
  case "$code" in
    200) if printf '%s' "$body" | /usr/bin/grep -q '"busy":false'; then echo "no render queued or running"; return 1; fi
      echo "GET /api/renders answered 200 without saying busy or not, so it is not known whether a render is queued or running"; return 2;;
    404) echo "this build has no GET /api/renders (it answered 404); no scratch folder of pid $pid in render-tmp, so no render is running (a queued one would not show)"; return 1;;
    ''|000) echo "the server did not answer GET /api/renders (asked for $(printf '%s' "${RENDERS_ASK_SECS:-5 15}" | sed 's/ / s, then /') s), so it is not known whether a render is queued or running (no scratch folder of pid $pid shows one running)"; return 2;;
    *) echo "GET /api/renders answered $code, so it is not known whether a render is queued or running (no scratch folder of pid $pid shows one running)"; return 2;;
  esac
}
# Proves again, just before a stop or swap signals it, that pid $3 is still the server the pid file $1 names on port
# $2 (same start time, still the listener): the render ask before it can take up to 20 s. Returns 1, loudly, if not.
reprove_web_pid() {
  local again; again="$(proven_web_pid "$1" "$2")"
  [ "$again" = "$3" ] && return 0
  loud "pid $3 on $2 is no longer the server its pid file names (${again:-none now}); nothing was stopped"
  return 1
}
# Refuses (returns 1, loudly) when the server on the port is rendering, or when that cannot be told, unless FORCE=1.
# Args: port, pid, what the caller is about to do ("swap", "stop").
check_no_render() {
  local port="$1" pid="$2" what="$3" said rc
  said="$(render_busy "$port" "$pid")"; rc=$?
  case "$rc" in
    1) say "renders on $port: $said"; return 0;;
    0)
      if [ "${FORCE:-}" = "1" ]; then
        loud "FORCE=1: the $what cuts what pid $pid on $port is doing: $said. The render is lost; ask for it again on the Edit page."
        return 0
      fi
      loud "not doing the $what: pid $pid on $port is busy: $said. A $what would cut it (the render is lost, the Edit page then shows none). Wait for it to end (the Edit page shows it), or run again with FORCE=1 to cut it."
      return 1;;
    *)
      if [ "${FORCE:-}" = "1" ]; then
        loud "FORCE=1: doing the $what without knowing about renders: $said. A render running there is lost."
        return 0
      fi
      loud "not doing the $what: $said. Look at the Edit page of the film being worked on and run again; or run with FORCE=1 to go ahead (a render running there would be lost)."
      return 1;;
  esac
}

# ---- a stopped server's ffmpeg (a render cut by FORCE=1, or one asked for in the second before the stop)
# The web app ends its own render's ffmpeg on TERM (render.ts stopRendersOnTerm). These check it, and finish the job
# if the server was KILLed first. note_ffmpeg_children records, while the server still runs, every ffmpeg whose parent
# is that exact pid, with its start time. end_ffmpeg_left, once the server has ended, TERMs (then KILLs) each recorded
# pid that is still running, only if it still has that start time, is still an ffmpeg, and its parent is still the
# server or, orphaned, launchd (pid 1). Never by name: only pids read as children of the proven server pid.
FF_KIDS=""   # lines "pid|start time"
note_ffmpeg_children() {
  local server="$1" pid ppid comm st
  while read -r pid ppid comm; do
    [ "$ppid" = "$server" ] || continue
    [ "$(basename "$comm")" = "ffmpeg" ] || continue
    st="$(proc_start "$pid")"; [ -n "$st" ] || continue
    printf '%s\n' "$FF_KIDS" | /usr/bin/grep -qxF "$pid|$st" && continue
    FF_KIDS="${FF_KIDS:+$FF_KIDS$'\n'}$pid|$st"
    say "ffmpeg pid $pid is a child of pid $server (a render)"
  done < <(ps -A -o pid=,ppid=,comm=)
}
# Is pid $1 still the ffmpeg recorded with start time $2 as a child of server pid $3?
is_noted_ffmpeg() {
  local ppid
  [ "$(proc_start "$1")" = "$2" ] || return 1
  [ "$(basename "$(ps -p "$1" -o comm= 2>/dev/null)")" = "ffmpeg" ] || return 1
  ppid="$(ps -p "$1" -o ppid= 2>/dev/null | tr -d ' ')"
  [ "$ppid" = "$3" ] || [ "$ppid" = "1" ]
}
# The noted ffmpeg still running, as "pid|start" lines.
noted_ffmpeg_left() {
  local pid st
  [ -n "$FF_KIDS" ] || return 0
  while IFS='|' read -r pid st; do
    [ -n "$pid" ] && is_noted_ffmpeg "$pid" "$st" "$1" && printf '%s|%s\n' "$pid" "$st"
  done <<< "$FF_KIDS"
  return 0
}
# After server pid $1 has ended: none of its ffmpeg may run on. Returns 1 (loudly) if one is still there after KILL.
end_ffmpeg_left() {
  local server="$1" left pid st i
  [ -n "$FF_KIDS" ] || return 0
  ps -p "$server" >/dev/null 2>&1 && return 0
  left="$(noted_ffmpeg_left "$server")"
  if [ -z "$left" ]; then say "no ffmpeg of pid $server is left (the app ended its render's ffmpeg itself)"; FF_KIDS=""; return 0; fi
  while IFS='|' read -r pid st; do
    [ -n "$pid" ] || continue
    say "ffmpeg pid $pid outlived its server pid $server; TERM (same pid, start time checked)"
    kill -TERM "$pid" 2>/dev/null || true
  done <<< "$left"
  for ((i = 0; i < 50; i++)); do [ -z "$(noted_ffmpeg_left "$server")" ] && break; sleep 0.1; done
  left="$(noted_ffmpeg_left "$server")"
  while IFS='|' read -r pid st; do
    [ -n "$pid" ] || continue
    say "ffmpeg pid $pid did not stop on TERM in 5 s; KILL (same pid, start time checked)"
    kill -KILL "$pid" 2>/dev/null || true
  done <<< "$left"
  sleep 0.3
  left="$(noted_ffmpeg_left "$server")"
  if [ -n "$left" ]; then loud "ffmpeg of pid $server still running after TERM and KILL: $(printf '%s' "$left" | cut -d'|' -f1 | tr '\n' ' ')"; return 1; fi
  say "no ffmpeg of pid $server is left"
  FF_KIDS=""
}
# After a server pid has ended: removes the scratch folders of the renders it was running (partial files, which can
# be gigabytes). Only for a pid that is no longer running.
clear_render_scratch() {
  local pid="$1" d
  ps -p "$pid" >/dev/null 2>&1 && return 0
  while IFS= read -r d; do
    [ -n "$d" ] || continue
    say "removing the scratch folder of a render cut by the stop: $d"
    rm -rf "$d"
  done < <(render_scratch_of "$pid")
}

# ---- after a start: can the web app talk to the keeper? (read-only; the swap does not fail on it)
# A keeper keeps the environment it was started with. If .env.local changed HARNESS_CLAUDE_BIN or HARNESS_FILM_REPO,
# the new web app no longer matches it and is refused ("wrong keeper") until the keeper restarts (docs/built-app.md).
keeper_report() {
  local port="$1" k
  k="$(curl -s -m 20 "http://127.0.0.1:$port/api/keeper" 2>/dev/null)"
  case "$k" in
    *'"on":false'*) say "keeper: off (HARNESS_KEEPER is not set for this server)";;
    *'wrong keeper'*) loud "the web app on $port is refused by the running keeper: $(printf '%s' "$k" | sed -n 's/.*"error":"\([^"]*\)".*/\1/p'). Alma cannot be reached until the keeper restarts: npx tsx scripts/keeper-ctl.ts restart-when-idle (docs/built-app.md, What needs a swap)";;
    *'"reachable":false'*) loud "the web app on $port cannot reach the keeper: $k";;
    *'"on":true'*) say "keeper: on, pid $(printf '%s' "$k" | /usr/bin/grep -o '"pid":[0-9]*' | head -1 | /usr/bin/grep -o '[0-9]*$')";;
    *) say "keeper: GET /api/keeper answered: ${k:-nothing}";;
  esac
}
