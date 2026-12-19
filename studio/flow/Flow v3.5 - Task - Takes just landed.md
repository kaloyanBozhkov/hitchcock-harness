---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
status: live
---
# Flow v3.5 · Task · Takes just landed

Open this page when a video job has come back: a take, a pick-up, an element clip or a 1080p pass. The agent that waited on the job does steps 1 to 4; you do the rest from its report. A job just sent is handled on [[Flow v3.5 - Task - About to send paid videos]], steps 6 to 8.

## The card rules this moment needs
Rules 4, 7 and 8 of [[Flow v3.5 - Card]].

## Steps
1. **Land it first, before any check**, with `.venv/bin/python tools/film/land.py` (`--kind take`, `pickup`, `element` or `pass`): the clip in its own take folder under its unique name, and its card on its scene's page with "Checks running" (where it shows: [[Flow v3.5 - 7 Takes]], step 10). The user can watch while the checks run.
2. **A scene's first take goes straight onto the timeline** in its boards' place; `land.py` does this (card rule 8's allowed exception). A later take or a pick-up waits on the Takes view until the user's pick or word puts it in, through the take tool (dry run first). How the app cuts a take into pieces and files each one: [[Flow v3.5 - Task - Putting takes into the cut]].
3. **A pick-up gets its stands record** the moment it lands: `generations/<G>/<G>-stands.json`, saying which place of its scene each of its shots stands for (`land.py --stands-for`, or by hand: [[Flow v3.5 - 8 Redos]], step 14).
4. **The checks**, on full-size frames pulled by frame index, never from a contact sheet:
   - the prompt the job ran is the prompt sent (`verify_prompt.py`);
   - every line is heard word for word, once, in order (`transcribe.py`, Whisper on the Mac);
   - the cuts match the plan; the tail after the last word is at least 0.45 s;
   - each lead's pose against the board or the start picture; a difference is told to the user at once;
   - **the seam:** the first second of the take against the last second of the clip before it in the cut. Every person in both is in the same place and posture. A broken seam counts above most other faults;
   - at a cut into a close-up, the last frame before against the first after;
   - every briefed detail and moving prop; no grey previz figure; a face turned away stays turned away;
   - a shot with a camera move: each locked shot next to it, for the move spilling into it;
   - **the record of what was sent**, against what was meant: the model, the size, `draft`, the length, the references and the prompt version against the go and the plan. A difference is a fault in the report;
   - **each voice** against its character's: a line in the wrong voice is a fault in the report, and its fix is on the fix ladder ([[Flow v3.5 - 9 Edit]], step 5: a voice that has to change), never a new take nobody asked for. A re-voice, how and at what cost: [[Flow v3.5 - 3 Voices and video elements#One wrong word]] and [[Flow v3.5 - 3 Voices and video elements#Re-voicing a whole character]] (only on the user's ask).
5. **Read the agent's report and look at the files yourself.** A "done" is a claim. Write each fault onto the thing it is about and fix it or tell the user; the next paid job waits only when the fault would affect it ([[Flow v3.5 - 0 Standing rules#Agents and waiting]]).
6. **Write the findings on the take's card** as information, and the verdict in the take's `findings.md`. Log the misses in `regeneration-log.md`, each with what would fix it: the edit, the prompt, a reference or the previz.
7. **Say in the thread what landed and on which page**, the page named as a link.
8. **Propose, then stop.** For a fix that needs a new generation, say what it would change and what it costs, and wait, unless a standing word covers it ([[Flow v3.5 - 0 Standing rules#Spending]]). The redo itself: [[Flow v3.5 - Drawer - Retake]].

## Picks
- No card asks about a scene's first take: it is in the film from the moment it lands.
- When a scene has several takes, the user picks the keeper on a card that holds each take as a video. Read `taste.md` first, say which take the user will pick, and add the pick to `taste.md` afterwards.
- The one case that is yours: a take you remade for a fault you saw. You pick the better of the two and say so on the take's card; the user may still name another keeper ([[Flow v3.5 - 7 Takes]], step 18).
- The first round runs without stopping until every scene has a take on the timeline. Then the AI editor lays its first cut ([[Flow v3.5 - 9 Edit]], step 4), so the user watches an edited film. Then put up one card that holds no render: it says the film is in the cut, links the Edit page at its start (00:00:00:00) and lists what you would redo, each item linked to its clip in the cut. Ask for the whole film's 480p for the phone at the same time, end the turn, and say where it is when the app's note says it is done. The user's list goes to the redo page; it is not a go.

## Who writes what
You write the shared records from the report: the cards, `taste.md`, `spend.md` rows the agent did not write, and the commits. The one exception is the card `land.py` writes as the agent lands the take.

Checks and commands in full: [[Flow v3.5 - 7 Takes]].
