#!/usr/bin/env bash
# scripts/blender-setup.sh <the Blender program>
# The Blender parts of ./setup.sh (its step 7, run when Blender is found); safe to run again by hand:
#   a. the blender MCP server in your Claude Code config (user scope): uvx mcp-for-blender at a pinned version, telemetry
#      off; one set up by hand is left as it is (with the commands to change it); its package is downloaded ahead, so
#      Alma's first start does not wait for it
#   b. the MCP for Blender add-on, pinned to one commit and checked against its sha256, installed into Blender and enabled
#      headless (scripts/blender/enable-addon.py), listening on this Mac only, telemetry off; an add-on installed another
#      way is left as it is, and a Blender just upgraded is left until it was opened once (its offer to load the
#      previous version's settings stays); when it is ready, the last line says how to start it
#   c. Rhubarb Lip Sync (lip-sync for Blender films), on a Mac: the author's build, pinned and checked against its sha256,
#      into ~/Library/Application Support/hitchcock-harness/rhubarb/ (it runs under Rosetta 2 on Apple Silicon), unless
#      RHUBARB_BIN (the environment, else .env.local) names one
# Each part only adds what is missing, says what it did, and goes on when another fails. A changed download is refused
# and nothing is installed from it. Exits 1 when a part did not finish, else 0.
# Server and add-on move together: a new pin changes SERVER_PKG, ADDON_COMMIT and ADDON_SHA256 in one change.
# For the tests only: HH_BLENDER_TIMEOUT_S (the time limit of `claude mcp get`, the package download and the headless
# Blender; 120).
set -uo pipefail

SERVER_PKG=mcp-for-blender@2.6.7
ADDON_COMMIT=4cae3ff6fd797c89a04a954a27f837d7dbcebc78
ADDON_SHA256=d3af9b040e480123739e98208411fe4e1f172a8b567f409fbb3b017f002616ad
RHUBARB_VERSION=1.14.0
RHUBARB_URL=https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v1.14.0/Rhubarb-Lip-Sync-1.14.0-macOS.zip
RHUBARB_SHA256=f991deacac6c973a14a4431a16a58b842f436531e120cfaea142c87c0d3ab4c5

BLENDER="${1:?usage: scripts/blender-setup.sh <the Blender program>}"
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
STUDIO="$ROOT/studio"
LIMIT_S="${HH_BLENDER_TIMEOUT_S:-120}"
FAILED=""
GOT=""
TMP="$(mktemp -d)"
NEW=""
trap 'rm -rf "$TMP"; [ -z "$NEW" ] || rm -rf "$NEW"' EXIT

say()  { printf '%s\n' "$*"; }
ok()   { printf '  ok    %s\n' "$*"; }
todo() { printf '  todo  %s\n' "$*"; }
# a terminal inside Claude Code, or an API key in the environment, would change what `claude` reports: leave them out
CLAUDE=(env -u CLAUDECODE -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN claude)
claude_cmd() { "${CLAUDE[@]}" "$@"; }
# macOS has no `timeout`: perl's alarm ends the program after LIMIT_S seconds
limited() { perl -e 'alarm shift; exec @ARGV' "$LIMIT_S" "$@"; }
# a setting from the environment, else its last line in .env.local (where the app reads it): quotes and a trailing
# " # comment" taken off, a leading ~/ made the home folder
setting() { if [ -n "${!1:-}" ]; then printf '%s\n' "${!1}"; elif [ -f "$ROOT/.env.local" ]; then sed -nE "s/^[[:space:]]*(export[[:space:]]+)?$1=//p" "$ROOT/.env.local" | tail -n1 | sed -E "s/[[:space:]]+#.*\$//; s/[[:space:]]+\$//; s/^[\"']//; s/[\"']\$//; s|^~/|$HOME/|" || true; fi; }
sha256() { if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1"; else sha256sum "$1"; fi | awk '{print $1}'; }

# ---- a. the blender MCP server
UVX="$(command -v uvx || true)"
if [ -z "$UVX" ] && command -v uv >/dev/null 2>&1; then UVX="$(dirname "$(command -v uv)")/uvx"; fi
SERVER_JSON="$(python3 -c 'import json, sys; print(json.dumps({"type": "stdio", "command": sys.argv[1], "args": [sys.argv[2]], "env": {"DISABLE_TELEMETRY": "true"}}))' "$UVX" "$SERVER_PKG")"
add_server() {
  if claude_cmd mcp add-json -s user blender "$SERVER_JSON" >/dev/null; then ok "$1"; else
    say "  warn  could not add the blender MCP server (see above)"; FAILED=1
  fi
}
if ! command -v claude >/dev/null 2>&1 || [ ! -x "$UVX" ]; then
  say "  warn  the blender MCP server needs Claude Code and uv (uvx): run ./setup.sh, which checks both"; FAILED=1
else
  # looked up from the studio folder, where Alma runs (so any scope counts); only the shape is read, never printed.
  # `mcp get` checks the server's health by starting it (uvx downloads it the first time): time-limited
  INFO="$(cd "$STUDIO" && limited "${CLAUDE[@]}" mcp get blender 2>&1)"; GOT=$?
fi
field() { printf '%s\n' "$INFO" | sed -nE "s/^[[:space:]]*$1:[[:space:]]*//p" | head -n1 | sed -E 's/[[:space:]]+$//'; }
if [ -z "$GOT" ]; then :
elif [ "$GOT" -ne 0 ] && printf '%s\n' "$INFO" | grep -qiE 'no mcp server (found|named)|not found'; then
  say "  adding the blender MCP server for your user …"
  add_server "added the blender MCP server ($SERVER_PKG, telemetry off)"
elif [ "$GOT" -ne 0 ]; then
  say "  warn  claude mcp get blender gave no answer; the blender MCP server is left as it is: run ./setup.sh again"; FAILED=1
else
  ARGS="$(field Args)"; CMD="$(field Command)"; SCOPE="$(field Scope | awk '{print tolower($1)}')"
  if [[ "$(field Scope)" == User* ]] && [ "${CMD##*/}" = uvx ] && { [ "$ARGS" = mcp-for-blender ] || [ "$ARGS" = blender-mcp ]; }; then
    # this app's own earlier shape (mac-setup.sh, the old README): replaced once, in place
    if claude_cmd mcp remove -s user blender >/dev/null; then
      add_server "updated the blender MCP server to the pinned version ${SERVER_PKG#*@}"
    else say "  warn  could not update the blender MCP server (see above)"; FAILED=1; fi
  elif [ "$ARGS" = "$SERVER_PKG" ] && printf '%s\n' "$INFO" | grep -qE '^[[:space:]]*(BLENDER_MCP_)?DISABLE_TELEMETRY=(true|1)[[:space:]]*$'; then
    ok "the blender MCP server is set up (left as it is)"
  else
    say "  warn  the blender MCP server was set up by hand, not as $SERVER_PKG with telemetry off; left as it is. To change it:  claude mcp remove${SCOPE:+ -s $SCOPE} blender  then  claude mcp add-json -s user blender '$SERVER_JSON'"
  fi
fi
# its package, downloaded now: a first start that downloads it can time out
if [ -x "$UVX" ]; then
  if limited "$UVX" "$SERVER_PKG" --help >/dev/null 2>&1; then ok "the blender MCP server's package is downloaded"; else
    say "  warn  could not download $SERVER_PKG ahead; Alma's first Blender start downloads it"
  fi
fi

# ---- b. the MCP for Blender add-on
ADDON="$TMP/blender_mcp.py"
# one headless Blender run; its one result line, without the "HH_ADDON " in front
enable_addon() {
  limited "$BLENDER" -b --python-exit-code 1 -noaudio -P "$ROOT/scripts/blender/enable-addon.py" -- "$ADDON" "$ADDON_SHA256" 2>&1 | sed -n 's/^HH_ADDON //p' | tail -n1
}
RESULT="$(enable_addon)"
if [ "${RESULT%% *}" = missing ]; then
  # not in Blender yet: downloaded only now, so a run again downloads nothing
  if ! curl -fsSL -o "$ADDON" "https://raw.githubusercontent.com/ahujasid/mcp-for-blender/$ADDON_COMMIT/addon.py"; then
    RESULT="nodownload"
  elif [ "$(sha256 "$ADDON")" != "$ADDON_SHA256" ]; then
    rm -f "$ADDON"; RESULT="refused"
  else
    RESULT="$(enable_addon)"
  fi
fi
case "${RESULT%% *}" in
  installed) ok "the MCP for Blender add-on is installed and enabled"; ADDON_READY=1 ;;
  current)   ok "the MCP for Blender add-on is installed and enabled (left as it is)"; ADDON_READY=1 ;;
  notyet)    todo "open Blender once (load your previous settings if it offers), then ./setup.sh again" ;;
  different) say "  warn  a different version of the add-on is installed (${RESULT#different }); left as it is. This app was checked with commit ${ADDON_COMMIT:0:7}" ;;
  refused)   say "  warn  the MCP for Blender add-on download did not match its checksum; refused, nothing installed"; FAILED=1 ;;
  nodownload) say "  warn  could not download the MCP for Blender add-on (no network?): run ./setup.sh again later"; FAILED=1 ;;
  *)         todo 'in Blender, Preferences → Add-ons → enable "MCP for Blender"'; FAILED=1 ;;
esac

# ---- c. Rhubarb Lip Sync
if [ "$(uname -s)" != Darwin ]; then
  say "  warn  Rhubarb is not installed by setup here: https://github.com/DanielSWolf/rhubarb-lip-sync/releases, then set RHUBARB_BIN in .env.local (lip-sync falls back to open/close without it)"
else
  RH_HOME="$HOME/Library/Application Support/hitchcock-harness/rhubarb"
  RH_LEFT=" (left as it is)"
  RH_SET="$(setting RHUBARB_BIN)"
  if [ -n "$RH_SET" ] && [ -x "$RH_SET" ]; then RH="$RH_SET"
  elif [ "$(cat "$RH_HOME/VERSION" 2>/dev/null)" = "$RHUBARB_VERSION $RHUBARB_SHA256" ] && [ -x "$RH_HOME/rhubarb" ]; then RH="$RH_HOME/rhubarb"
  else
    RH=""; RH_LEFT=""
    say "  downloading Rhubarb $RHUBARB_VERSION (about 87 MB, once) …"
    ZIP="$TMP/rhubarb.zip"
    if ! curl -fsSL -o "$ZIP" "$RHUBARB_URL"; then
      say "  warn  could not download Rhubarb (no network?): run ./setup.sh again later"; FAILED=1
    elif [ "$(sha256 "$ZIP")" != "$RHUBARB_SHA256" ]; then
      say "  warn  the Rhubarb download did not match its checksum; refused, nothing installed"; FAILED=1
    else
      # extracted beside its place, then moved in whole: the old folder is replaced only by a complete new one
      mkdir -p "$(dirname "$RH_HOME")"
      NEW="$(mktemp -d "$RH_HOME.new.XXXXXX")"
      DIR="$NEW/Rhubarb-Lip-Sync-$RHUBARB_VERSION-macOS"
      if { if command -v ditto >/dev/null 2>&1; then ditto -x -k "$ZIP" "$NEW"; else unzip -q "$ZIP" -d "$NEW"; fi; } && [ -x "$DIR/rhubarb" ]; then
        printf '%s %s\n' "$RHUBARB_VERSION" "$RHUBARB_SHA256" > "$DIR/VERSION"
        { [ ! -e "$RH_HOME" ] || mv "$RH_HOME" "$NEW/old"; } && mv "$DIR" "$RH_HOME" && RH="$RH_HOME/rhubarb"
      fi
      rm -rf "$NEW"; NEW=""
      [ -n "$RH" ] || { say "  warn  could not unpack Rhubarb into $RH_HOME"; FAILED=1; }
    fi
  fi
  if [ -n "$RH" ]; then
    ROSETTA=""
    [ "$(uname -m)" != arm64 ] || ROSETTA=" (Rosetta 2)"
    # the author's build is for Intel Macs: on Apple Silicon it needs Rosetta 2, which asks for your password, so
    # setup never installs it
    if [ -n "$ROSETTA" ] && ! arch -x86_64 /usr/bin/true >/dev/null 2>&1; then
      todo "Rhubarb needs Rosetta 2: run  softwareupdate --install-rosetta --agree-to-license  (asks for your password), then ./setup.sh"
    elif RH_V="$("$RH" --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n1)" && [ -n "$RH_V" ]; then
      ok "Rhubarb $RH_V$ROSETTA$RH_LEFT"
    else
      say "  warn  Rhubarb is at $RH but did not run"; FAILED=1
    fi
  fi
fi

if [ -n "${ADDON_READY:-}" ]; then
  say 'Blender: open it, press N in the 3D view, "MCP for Blender" tab: the server starts by itself (Start MCP Server if not).'
fi
[ -z "$FAILED" ]
