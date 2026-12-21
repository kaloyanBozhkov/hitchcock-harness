#!/usr/bin/env bash
# scripts/blender-runner/install.sh
# Turns on the Mac's job runner (runner.py beside this, #61): writes ~/Library/LaunchAgents/com.hitchcock-harness.blender-runner.plist
# (started at login and kept running, with this repo folder's path in it) and loads it into launchd for your user. It
# runs as you, with the studio's Python (studio/.venv), else python3. Safe to run again: the same plist, already loaded,
# is left as it is; a changed one (the repo moved, another Python) is loaded again. uninstall.sh turns it off.
# README.md beside this says what a job may run. Exits 1 when the runner did not start, else 0.
# For the tests only: HH_RUNNER_WAIT_S (how long to wait for its first heartbeat; 15).
set -euo pipefail

LABEL=com.hitchcock-harness.blender-runner
cd "$(dirname "$0")/../.."
ROOT="$(pwd -P)"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
JOBS="$ROOT/harness/blender-jobs"
DOMAIN="gui/$(id -u)"
WAIT_S="${HH_RUNNER_WAIT_S:-15}"

say()  { printf '%s\n' "$*"; }
ok()   { printf '  ok    %s\n' "$*"; }
warn() { printf '  warn  %s\n' "$*"; }

[ "$(uname -s)" = Darwin ] || { warn "the runner is for a Mac (launchd); nothing installed"; exit 1; }
if [ -x "$ROOT/studio/.venv/bin/python" ]; then PY="$ROOT/studio/.venv/bin/python"; else PY="$(command -v python3 || true)"; fi
[ -n "$PY" ] || { warn "no python3: run ./setup.sh first"; exit 1; }

mkdir -p "$JOBS" "$(dirname "$PLIST")"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
# launchd gives an agent no login PATH: Homebrew's folders are added, so the runner finds ffprobe and rhubarb there
"$PY" - "$TMP/new.plist" "$LABEL" "$PY" "$ROOT" <<'PY'
import plistlib, sys
out, label, py, root = sys.argv[1:]
log = root + '/harness/blender-runner.out.log'
with open(out, 'wb') as fh:
    plistlib.dump(dict(Label=label, ProgramArguments=[py, root + '/scripts/blender-runner/runner.py'], WorkingDirectory=root,
                       RunAtLoad=True, KeepAlive=True, StandardOutPath=log, StandardErrorPath=log,
                       EnvironmentVariables=dict(PATH='/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin',
                                                 PYTHONDONTWRITEBYTECODE='1')), fh)
PY

if cmp -s "$TMP/new.plist" "$PLIST" && launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; then
  ok "the Blender job runner is installed and running (left as it is)"
  exit 0
fi
# an older one, loaded: out first (launchd stops it, and the runner stops its job)
launchctl bootout "$DOMAIN/$LABEL" >/dev/null 2>&1 || true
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
warn "loaded, but the runner wrote no heartbeat in ${WAIT_S} s: see harness/blender-runner.out.log (macOS may have kept $PY out of this folder: System Settings › Privacy & Security › Full Disk Access)"
exit 1
