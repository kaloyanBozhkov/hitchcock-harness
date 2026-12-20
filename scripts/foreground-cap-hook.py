#!/usr/bin/env python3
# Alma's PreToolUse hook on Bash (src/server/claude/foreground.ts): on her own turn, a foreground command gets a timeout
# of at most HARNESS_FOREGROUND_CAP_MS, so the CLI moves it to the background when it runs longer and her thread is
# free again. A sub-agent's calls (the hook input carries agent_id) and calls already in the background are left as
# they are. Prints nothing (no change) for anything else; any error is a no-op, never a refusal.
import json
import os
import sys


def main():
    try:
        cap = int(os.environ.get('HARNESS_FOREGROUND_CAP_MS', '0'))
        data = json.load(sys.stdin)
    except Exception:
        return
    if cap <= 0 or data.get('tool_name') != 'Bash' or data.get('agent_id'):
        return
    tool_input = data.get('tool_input') or {}
    if not isinstance(tool_input, dict) or tool_input.get('run_in_background') is True:
        return
    t = tool_input.get('timeout')
    if isinstance(t, (int, float)) and 0 < t <= cap:
        return
    updated = dict(tool_input)
    updated['timeout'] = cap
    json.dump({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'allow', 'updatedInput': updated}}, sys.stdout)


main()
