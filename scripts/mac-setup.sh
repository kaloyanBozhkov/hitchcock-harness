#!/usr/bin/env bash
# One-shot Mac setup for the Hitchcock Harness fork + Blender MCP.
# Run from the repo:  bash scripts/mac-setup.sh        (safe to re-run: it skips whatever is already done)
# Flags:  --skip-words   skip the ~2 GB fast word-timing model
#         --skip-tests   skip the baseline test run
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
LOGS="${TMPDIR:-/tmp}/hh-mac-setup"
ADDON_COMMIT="4cae3ff6fd797c89a04a954a27f837d7dbcebc78"
ADDON_SHA256="d3af9b040e480123739e98208411fe4e1f172a8b567f409fbb3b017f002616ad"
SKIP_WORDS=""; SKIP_TESTS=""
for a in "$@"; do case "$a" in --skip-words) SKIP_WORDS=1;; --skip-tests) SKIP_TESTS=1;; esac; done

step() { printf '\n\033[1m== %s\033[0m\n' "$*"; }
ok()   { printf '  ok    %s\n' "$*"; }
todo() { printf '  \033[33mtodo\033[0m  %s\n' "$*"; TODOS+=("$*"); }
TODOS=()

[ "$(uname -s)" = "Darwin" ] || { echo "This script is for macOS."; exit 1; }
[ -d "$REPO/.git" ] || { echo "Can't find the repo at $REPO"; exit 1; }

step "Homebrew"
if ! command -v brew >/dev/null 2>&1; then
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  eval "$(/opt/homebrew/bin/brew shellenv)"
fi
ok "brew $(brew --version | head -1 | awk '{print $2}')"

step "Programs (node, ffmpeg, python, git, uv, Blender)"
for f in node ffmpeg python git uv; do
  if brew list --formula "$f" >/dev/null 2>&1; then ok "$f"; else brew install "$f"; fi
done
BLENDER_APP=/Applications/Blender.app/Contents/MacOS/Blender
if [ -x "$BLENDER_APP" ]; then ok "Blender $("$BLENDER_APP" --version 2>/dev/null | head -1 | awk '{print $2}')"
else brew install --cask blender; fi

step "Claude Code"
if ! command -v claude >/dev/null 2>&1; then
  curl -fsSL https://claude.ai/install.sh | bash
  export PATH="$HOME/.local/bin:$PATH"
fi
claude_cmd() { env -u CLAUDECODE -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN claude "$@"; }
if claude_cmd auth status >/dev/null 2>&1; then ok "claude signed in"
else
  echo "  Claude Code isn't signed in. A browser login opens now; type /exit when you're back."
  claude_cmd || true
  claude_cmd auth status >/dev/null 2>&1 || { echo "Still not signed in. Sign in with 'claude', then re-run this script."; exit 1; }
fi

step "Hitchcock Harness setup (./setup.sh)"
( cd "$REPO" && ./setup.sh )

if [ -z "$SKIP_WORDS" ] && [ "$(uname -m)" = "arm64" ]; then
  step "Fast word timings on Apple Silicon (~2 GB, one time)"
  ( cd "$REPO" && bash scripts/words-setup.sh )
fi

step "Blender MCP server in Claude Code (telemetry off)"
UVX="$(command -v uvx)"
if claude_cmd mcp get blender >/dev/null 2>&1; then ok "blender MCP already added"
else
  claude_cmd mcp add-json -s user blender \
    "{\"type\":\"stdio\",\"command\":\"$UVX\",\"args\":[\"mcp-for-blender\"],\"env\":{\"DISABLE_TELEMETRY\":\"true\"}}"
  ok "added blender MCP (uvx mcp-for-blender)"
fi

step "Blender MCP add-on (installed + enabled inside Blender)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
curl -fsSL -o "$TMP/blender_mcp.py" "https://raw.githubusercontent.com/ahujasid/mcp-for-blender/$ADDON_COMMIT/addon.py"
GOT="$(shasum -a 256 "$TMP/blender_mcp.py" | awk '{print $1}')"
[ "$GOT" = "$ADDON_SHA256" ] || { echo "Add-on checksum mismatch ($GOT); refusing to install."; exit 1; }
cat > "$TMP/enable.py" <<PY
import bpy, shutil, os, sys
d = bpy.utils.user_resource('SCRIPTS', path='addons', create=True)
shutil.copy2(r"$TMP/blender_mcp.py", os.path.join(d, 'blender_mcp.py'))
bpy.ops.preferences.addon_enable(module='blender_mcp')
bpy.ops.wm.save_userpref()
print('HH_ADDON_OK', d)
PY
if "$BLENDER_APP" -b -P "$TMP/enable.py" 2>&1 | grep -q HH_ADDON_OK; then
  ok "add-on installed and enabled (MCP for Blender)"
else
  todo "Add-on didn't enable automatically: in Blender, Preferences → Add-ons → enable 'MCP for Blender'"
fi

step "Keys"
ENVF="$REPO/.env.local"
if [ -f "$ENVF" ] && grep -q '^FAL_KEY=.\+' "$ENVF"; then ok "FAL_KEY set (3D models, rigging, voices)"
else
  printf '  Paste your fal.ai API key (or press Enter to skip): '; read -r -s MK || MK=""; echo
  if [ -n "$MK" ]; then touch "$ENVF"; chmod 600 "$ENVF"; printf 'FAL_KEY=%s\n' "$MK" >> "$ENVF"; ok "saved to .env.local (not committed)"
  else todo "Add FAL_KEY=… to .env.local when you have it"; fi
fi

if [ -z "$SKIP_TESTS" ]; then
  mkdir -p "$LOGS"
  step "Baseline tests on the untouched fork (quick suite)"
  if ( cd "$REPO" && npm run -s test:quick >"$LOGS/baseline-tests.log" 2>&1 ); then ok "quick tests pass"
  else todo "Some baseline tests fail — see $LOGS/baseline-tests.log (send me the tail)"; fi
fi

step "Done"
todo "Higgsfield (only for Higgsfield films): run 'claude', type /mcp, sign in to higgsfield"
todo "Open Blender → press N in the 3D view → 'MCP for Blender' tab → Start MCP Server (if not already running)"
todo "Start the app: npm run dev → http://localhost:8800"
printf '\nStill to do by hand:\n'; for t in "${TODOS[@]}"; do printf '  - %s\n' "$t"; done
