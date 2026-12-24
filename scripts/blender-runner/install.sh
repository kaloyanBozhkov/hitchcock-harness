#!/usr/bin/env bash
# scripts/blender-runner/install.sh
# Turns on the Mac's job runner (#61): copies runner.py as the last commit has it into
# ~/Library/Application Support/hitchcock-harness/blender-runner/, writes
# ~/Library/LaunchAgents/com.hitchcock-harness.blender-runner.plist (started at login and kept running, with this repo
# folder's path in it) and loads it into launchd for your user.
#   - scripts/blender-runner/ must be the last commit's (else nothing is installed); it prints that commit, and what
#     changes against the runner installed before;
#   - it runs as you, with the real program of the python3 on your PATH (never one inside the repo, such as
#     studio/.venv: the sandbox can change anything there), from your home folder;
#   - the programs it may run are fixed now, and printed: BLENDER_BIN, RHUBARB_BIN and HARNESS_FFPROBE from the
#     environment, else .env.local, each left out when it is inside the repo or the assets;
#   - when studio/assets is a link out of the repo, its real place is shown and you type y to let jobs use files there
#     (--yes: without asking); a place that is or holds your home folder or a system folder, or is inside ~/Library or
#     a hidden folder of your home, is left out.
# Run this again after changing any of them, after moving the repo, and after pulling a new runner.py (and after
# upgrading that Python). Safe to run again: an unchanged install that is loaded is left as it is. uninstall.sh turns
# it off. README.md beside this says what a job may run. Exits 1 when the runner did not start, else 0.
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
YES=""
[ "${1:-}" != --yes ] || YES=1

say()  { printf '%s\n' "$*"; }
ok()   { printf '  ok    %s\n' "$*"; }
warn() { printf '  warn  %s\n' "$*"; }
within() { case "$1/" in "$2"/*) return 0 ;; *) return 1 ;; esac; }
in_repo() { within "$1" "$ROOT"; }
in_roots() { in_repo "$1" || { [ -n "${ASSETS_OK:-}" ] && within "$1" "$ASSETS_OK"; }; }
# a setting from the environment, else its last line in .env.local, as scripts/blender-setup.sh reads it
setting() { if [ -n "${!1:-}" ]; then printf '%s\n' "${!1}"; elif [ -f "$ROOT/.env.local" ]; then sed -nE "s/^[[:space:]]*(export[[:space:]]+)?$1=//p" "$ROOT/.env.local" | tail -n1 | sed -E "s/[[:space:]]+#.*\$//; s/[[:space:]]+\$//; s/^[\"']//; s/[\"']\$//; s|^~/|$HOME/|" || true; fi; }

[ "$(uname -s)" = Darwin ] || { warn "the runner is for a Mac (launchd); nothing installed"; exit 1; }
PY="$(command -v python3 || true)"
[ -n "$PY" ] || { warn "no python3 on your PATH: run ./setup.sh first"; exit 1; }
# a path with every link followed (perl, so nothing is run before it is checked)
real() { perl -MCwd -e 'print Cwd::abs_path(shift) // shift' "$1" "$1"; }
if in_repo "$PY" || in_repo "$(real "$PY")"; then warn "python3 on your PATH is inside the repo ($PY): put another first on your PATH; nothing installed"; exit 1; fi
# the interpreter itself (a pyenv or asdf shim is a script that reads the folder it starts in), asked from the home folder
PY_REAL="$(cd "$HOME" && "$PY" -I -c 'import os, sys; print(os.path.realpath(sys.executable))')"
if in_repo "$PY_REAL"; then warn "python3 on your PATH runs a Python inside the repo ($PY_REAL); nothing installed"; exit 1; fi

# runner.py as the last commit has it; scripts/blender-runner/ must be that commit's
GIT="$(command -v git || true)"
[ -n "$GIT" ] && ! in_repo "$(real "$GIT")" || { warn "no git outside the repo on your PATH; nothing installed"; exit 1; }
{ [ -d "$ROOT/.git" ] && [ ! -L "$ROOT/.git" ]; } || { warn "the repo's .git is not a real folder (in a git worktree? run the main checkout's install.sh); nothing installed"; exit 1; }
# as runner.py: git looks nowhere else, and starts no program the repo's config names
{ [ ! -e "$ROOT/.git/commondir" ] && [ ! -L "$ROOT/.git/commondir" ]; } || { warn "the repo's .git has a commondir file, which only a worktree's record has; nothing installed"; exit 1; }
G() { env GIT_DIR="$ROOT/.git" GIT_COMMON_DIR="$ROOT/.git" GIT_WORK_TREE="$ROOT" GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL= GIT_NO_REPLACE_OBJECTS=1 GIT_GRAFT_FILE=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_PAGER=cat GIT_OPTIONAL_LOCKS=0 "$GIT" -c core.fsmonitor=false -c core.hooksPath=/dev/null -c core.commitGraph=false -c log.showSignature=false -c credential.helper= -c core.askPass= -c core.sshCommand= -c gpg.program= "$@"; }
# the last commit's id, read once (HEAD must be a commit: a branch can also name a bare folder of files)
COMMIT="$(G rev-parse --verify --quiet 'HEAD^{commit}')" || { warn "the repo's last commit cannot be read; nothing installed"; exit 1; }
# an object of the commit is what its id says (git takes an object file rewritten under its old name)
genuine() { [ "$(G cat-file "$1" "$2" 2>/dev/null | G hash-object -t "$1" --stdin 2>/dev/null)" = "$2" ]; }
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
BLOB="$(G rev-parse --verify --quiet "$COMMIT:scripts/blender-runner/runner.py")" && G cat-file blob "$BLOB" > "$TMP/runner.py" 2>/dev/null || { warn "the last commit has no scripts/blender-runner/runner.py; nothing installed"; exit 1; }
{ genuine commit "$COMMIT" && genuine tree "$(G rev-parse "$COMMIT:")" && genuine tree "$(G rev-parse "$COMMIT:scripts")" && genuine tree "$(G rev-parse "$COMMIT:scripts/blender-runner")" \
  && [ "$(G hash-object --no-filters "$TMP/runner.py")" = "$BLOB" ]; } || { warn "the repo's .git has an object that is not what its id says (git fsck says which); nothing installed"; exit 1; }
if ! WHY="$(cd "$HOME" && "$PY_REAL" -I -B "$TMP/runner.py" --repo "$ROOT" --check scripts/blender-runner)"; then
  warn "scripts/blender-runner/ is not the last commit's ($WHY): commit or undo the change, then run this again; nothing installed"; exit 1
fi
ok "runner.py from commit $(G rev-parse --short "$COMMIT"): $(G show -s --format=%s "$COMMIT")"

ENV_ARGS=()
# studio/assets' real place, when it is out of the repo: never a folder that is or holds the home folder or a system
# folder, nor one inside ~/Library or a hidden folder of the home folder; shown, and kept only on your y
ASSETS="$(real "$ROOT/studio/assets")"
if ! in_repo "$ASSETS"; then
  WHY="$("$PY_REAL" -I - "$ASSETS" "$HOME" <<'PY'
import os, sys
a, home = (os.path.realpath(x) for x in sys.argv[1:3])
within = lambda p, root: p == root or p.startswith(root.rstrip('/') + '/')
system = ('/Users', '/Volumes', '/private', '/System', '/Library', '/Applications', '/usr', '/opt')
print('it is / or your home folder' if a in ('/', home) else 'it holds your home folder' if within(home, a)
      else 'it is or holds a system folder' if any(within(s, a) for s in system) else 'it is inside ~/Library' if within(a, home + '/Library')
      else 'it is inside a hidden folder of your home' if within(a, home) and os.path.relpath(a, home).startswith('.') else '')
PY
)"
  if [ -n "$WHY" ]; then warn "studio/assets is $ASSETS, and $WHY: left out (jobs may only use files in the repo)"
  else
    say "  studio/assets is a link to $ASSETS: jobs would be able to read every file in it."
    ANSWER=""
    if [ -n "$YES" ]; then ANSWER=y; else printf '  let jobs use files there? type y to go on: '; read -r ANSWER || true; fi
    [ "$ANSWER" = y ] || { warn "not confirmed; nothing installed"; exit 1; }
    ok "jobs may use files in $ASSETS"; ENV_ARGS+=("HH_RUNNER_ASSETS=$ASSETS"); ASSETS_OK="$ASSETS"
  fi
fi

# the programs, fixed now (the runner never reads .env.local)
for NAME in BLENDER_BIN RHUBARB_BIN HARNESS_FFPROBE; do
  VALUE="$(setting "$NAME")"
  if [ -z "$VALUE" ]; then ok "$NAME not set: the runner uses its own default"
  elif in_roots "$(real "$VALUE")"; then warn "$NAME=$VALUE is inside the repo or the assets: left out (the runner uses its own default)"
  elif ! basename "$(real "$VALUE")" | grep -qi "$(printf '%s' "$NAME" | sed 's/^HARNESS_//; s/_BIN$//')"; then warn "$NAME=$VALUE is not a program of that name: left out"
  else ok "$NAME=$VALUE"; ENV_ARGS+=("$NAME=$VALUE"); fi
done

mkdir -p "$JOBS" "$(dirname "$PLIST")" "$HOME_DIR" "$LOGS"
# launchd gives an agent no login PATH: Homebrew's folders are added, so the runner finds ffprobe, rhubarb and git
"$PY_REAL" -I - "$TMP/new.plist" "$LABEL" "$PY_REAL" "$HOME_DIR/runner.py" "$ROOT" "$HOME" "$LOGS/blender-runner.out.log" "${ENV_ARGS[@]+"${ENV_ARGS[@]}"}" <<'PY'
import plistlib, sys
out, label, py, runner, root, home, log, *env = sys.argv[1:]
variables = dict(PATH='/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin')
variables.update(kv.split('=', 1) for kv in env)
with open(out, 'wb') as fh:
    plistlib.dump(dict(Label=label, ProgramArguments=[py, '-I', '-B', runner, '--repo', root], WorkingDirectory=home, RunAtLoad=True,
                       KeepAlive=True, StandardOutPath=log, StandardErrorPath=log, EnvironmentVariables=variables), fh)
PY

if cmp -s "$TMP/new.plist" "$PLIST" && cmp -s "$TMP/runner.py" "$HOME_DIR/runner.py" && launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; then
  ok "the Blender job runner is installed and running (left as it is)"
  exit 0
fi
# an older one, loaded: out first (launchd stops it, and the runner stops its job)
launchctl bootout "$DOMAIN/$LABEL" >/dev/null 2>&1 || true
if [ -f "$HOME_DIR/runner.py" ] && ! cmp -s "$TMP/runner.py" "$HOME_DIR/runner.py"; then
  say "  runner.py changes against the one installed:"; diff -u "$HOME_DIR/runner.py" "$TMP/runner.py" | sed 's/^/    /' || true
fi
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
ok "installed $PLIST (with $PY_REAL)"
for _ in $(seq "$WAIT_S"); do
  if [ "$JOBS/heartbeat" -nt "$TMP/since" ]; then
    ok "the Blender job runner is running: jobs go into harness/blender-jobs/ (scripts/blender-runner/submit.py)"
    exit 0
  fi
  sleep 1
done
warn "loaded, but the runner wrote no heartbeat in ${WAIT_S} s: see $LOGS/blender-runner.out.log (scripts/blender-runner/README.md: when the repo is in Documents, Desktop or iCloud Drive)"
exit 1
