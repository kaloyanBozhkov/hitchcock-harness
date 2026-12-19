#!/usr/bin/env python3
# Alma's SessionStart hook on "compact" (src/server/flow.ts): right after a compaction of her context, the film flow's
# card is given to her again as additional context, read fresh from the flow folder (HARNESS_FLOW_CARD names the note, set
# at her start only when the live flow folder has a card). Front matter stripped, cut at HARNESS_FLOW_CARD_CAP
# characters. Prints nothing (no change) when the input is not a compaction, the variable is not set or the note
# cannot be read in 5 s; any error is a no-op.
import json
import os
import re
import signal
import sys

FRONT = re.compile(r'^---[ \t]*\r?\n[\s\S]*?\r?\n---[ \t]*(?:\r?\n|$)')


def strip_front_matter(md):
    t = md[1:] if md.startswith('﻿') else md
    m = FRONT.match(t)
    return (t[m.end():] if m else t).strip()


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return
    if not isinstance(data, dict) or data.get('source') != 'compact':
        return
    card = os.environ.get('HARNESS_FLOW_CARD', '')
    if not card:
        return
    try:
        cap = int(os.environ.get('HARNESS_FLOW_CARD_CAP', '6000'))
    except ValueError:
        cap = 6000
    try:
        # a synced folder can hang on a macOS privacy prompt: give up after 5 s rather than hold her compaction
        signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError()))
        signal.alarm(5)
        with open(card, encoding='utf-8') as f:
            md = f.read()
        signal.alarm(0)
    except BaseException:
        return
    text = strip_front_matter(md)
    if not text:
        return
    if len(text) > cap:
        sys.stderr.write('flow card over %d characters: only the first %d given\n' % (cap, cap))
        text = text[:cap]
    ctx = ("The film flow's card (%s), given again after the compaction: the rules that hold at every moment of a film.\n\n%s" % (card, text))
    json.dump({'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': ctx}}, sys.stdout)


main()
