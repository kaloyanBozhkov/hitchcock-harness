#!/usr/bin/env python3
# Alma's PreToolUse hook on the sub-agent tool (src/server/claude/almaSettings.ts): on her own turn, a sub-agent she
# starts in the foreground is started in the background instead, so her thread is free again at once and she is told
# when it finishes. The tool is "Agent" (Claude Code 2.1.346; "Task" is its old name, matched too) and the flag is its
# boolean run_in_background (both seen in a real hook input). A sub-agent's own calls (the hook input
# carries agent_id) and calls already in the background are left as they are. Prints nothing (no change) for anything
# else; any error is a no-op, never a refusal.
import json
import sys


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return
    if not isinstance(data, dict) or data.get('tool_name') not in ('Agent', 'Task') or data.get('agent_id'):
        return
    tool_input = data.get('tool_input')
    if not isinstance(tool_input, dict) or tool_input.get('run_in_background') is True:
        return
    updated = dict(tool_input)
    updated['run_in_background'] = True
    json.dump({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'allow', 'updatedInput': updated}}, sys.stdout)


try:
    main()
except Exception:
    pass
