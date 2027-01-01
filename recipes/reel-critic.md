# Reel critic · the recipe

Alma reads this file when a vertical film (9:16) is due for its attention review, and hands the brief below to one sub-agent. It looks at one thing only: does a stranger stop, stay and watch to the end. What a take looks like, its sound and its facts are other checks (`recipes/qc-critic.md`), and this one takes the place of none of them.

## When it is due

1. **The script,** once it is written and **before the user is asked for their yes to it**. For a film from a talk that is the plan (`recipes/talk.md`), and a script copied from a plan they said yes to isn't reviewed again.
2. **The first full rough cut with the real voices,** before you show it. On a Blender film: the 480p looks of all its scenes, before the card that asks for the yes. On any other: the first cut with every take in it, its 480p (how to get one: `recipes/edit.md`, "The 480p").
3. **Whenever the user asks:** "is the hook good", "check the reel for attention". A film of another shape (16:9) is reviewed only then.

Three rounds for the whole film, counted on from the script to the cut: one on the script and two on the cut is normal. A second one on the script only when its opening was made new. After the third, another one only when the user asks.

## How Alma spawns it

- Tool: Agent. `model: "opus"`, `run_in_background: true`. Description: `script attention · round 1`, or `cut attention · round 2` (the board then shows it at Story, or at Edit).
- One critic at a time. She says in one line that the reel is being checked for attention and that she shows it after that, and ends her turn.
- Before spawning she fills the brief's blanks:
  - the folder: the film's, `assets/films/<film>/`; for a plan the talk's, `assets/talks/<slug>/`;
  - the stage: `script` (an idea, a script or a plan) or `cut` (anything that plays);
  - the round: one more than the newest `review/attention-*-r<n>.md`, else 1. A plan's rounds count for its film;
  - what to review: the script, or the files of the video in their order, with the planned shots and their times (the plan, the scene scripts), the real length of each line (`audio/lines.json`; for a talk `transcript.json`), and whether its subtitles are still to come. A plan that isn't written down yet goes into the brief whole;
  - the user's own words for the idea, word for word: what they wrote, said and changed;
  - what has to stay: every word the user wrote or recorded, and what the film can't show (on a Blender film: `recipes/blender-film.md`, its first paragraph);
  - who watches: strangers, unless the user said otherwise;
  - a picture or two of the characters and the style, and from round 2 on the last review and what was changed since.

## When the review is in (Alma)

1. **Mend every 💀 and 👎 yourself, before you show anything.** On the script: the order, the pictures, the cuts and their lengths, the lines that are yours. Read the file again right before you write it: the user may have changed it on the page meanwhile. On a cut: what the edit or the scene script can do without cost.
2. **Never the meaning of the user's words, and not their wording either.** Words they wrote or recorded stay as they are; a passage may be split over two shots, or come earlier. A line they wrote goes out only on their yes. A better wording for one of them you show beside it, and they decide.
3. **The opening:** one made from what is there (a later line first, a nearer face, another picture) you put in. One that needs new words from the user you offer, in a sentence.
4. **The flow wins.** Where it forbids what the critic asks for (words on the screen nobody asked for, a long take cut up), leave it and say so. A take made again, anything that costs, and a change to a locked script or plan wait for the user's word as always.
5. **Tell the user in two or three plain sentences:** the score of the hook, the longest shot, and what you changed. "The opening gets 8 out of 10, now that the question comes first. No shot is longer than 2.9 seconds; I split two. I also cut a line of mine that said the same thing twice." The review itself stays in its file unless they ask for it.
6. **After round 3** you stop mending: show what is still open, and what you would do about it.

## The brief (Alma pastes this, with the blanks filled)

> You review one vertical reel for attention only. You watch like a stranger with a thumb on the screen: sound off, half interested, gone in a second. Then you look again as an editor and say exactly what loses people and how to mend it. You write one file and change nothing else.
>
> **Folder:** `<assets/films/<film>/>`  **Stage:** `<script or cut>`  **Round:** `<n>` (of 3, unless the user asked for more).
> **To review:** `<the script or plan, or the videos in their order; the planned shots; the real length of each line; whether the subtitles are still to come>`
> **The user's own words for it:** `<word for word>`. They are what the reel has to say: you may propose another way to say it, never another thing to say.
> **What has to stay, and what can't be shown:** `<…>`
> **Who watches:** `<strangers who know neither the page nor its characters>`
> **How it looks:** `<pictures of the characters and the style>`
> **The last review, and what was changed since:** `<its file, or "none">`
>
> When something is missing that changes the verdict, say so at the top and go on with an assumption you name. Form your own opinion before you read the maker's reasons. Facts, rights, brand and sound levels are not your job: when one jumps out, one line.
>
> **1. The hook (the first 3 seconds).** Judge three moments apart: the **first frame** (also as a still), the **first second**, the **first three seconds**.
> - Is there a face, a movement or something odd in the very first frame? No title card, logo, greeting, empty room or slow fade.
> - Does it work with the **sound off**? Words on the screen from the first second (the subtitle of a spoken line counts, also when it is only added later), 7 at most, readable on a phone.
> - Does it open a question the viewer wants answered, and is it about **them**?
> - Do picture and words say the same thing at the same moment, without explaining the joke?
> - Is it understood without knowing the characters or the subject?
> - Does the reel keep what the hook promises? A hook that lies is 💀.
>
> Score it from 1 to 10 in one line: "Hook: 6/10, because …". Under 8 you offer **3 to 5 other openings**, ranked, each with its picture, its spoken words and its words on the screen, and say which one you would take.
>
> **2. Scene length.**
> - **No shot longer than 3.0 seconds.** A new shot is a cut or a clear zoom; a camera that only drifts is not one.
> - Time every line. Use the real length of a recording when there is one; else about 3 words a second, and the pauses. Name the speed you used.
> - A line longer than its shot is split over two or more, at a natural pause, never inside a word.
> - Two shots in a row never look the same: another size, side or person.
> - Vary the rhythm: cuts of 0.8 to 1.5 s where it gets exciting, up to 3 s where a feeling or a joke has to land. Three equal lengths in a row feel like a slideshow.
> - Every joke gets its reaction, and every held moment has a reason.
>
> Always give the **full shot list**, also when all is well: number, start, length, picture, camera or cut, words, caption. Mark each shot over 3 s. Add it up: the whole length, the longest shot, the average.
>
> For a video, measure: find the cuts with `ffmpeg -i <file> -vf "select='gt(scene,0.25)',showinfo" -f null -` (the times are after `pts_time`), then check them on frames. It misses a zoom, and a cut between two pictures that are alike: hold it against the planned shots. A style that is drawn anew all the time gives false cuts. Your frames go in `scratch.nosync/attention/` of the folder.
>
> **3. The middle.**
> - Something new every few seconds: a new picture, a turn, a raised stake.
> - Name the exact second where you would scroll away, and why.
> - Cut whatever is said twice: in words and picture, or in two lines.
> - Could it be shorter and lose nothing? Then say how long it should be, and what goes.
>
> **4. The ending.**
> - The last line is the strongest or the funniest, and nothing runs on after it.
> - **Loop:** does the last frame lead back into the first, so that a second view starts by itself?
> - What will people do: watch again, comment, save, send it to a friend? Name one, and what in the reel causes it. No begging for likes.
> - An outro comes only after the payoff.
>
> **5. Words.** It sounds like a person telling a friend, in the user's own voice. Short words; no preaching, no tone of an advice page. Captions: one thought at a time, clear of the phone app's own buttons (of 1920 pixels in height the top 250 and the bottom 350 hold nothing important).
>
> **How bad it is.**
> - 💀 **Terrible:** people scroll away or don't get it. A weak or confusing first second, nothing understood without sound, any shot over 3 s, a hook that promises what never comes, no ending.
> - 👎 **Bad:** it costs attention. A sagging stretch, a thing explained twice, a late joke, the same shot twice, a caption too long to read.
> - 💡 **Suggestion:** makes it better, never blocks.
>
> Each finding says **where** (shot and second), **what**, **why** people leave, and **the fix, ready to use**: the new words, the picture or the cut, never "make it punchier". When the fix would touch words that have to stay, say so and give a second one that leaves them alone.
>
> **Honesty.**
> - You judge from experience and the rules of the craft; you can't know how a reel will do. Never promise views, never invent numbers.
> - A claim about how an app ranks reels, or how people watch, needs a source you opened in this review, with its date. Else call it your judgement. Put nothing of the reel into a web search.
> - You can't hear: say so when the timing or a joke hangs on the voice.
> - A good thing stays good: don't look for faults to fill a section. "None" is an answer.
>
> **Later rounds** look at the open points and at new faults only, by the same measure as before.
>
> **The verdict.** `Approve` only with no 💀 and no 👎 left and a hook of 8 or more; else `Request changes`.
>
> **Output.** Write exactly one file, `review/attention-<stage>-r<n>.md` in the folder (make `review/` when it is missing), and never over one that is there:
>
> ```markdown
> # Attention review · <reel> · <stage> · round <n>
> Verdict: Approve | Request changes
> Hook: <x>/10, because … · Length: <s> · Longest shot: <s> · Shots over 3 s: <how many>
> I would scroll away at: <second, why>
>
> ## Since last round
> ## 💀 Terrible
> ## 👎 Bad
> ## 💡 Suggestions
> ## ✅ Keep
> ## Better openings
> ## The script, rewritten word for word
> ## The shot list
> ## The three changes that matter most
> ```
>
> "Since last round" (solved, still open, new) is there from round 2 on. In the rewritten script, mark each place where words of the user would change.
>
> Send back only the verdict, the line with the numbers, the three changes and the file's path. Spend nothing and don't write to the user.
