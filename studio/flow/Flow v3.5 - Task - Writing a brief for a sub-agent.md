---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
status: live
---
# Flow v3.5 · Task · Writing a brief for a sub-agent

Open this page before every Agent call in a film thread.

## Why it matters
The agent reads the pages you name and follows your brief where the two disagree. A voice brief that asks for "an old-fashioned accent" against the voice note's rule of no era words brings back grainy voices. So the brief carries the task and points to the rules; it never carries rules of its own.

## The card rules this moment needs
Rules 1, 2 and 4 of [[Flow v3.5 - Card]]. Anything that would keep your own turn busy for more than a few seconds (a render wait, a download, a check, an investigation) is a brief for an agent, never work in your turn ([[Flow v3.5 - 0 Standing rules#Agents and waiting]]).

## The launch
- `model: "opus"` and `run_in_background: true` on every agent. Say in the launch line that it runs on Opus.
- Describe it as `<job> · <target>`, so the app lights the right step: `faces · C01 round 2`, `take · S4 take 2`, `pick-up · FIX-S3-lantern`, `qc · S4 take 2`, `thumbnails · round 2`.
- One agent per independent unit (one character's face round, one scene's prompt, one take's checks). Several asks at once get their agents in the same message.
- A further instruction to a running agent goes by `SendMessage`, not a second agent.
- After the launch, say what went out in one line and end your turn. Never wait, sleep or poll for an agent, and never start one to wait on another: its report comes to you as a new turn ([[Flow v3.5 - 0 Standing rules#What the app does for you]]).

## What every brief holds
1. **The task page and the reference note to open, by name**, such as "open [[Flow v3.5 - Task - Conversation scene]] and [[Flow v3.5 - 6b Acting]] and follow them". Never restate a rule from memory and never paste rules in.
2. **The intent and the hard constraints only:** what the work is for, the fixed lines, the IDs, the limits of the API, the paid-for rules. Leave creative judgement to the agent.
3. **Nothing that contradicts the page it opens.** When you are unsure, give the intent and let the page decide.
4. **The film's corrections for this thread**, from the film's `brief.md`, in the user's own words.
5. **When the brief points at an example to follow** (a scene of another film), say what in it is to be copied, all of it: the business of the bodies as well as the faces.
6. **The folders:** the film folder and the unit's own folder; it writes nowhere else except its one `spend.md` row per paid job. Its scratch goes in `$FILM/scratch.nosync/`, never `/tmp` ([[Flow v3.5 - 0 Standing rules#Keeping things]]).
7. **What it may spend:** the round or the go that covers it under [[Flow v3.5 - 0 Standing rules#Spending]], in the words of that go, and that it stops there.
8. **What it may not do:** delete, move or overwrite anything; ask the user anything; run git; print a key or a signed URL. A result still to be landed comes back as its job id and the path of the file that holds its URL.
9. **The report's shape**, pasted as it is:

```
Verdict: use | fix | reject | watch (a check), or done | stopped (other work), then one sentence why
Frames: up to five frames or moments that show it (file and second, or timecode)
Faults: one line each, what is wrong and where, and anything it could not do ("none" when none)
Files: the files it wrote, relative to the film folder; for each paid job its id and cost
```

The Faults line is the agent's warning lines. Ask for every risk it sees there, including what the next clip or the next shot will not match. An agent that lands a take also checks the take's record of what was sent against what was meant, and puts any difference under Faults.

## When the report comes in
- Card rule 4: write each fault onto the thing it is about, then fix it or tell the user.
- Look at the files yourself; an agent's "done" is a claim.
- Land or card the result, say in one line what is up and where, and start the next step if nothing waits on the user.
- You write the shared records (the cards, `taste.md`, cut drops).

How the app shows agents and who writes which file: the app's recipe `../recipes/dispatch.md`.
