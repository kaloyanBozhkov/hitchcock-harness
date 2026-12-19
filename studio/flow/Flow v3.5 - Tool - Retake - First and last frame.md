---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
chest: retake
tool: first-last-frame
name: First and last frame
kind: method
does: Remakes a shot from its own first frame (start) and last frame (end), a face reference, the prompt; no video.
good_for:
  - pinning how a shot ends (its own last frame), with the least change
  - a dialogue-only change, the camera still
  - small corrections
not_for:
  - a change of pose (the kit's reading, not a rule)
  - a shot whose middle must hold (the middle can drift)
  - ending on a new pose (a new end picture is untried)
needs:
  - the shot's first and last frames, pulled by frame index and upscaled to about 4K
  - the character's video element or its still sheet (which one is open)
  - the shot's own block of the scene's last sent prompt
cost: 12 for a 4 s test on Seedance 2.5 (a 480p draft, 3 a second)
go: As the drawer says; it runs as an experiment (plan before, result after).
status: tried
experiment: yes
seen_on: Seedance 2.5, two retake tests (Dec 2026; won one, lost one)
models: [seedance-2.5]
uses:
  - "Flow v3.5 - 8 Redos#Frames and continuity"
  - "Flow v3.5 - 8 Redos#Prompt"
  - "Flow v3.5 - 8 Redos#Land"
---
# Flow v3.5 · Tool · Retake · First and last frame
Allowed as one retake method beside [[Flow v3.5 - Tool - Retake - Carry on from the last 4 seconds|Carry on]], neither settled. Tried little: every use runs as an experiment.

## More on when to use it
- It keeps the shot's own ending: the end picture is the shot's own last frame. A new pose to end on goes to [[Flow v3.5 - Tool - Retake - Previz pick-up|Previz pick-up]]; an end picture of a new pose is untried.
- A change of pose: the kit's reading, not the user's rule, is that this tool keeps the shot's pose (`check.py` takes it only with `"pose": "kept"`: [[Flow v3.5 - 6 Scene prompts#A media list written by hand]]).
- It is outside the rule that a change which moves anyone or the camera goes through the previz first: no boards are needed; a try by it that fails goes back through the previz ([[Flow v3.5 - 8 Redos#The previz for a move]]).

## Steps
The build sections printed below this page are the ones this tool changes nothing in (frames and continuity, the prompt, landing). The rest of [[Flow v3.5 - 8 Redos]] it uses as written (the span, the media list, the pre-submit check, the quote, the keeper); it skips the boards and step 8 (a reading: the flow writes no list for this tool).
1. **Pull the two frames** from the shot as it stands in the cut, by frame index, never by seeking (the `ffmpeg` row of [[Flow v3.5 - 8 Redos#Tools]]), into the pick-up's own `refs/`. **Upscale both** to about 4K before they are fed ([[Flow v3.5 - Task - About to send paid videos]], step 3).
2. **The references**: the first frame as `start_image`, the last frame as `end_image`, the character's video element or its still sheet (say which you used), and the prompt. No video of the take.
3. **The media list markers** (their one home: [[Flow v3.5 - 6 Scene prompts#A media list written by hand]]): `"method": "first_last_frame"` inside its `"redo"`, `"pose": "kept"`, the first frame as the one `start_image` (`"film_frame": "start"`), the last frame as the one `end_image` (`"film_frame": "end"`). No `end_image` anywhere else.
4. **The prompt**: the shot's own block, word for word, changing only what was asked. A test's prompt said "The video opens exactly on the START FRAME and ends exactly on the END FRAME" (not a rule).
5. **Send** one generation, `count: 1`, a 480p draft, with both `start_image` and `end_image` set.
6. **Record it as an experiment** ([[Flow v3.5 - 8 Redos#Experiments]], printed with the drawer), and show it in the film with the cut before and after it ([[Flow v3.5 - Drawer - Retake]], After any redo).

## How to check
- The redo checks of [[Flow v3.5 - 8 Redos#Checks]]: no `end_image` but in this tool; both frames upscaled; after landing, the framing and the light against the footage on either side.
- Judge the delivery by ear and eye in the film, not from frames: read from frames alone, the winner of one test had looked the weakest.

## Evidence
- **A retake test of one close-up** (Seedance 2.5, Dec 2026, four ways at 12 to 14 credits each: a grey box over the face with and without the old sound, the edit mode, and this way): this way won, by the user's eye and ear. It fed the two frames at 480p, not upscaled, and used the still character sheet.
- **A one-word reply test** (Seedance 2.5, Dec 2026): this way used the character's video element, not a still sheet, which bears on the face question below. The least change of the three; the word came late and he was back to neutral at the end, as the end frame asked. Judged from frames, not heard. The carry-on won.

**Open** (your judgment, said in the one line):
- **The face reference**: the character's element or its still sheet; to be tested both ways before deciding, and until then say which you used. So far: the test this way won used the still sheet; the test it lost used the element. Neither test compared the two faces.
- **Which of this tool and the carry-on makes the better retake**: its home is [[Flow v3.5 - Tool - Retake - Carry on from the last 4 seconds|Carry on]], Open.
- **Starting and ending exactly where the original take did**: [[Flow v3.5 - Drawer - Retake]], Open.
