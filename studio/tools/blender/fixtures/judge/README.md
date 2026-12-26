# The judge's test clips

Twenty-eight short clips with a known truth, to find out how far the judge of a finished Blender take can be trusted (#155 J4; `recipes/qc-critic.md`, "A Blender
take"). They cost nothing to make, and none is kept here.

- `clips.py`: how each is made. `scene.py`: the scene script that makes it, with the pipeline a film uses. A fault is put in the way it would come about: a
  hand's target in the belly, a line put down as the other one's, the light taken off the characters. The mouth clips are wrong before the mouth cues are used, as they would be in
  a film: the mouth follows its cues, so the take's own numbers say nothing about it. For S3 and S14 the judge has to know who should speak: `asked` in
  `answers.json` belongs in the scene's text it is given.
- `answers.json`: what is wrong in each, how bad it is, and its half. The fault list may be changed for the `tuning` half, never for the `kept` one.
- `make.py`: all of them with one command. `judge_score.py`, one folder up: the judge's reports against the answers.

```bash
.venv/bin/python tools/blender/fixtures/judge/make.py --films <folder>                 # --only S1,S2; --draft at 480p
.venv/bin/python tools/blender/fixtures/judge/make.py --films <folder> --owner <folder>   # the twelve the owner marks, shuffled, and their key
.venv/bin/python tools/blender/judge_score.py --films <folder>
```

| Group | How many | Holds when |
|---|---|---|
| `must` | 8: a hand in a belly, the wrong mouth, a dark face, a cut-off head, each cute and blocky | all really bad for the clip's own fault, in a look each at least |
| `good` | 8, three of them with two characters | none really bad, in two looks each at least |
| `others` | 8: frozen, sliding feet, a late mouth, a head that melts into the background, a wrong size, flicker, arms held out (two) | no more than one missed of those looked at: a look costs tokens, and the numbers alone flag five |
| `small` | 4: a resting hand cut by the frame, a still last second, a hand before the other one, a low chin | none really bad of those looked at |

**The folder** has two test films, `cute/` and `blocky/`, each with what the repo doesn't hold: `brief.md` (9:16, `Video: Blender, style <id>`), `blender/cast.json` and
`style.json`, two characters in `cast/` (BRUNO and MIA, OTTO and IDA; C01 and C02), `previz/film.json`, `voices/cast.json`, the lines V01 to V09 in `audio/`
(`lines.json` with their words' times; V09 is V06's recording put down as C02's), and `locations/L01-bakery/bakery.png` and `L02-village/village.png`.

`brief.md` also has the line `made for the judge's test clips`: without it `make.py` makes nothing, since it writes over takes.

**A clip from real use** is one more line in `answers.json`, with `"from": {"film": ..., "scene": "S3", "take": 2}`, and nothing in `clips.py`. **The user's word** on a clip goes
into its line as `"owner": "fine"`, `"small"` or `"really bad"`, and comes before ours.

**What the user saw,** 25 Dec 2026, twelve of the clips one after the other on a phone, with no hint:

- The five good ones: fine. The three with a small thing: fine too, none of it bothered them. So a small thing is listed and never pushed.
- The hand that sinks into the belly: bad at first sight, "hand was entering body".
- The wrong one's mouth, the dark blocky face and the statue: **not noticed at first** ("rest looks fine"), and confirmed as issues once they were named. They stay really bad. But a viewer
  can miss them, so a judge that misses one of these isn't worse than a first look, and one that names it is worth having.
- The clip with the wrong mouth was another one then (he moved as the speaker, and her mouth went): S3 is made another way since, and has no mark of theirs.

**Step 1,** 25 Dec 2026: one look each, by a fresh judge that wasn't told it was a test, at the eight tuning clips of `must` and `good`. All four faults were caught, for the right fault, and none
of the good clips was called really bad; 594,743 tokens, about 74,000 a look. The fault list was changed after it (a short still stretch, a flaw found only enlarged, one fault for the
wrong mouth, a dark face by its skin), so these looks count as made with the older list, not as passes of this one. Its limits:

- One look at four bad and four good clips. The dark face was found by eye alone; for the other three a number failed too.
- **S14** was easier then: the wrong mouth was put on after the cues, and the numbers said so ("35 frames past"). That judge looked at all the pictures first and then wrote that it had gone
  through the list, but it wrote its answers down only after it had read the numbers. So the number may have helped. S3 and S14 are made another way since.
- The notes that every agent of that chat can see spoke of a "judge test". Nothing the judges wrote shows that they took a clip for one.

**Step 2,** 26 Dec 2026: one look each at the eight clips kept aside, the same way, with the fault list as step 1 left it; 606,203 tokens, about 76,000 a look. The list isn't changed for
what came out.

- **All four faults were caught,** for the right fault: the hand in the belly, the line said by the wrong one, the dark face, the cut head. For the wrong mouth and the dark face no number
  failed, so those two rest on the judge alone.
- **One of the four good clips was called really bad: S25,** `arm-twisted`: "Both of Otto's arms look broken at the shoulder". His arms stand out from the body with the blocks' corners up beside the head.
  The same pose is in S11, where the judge called it small after reading that the number for a twisted arm holds. (S6's judge called its arms small too, but they hang as `stand()` leaves them.) In S25 that number is missing, since no arm hangs, and the list of what
  wasn't measured doesn't say so.
- **The judge was right, and our answer was wrong** (the director looked at both clips): the kit swings the arms out to keep the hands out of a close shot, and on blocks that looks like a
  scarecrow. The fault has an entry of its own now, `arms-held-out`, and a number, `arm_out`. S11 and S25 are examples of it, among the `others`.
- **What that does to the halves:** the list has learned from S11 and S25, so both count as `tuning` from now on. S27 and S28 take their place as good clips in the kept half. The kit
  is mended since (#184): their arms hang at 21 degrees, and S11 and S25 hold them out on purpose, 43 and 47 at the most (`arms_out`). No judge has looked at these four as they are now, so of the good clips it has seen
  six, and only one of them, S19, is blocky.
- **By the corrected answers** it caught 8 of 8 bad clips of `must` and called none of the six good ones really bad, one look each. Of the two with the arms out it missed one: S11, where it said
  `small`. All of this with a list that has changed since, so `judge_score.py` counts none of it. Six good looks can't say how often it raises a false alarm. It reports, and starts no redo.
