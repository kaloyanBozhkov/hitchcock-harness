#!/usr/bin/env bash
# scripts/blender-runner/uninstall.sh
# Turns the Mac's job runner off (install.sh turned it on): takes it out of launchd (it stops its running job, if any),
# removes ~/Library/LaunchAgents/com.hitchcock-harness.blender-runner.plist and the runner's copy in
# ~/Library/Application Support/hitchcock-harness/blender-runner/. Safe to run again. The jobs' history stays:
# harness/blender-jobs/, harness/blender-runner.log and ~/Library/Logs/hitchcock-harness/.
set -uo pipefail

LABEL=com.hitchcock-harness.blender-runner
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
HOME_DIR="$HOME/Library/Application Support/hitchcock-harness/blender-runner"
DOMAIN="gui/$(id -u)"

ok()   { printf '  ok    %s\n' "$*"; }
warn() { printf '  warn  %s\n' "$*"; }

DID=""
if command -v launchctl >/dev/null 2>&1 && launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; then
  if launchctl bootout "$DOMAIN/$LABEL" >/dev/null 2>&1; then ok "stopped the Blender job runner"; DID=1; else
    warn "launchd did not stop the runner: run this again"; exit 1
  fi
fi
if [ -e "$PLIST" ]; then rm -f "$PLIST" && ok "removed $PLIST"; DID=1; fi
if [ -e "$HOME_DIR" ]; then rm -rf "$HOME_DIR" && ok "removed $HOME_DIR"; DID=1; fi
[ -n "$DID" ] || ok "the Blender job runner is not installed (nothing to do)"
exit 0
