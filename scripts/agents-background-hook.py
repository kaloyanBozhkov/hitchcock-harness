#!/usr/bin/env python3
# Alma's PreToolUse hook on the sub-agent tool (src/server/claude/almaSettings.ts), on her own calls only. Two things,
# in one script because a hook answers with the whole input, so two that change one call could undo each other:
#  - a sub-agent she starts in the foreground is started in the background instead, so her thread is free again at once
#    and she is told when it finishes. HARNESS_ALMA_AGENTS_BACKGROUND=off leaves the call where she put it;
#  - on a thread on Blender (a Blender film, the library thread), an agent that builds in Blender runs on the film's own
#    model, whatever the call says: the thread header's choice, else BLENDER_DEFAULT. Such an agent is known by the job
#    word of its name, "<job> · <target>" (recipes/dispatch.md). The two variables that say where the choice is kept are
#    set on those threads only (src/server/claude/model.ts), and the file is read at each call, so a change in the
#    header needs no restart.
# The tool is "Agent" (Claude Code 2.1.346; "Task" is its old name, matched too), its flag the boolean
# run_in_background (both seen in a real hook input), its model an alias. A sub-agent's own calls (the hook input carries
# agent_id) are left as they are. Prints nothing (no change) when nothing changes; any error is a no-op, never a refusal.
import json
import os
import re
import sys

# the aliases the tool's model takes; anything else in the file is left alone
ALIASES = ('fable', 'opus', 'sonnet', 'haiku')
# BLENDER_MODEL.id in src/server/types.ts (alma-start-test holds the two together)
BLENDER_DEFAULT = 'fable'
BLENDER_JOB = re.compile(r'\b(previz|scenes?|sets?|locations?|model(s|l?ers?|l?ing)?|rigs?|rigging|beauty|blender)\b')


def film_model():
    """The film's model on a thread on Blender; None off Blender, or when the choice cannot be read."""
    file, film = os.environ.get('HARNESS_ALMA_MODEL_FILE'), os.environ.get('HARNESS_ALMA_MODEL_FILM')
    if not file or not film:
        return None
    try:
        with open(file, encoding='utf-8') as f:
            choice = json.load(f).get(film) or BLENDER_DEFAULT
    except FileNotFoundError:  # no film has a choice yet
        choice = BLENDER_DEFAULT
    except (OSError, ValueError, AttributeError):
        return None
    return choice if choice in ALIASES else None


def builds_in_blender(description):
    job, *target = re.split(r'\s+·\s+', description if isinstance(description, str) else '', maxsplit=1)
    return bool(target) and bool(BLENDER_JOB.search(job.lower()))


def main():
    try:
        data = json.loads(sys.stdin.buffer.read())
    except Exception:
        return
    if not isinstance(data, dict) or data.get('tool_name') not in ('Agent', 'Task') or data.get('agent_id'):
        return
    tool_input = data.get('tool_input')
    if not isinstance(tool_input, dict):
        return
    updated = dict(tool_input)
    if os.environ.get('HARNESS_ALMA_AGENTS_BACKGROUND', '').strip() != 'off':
        updated['run_in_background'] = True
    model = film_model() if builds_in_blender(tool_input.get('description')) else None
    if model:
        updated['model'] = model
    if updated == tool_input:
        return
    json.dump({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'allow', 'updatedInput': updated}}, sys.stdout)


try:
    main()
except Exception:
    pass
