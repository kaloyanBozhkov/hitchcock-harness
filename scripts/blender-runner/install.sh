#!/usr/bin/env bash
# scripts/blender-runner/install.sh
# Turns on the Mac's job runner (#61): copies runner.py out of the repo into
# ~/Library/Application Support/hitchcock-harness/blender-runner/, writes
# ~/Library/LaunchAgents/com.hitchcock-harness.blender-runner.plist (started at login and kept running, with this repo
# folder's path in it) and loads it into launchd for your user. It runs as you, with python3 from your PATH (never a
# Python inside the repo, such as studio/.venv: the sandbox can change anything there). The programs it may run are
# fixed now, and printed: BLENDER_BIN, RHUBARB_BIN and HARNESS_FFPROBE from the environment, else .env.local, each
# left out when it is inside the repo; and studio/assets' real place when it is a link out of the repo. Run this again
# after changing any of them, after moving the repo, and after pulling a new runner.py. Safe to run again: an
# unchanged install that is loaded is left as it is. uninstall.sh turns it off. README.md beside this says what a job
# may run. Exits 1 when the runner did not start, else 0.
# For the tests only: HH_RUNNER_WAIT_S (how long to wait for its first heartbeat; 15).
set -euo pipefail

LABEL=com.hitchcock-harness.blender-runner
cd "$(dirname "$0")/../.."
ROOT="$(pwd -P)"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
HOME_DIR="$HOME/Library/Application Support/hitchcock-harness/blender-runner"
LOGS="$HOME/Library/Logs/hitchcock-harness"
JOBS="$ROOT/harness/blender-jobs"
DOMAIN="gui/$(id -u)"
WAIT_S="${HH_RUNNER_WAIT_S:-15}"

say()  { printf '%s\n' "$*"; }
ok()   { printf '  ok    %s\n' "$*"; }
warn() { printf '  warn  %s\n' "$*"; }
in_repo() { case "$1/" in "$ROOT"/*) return 0 ;; *) return 1 ;; esac; }
# a setting from the environment, else its last line in .env.local, as scripts/blender-setup.sh reads it
setting() { if [ -n "${!1:-}" ]; then printf '%s\n' "${!1}"; elif [ -f "$ROOT/.env.local" ]; then sed -nE "s/^[[:space:]]*(export[[:space:]]+)?$1=//p" "$ROOT/.env.local" | tail -n1 | sed -E "s/[[:space:]]+#.*\$//; s/[[:space:]]+\$//; s/^[\"']//; s/[\"']\$//; s|^~/|$HOME/|" || true; fi; }

[ "$(uname -s)" = Darwin ] || { warn "the runner is for a Mac (launchd); nothing installed"; exit 1; }
PY="$(command -v python3 || true)"
[ -n "$PY" ] || { warn "no python3 on your PATH: run ./setup.sh first"; exit 1; }
real() { "$PY" -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$1"; }
if in_repo "$PY" || in_repo "$(real "$PY")"; then warn "python3 on your PATH is inside the repo ($PY): put another first on your PATH; nothing installed"; exit 1; fi

# the programs, fixed now (the runner never reads .env.local)
ENV_ARGS=()
for NAME in BLENDER_BIN RHUBARB_BIN HARNESS_FFPROBE; do
  VALUE="$(setting "$NAME")"
  if [ -z "$VALUE" ]; then ok "$NAME not set: the runner uses its own default"
  elif in_repo "$(real "$VALUE")"; then warn "$NAME=$VALUE is inside the repo: left out (the runner uses its own default)"
  elif ! basename "$(real "$VALUE")" | grep -qi "$(printf '%s' "$NAME" | sed 's/^HARNESS_//; s/_BIN$//')"; then warn "$NAME=$VALUE is not a program of that name: left out"
  else ok "$NAME=$VALUE"; ENV_ARGS+=("$NAME=$VALUE"); fi
done
ASSETS="$(real "$ROOT/studio/assets")"
if ! in_repo "$ASSETS"; then
  if [ "$ASSETS" = / ] || [ "$ASSETS" = "$HOME" ]; then warn "studio/assets points at $ASSETS: left out (jobs may only use files in the repo)"
  else ok "studio/assets is $ASSETS: jobs may use files there too"; ENV_ARGS+=("HH_RUNNER_ASSETS=$ASSETS"); fi
fi

mkdir -p "$JOBS" "$(dirname "$PLIST")" "$HOME_DIR" "$LOGS"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
# launchd gives an agent no login PATH: Homebrew's folders are added, so the runner finds ffprobe, rhubarb and git
"$PY" - "$TMP/new.plist" "$LABEL" "$PY" "$HOME_DIR/runner.py" "$ROOT" "$LOGS/blender-runner.out.log" "${ENV_ARGS[@]+"${ENV_ARGS[@]}"}" <<'PY'
import plistlib, sys
out, label, py, runner, root, log, *env = sys.argv[1:]
variables = dict(PATH='/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin', PYTHONDONTWRITEBYTECODE='1')
variables.update(kv.split('=', 1) for kv in env)
with open(out, 'wb') as fh:
    plistlib.dump(dict(Label=label, ProgramArguments=[py, runner, '--repo', root], WorkingDirectory=root, RunAtLoad=True, KeepAlive=True,
                       StandardOutPath=log, StandardErrorPath=log, EnvironmentVariables=variables), fh)
PY

if cmp -s "$TMP/new.plist" "$PLIST" && cmp -s scripts/blender-runner/runner.py "$HOME_DIR/runner.py" && launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; then
  ok "the Blender job runner is installed and running (left as it is)"
  exit 0
fi
# an older one, loaded: out first (launchd stops it, and the runner stops its job)
launchctl bootout "$DOMAIN/$LABEL" >/dev/null 2>&1 || true
cp scripts/blender-runner/runner.py "$TMP/runner.py"
chmod 644 "$TMP/runner.py"
mv -f "$TMP/runner.py" "$HOME_DIR/runner.py"
cp "$TMP/new.plist" "$PLIST"
chmod 644 "$PLIST"
touch "$TMP/since"
LOADED=""
for _ in 1 2 3; do
  if launchctl bootstrap "$DOMAIN" "$PLIST" 2>/dev/null; then LOADED=1; break; fi
  sleep 1   # launchd may still be letting the old one go
done
[ -n "$LOADED" ] || { warn "launchd did not load $PLIST: run this again"; exit 1; }
ok "installed $PLIST (with $PY)"
for _ in $(seq "$WAIT_S"); do
  if [ "$JOBS/heartbeat" -nt "$TMP/since" ]; then
    ok "the Blender job runner is running: jobs go into harness/blender-jobs/ (scripts/blender-runner/submit.py)"
    exit 0
  fi
  sleep 1
done
warn "loaded, but the runner wrote no heartbeat in ${WAIT_S} s: see $LOGS/blender-runner.out.log (scripts/blender-runner/README.md: when the repo is in Documents, Desktop or iCloud Drive)"
exit 1
