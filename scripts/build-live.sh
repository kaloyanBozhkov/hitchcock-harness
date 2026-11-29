#!/bin/bash
# scripts/build-live.sh — build this folder's code into its own folder, check it, mark it ready (docs/built-app.md).
#
#   scripts/build-live.sh            build HEAD into .next/builds/<commit>-<time>/, smoke-check it on 8982, mark ready
#   SMOKE_PORT=8983 scripts/build-live.sh
#
# Never touches a running server: the build goes into a new folder, the smoke server runs on a side port with its own
# temporary data folder and a dry-run keeper, and is stopped by its own pid. Prints the build id on the last line.
# Keeps the 3 newest ready builds (and any build a running server uses); removes the rest.
source "$(dirname "$0")/live-lib.sh"
SMOKE_PORT="${SMOKE_PORT:-8982}"
KEEP="${KEEP_BUILDS:-3}"

# ---- one build at a time
LOCK="$BUILDS/.build.lock"
if ! mkdir "$LOCK" 2>/dev/null; then
  other="$(cat "$LOCK/pid" 2>/dev/null)"
  if [ -n "$other" ] && ps -p "$other" -o command= 2>/dev/null | /usr/bin/grep -q 'build-live'; then
    say "another build is running (pid $other); not starting a second one"; exit 1
  fi
  say "taking over a stale build lock (pid ${other:-none} is gone)"
  rm -rf "$LOCK"; mkdir "$LOCK" || exit 1
fi
echo $$ > "$LOCK/pid"

SMOKE_DIR=""
SMOKE_PID=""
cleanup() {
  if [ -n "$SMOKE_PID" ] && [ -f "$BUILDS/smoke-$SMOKE_PORT.pid" ]; then
    p="$(proven_web_pid "$BUILDS/smoke-$SMOKE_PORT.pid" 2>/dev/null)" && stop_pid "$p" 15
    rm -f "$BUILDS/smoke-$SMOKE_PORT.pid"
  fi
  stop_smoke_keeper
  [ -n "$SMOKE_DIR" ] && rm -rf "$SMOKE_DIR"
  [ -f "$BUILDS/.next-env.d.ts.saved" ] && cp -p "$BUILDS/.next-env.d.ts.saved" "$ROOT/next-env.d.ts" && rm -f "$BUILDS/.next-env.d.ts.saved"
  rm -rf "$LOCK"
}
# The smoke server's keeper (dry run, temporary folder): proven by its lock file and its command line, then TERM.
stop_smoke_keeper() {
  [ -n "$SMOKE_DIR" ] && [ -f "$SMOKE_DIR/keeper-dryrun.json" ] || return 0
  local kp
  kp="$(/usr/bin/grep -o '"pid": *[0-9]*' "$SMOKE_DIR/keeper-dryrun.json" | /usr/bin/grep -o '[0-9]*$')"
  [ -n "$kp" ] || return 0
  if proc_cmd "$kp" | /usr/bin/grep -qF "hitchcock-harness-keeper $SMOKE_DIR dryrun"; then stop_pid "$kp" 10; fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM

cd "$ROOT" || exit 1
COMMIT="$(git rev-parse --short HEAD)"
DIRTY="$(git status --porcelain --untracked-files=no | head -1)"
ID="$COMMIT-$(date '+%Y%m%d-%H%M%S')"
DIST=".next/builds/$ID"
LOG="$BUILDS/$ID.build.log"
say "build $ID (commit $(git log -1 --format='%h %s' | cut -c1-90))${DIRTY:+ — the folder has uncommitted changes to tracked files}"

# ---- next build into its own folder, type-checked against a copy of tsconfig.json (Next adds the folder's types to
#      the tsconfig it uses; the real one must not change under a running next dev). next-env.d.ts is put back after.
cp tsconfig.json tsconfig.build-live.json
[ -f next-env.d.ts ] && cp -p next-env.d.ts "$BUILDS/.next-env.d.ts.saved"
envs=(); while IFS= read -r l; do envs+=("$l"); done < <(clean_env)
t0="$(now_ms)"
if ! env -i "${envs[@]}" HARNESS_DIST="$DIST" HARNESS_TSCONFIG=tsconfig.build-live.json NEXT_TELEMETRY_DISABLED=1 \
    "$NODE_BIN/node" node_modules/.bin/next build > "$LOG" 2>&1; then
  loud "next build failed for $ID — nothing changed; the log: $LOG"
  tail -40 "$LOG" >&2
  exit 1
fi
build_ms=$(( $(now_ms) - t0 ))
say "next build done in $((build_ms / 1000)) s"
# The build's own cache (cache/turbopack, about 280 MB) serves only a later build of the same folder, and every build
# gets a new folder: removed before the smoke check, which so proves the server runs without it. `next start` makes
# cache/ again for what it needs at run time (images, fetches).
rm -rf "${DIST:?}/cache"

# ---- the keeper, bundled from the same source as the pages (src/server/keeper/client.ts uses it through
#      HARNESS_KEEPER_BUNDLE, set by start-live.sh)
mkdir -p "$DIST/keeper"
if ! node_modules/.bin/esbuild src/server/keeper/main.ts --bundle --platform=node --format=cjs --target=node22 \
    --tsconfig=tsconfig.json --outfile="$DIST/keeper/keeper.cjs" --log-level=error >> "$LOG" 2>&1; then
  loud "bundling the keeper failed for $ID; the log: $LOG"; exit 1
fi
printf '{"id":"%s","commit":"%s","dirty":%s,"builtAt":"%s","buildMs":%s}\n' "$ID" "$(git rev-parse HEAD)" \
  "$([ -n "$DIRTY" ] && echo true || echo false)" "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$build_ms" > "$DIST/HARNESS_BUILD.json"

# ---- smoke check on a side port: its own data folder, a dry-run keeper from the bundle, GETs only
if [ -n "$(listener "$SMOKE_PORT")" ]; then loud "port $SMOKE_PORT is taken (pid $(listener "$SMOKE_PORT")); set SMOKE_PORT to a free one"; exit 1; fi
SMOKE_DIR="$(mktemp -d "${TMPDIR:-/tmp}/hh-smoke.XXXXXX")"; SMOKE_DIR="$(cd "$SMOKE_DIR" && pwd -P)"
SMOKE_LOG="$BUILDS/$ID.smoke.log"
SMOKE_PID="$(LIVE_EXTRA_ENV="HARNESS_KEEPER=1 HARNESS_ALMA_DRYRUN=1 HARNESS_DIR=$SMOKE_DIR HARNESS_KEEPER_LOG=$SMOKE_DIR/keeper.log" \
  launch_web "$ID" "$SMOKE_PORT" "$SMOKE_LOG" "$BUILDS/smoke-$SMOKE_PORT.pid")" || { loud "the smoke server did not start"; exit 1; }
fail() { loud "smoke check of $ID failed: $*  (server log: $SMOKE_LOG)"; tail -30 "$SMOKE_LOG" >&2; exit 1; }
wait_200 "$SMOKE_PORT" 60 / "$SMOKE_PID" || fail "GET / did not answer 200 within 60 s"
[ "$(listener "$SMOKE_PORT")" = "$SMOKE_PID" ] || fail "port $SMOKE_PORT is not served by the pid it started ($SMOKE_PID)"
FILM="$(curl -s -m 60 "http://127.0.0.1:$SMOKE_PORT/api/films" | /usr/bin/grep -o '"slug":"[a-z0-9-]*"' | head -1 | sed 's/.*:"//;s/"$//')"
# a studio with no film yet: the film pages are left out of the check
FILMPAGES=(); [ -n "$FILM" ] && FILMPAGES=("/films/$FILM" "/films/$FILM/edit" "/api/films/$FILM/state")
for p in ${FILMPAGES[@]+"${FILMPAGES[@]}"} "/settings"; do
  s="$(status_of "$SMOKE_PORT" "$p" 60)"; [ "$s" = "200" ] || fail "GET $p answered $s"
done
k="$(curl -s -m 20 "http://127.0.0.1:$SMOKE_PORT/api/keeper")"
echo "$k" | /usr/bin/grep -q '"on":true' || fail "GET /api/keeper: $k"
kp="$(echo "$k" | /usr/bin/grep -o '"pid":[0-9]*' | head -1 | /usr/bin/grep -o '[0-9]*$')"
proc_cmd "$kp" | /usr/bin/grep -qF "$SMOKE_DIR/keeper/keeper.cjs hitchcock-harness-keeper $SMOKE_DIR dryrun" || fail "the keeper (pid $kp) is not the smoke folder's: $(proc_cmd "$kp")"
cmp -s "$SMOKE_DIR/keeper/keeper.cjs" "$DIST/keeper/keeper.cjs" || fail "the keeper did not start from the build's bundle"
say "smoke check passed on $SMOKE_PORT: /, ${FILM:+/films/$FILM, its Edit page, its state, }/settings, /api/keeper (dry-run keeper pid $kp from the build's bundle)"
p="$(proven_web_pid "$BUILDS/smoke-$SMOKE_PORT.pid" "$SMOKE_PORT")" && stop_pid "$p" 15 || fail "could not stop the smoke server $SMOKE_PID"
rm -f "$BUILDS/smoke-$SMOKE_PORT.pid"; SMOKE_PID=""
stop_smoke_keeper

# ---- ready: the marker, then the pointer (written whole, then moved into place)
touch "$DIST/READY"
echo "$ID" > "$BUILDS/current.tmp" && mv "$BUILDS/current.tmp" "$BUILDS/current"
say "ready: $ID (.next/builds/current)"

# ---- keep the newest $KEEP ready builds, any build a running server uses, and the current one
inuse="$(builds_in_use)"
n=0
for d in $(ls -1t "$BUILDS"); do
  [ -d "$BUILDS/$d" ] || continue
  case "$d" in .*) continue;; esac
  if [ -f "$BUILDS/$d/READY" ]; then n=$((n + 1)); [ "$n" -le "$KEEP" ] && continue; fi
  [ "$d" = "$ID" ] && continue
  if printf '%s\n' "$inuse" | /usr/bin/grep -qxF "$d"; then say "keeping $d (a running server uses it)"; continue; fi
  say "removing old build $d"
  rm -rf "${BUILDS:?}/$d" "$BUILDS/$d.build.log" "$BUILDS/$d.smoke.log"
done
echo "$ID"
