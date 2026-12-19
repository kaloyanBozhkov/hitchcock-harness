---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
status: live
---
# Flow v3.5 · Task · Fight or action scene

Open this page before you plan, write or redo a fight, a chase, a run or any action where bodies must stay in place.

An action scene is made as a **long take**: one generation of up to 30 seconds from a start picture, the action told in numbered passages, no storyboard. This page is the home of its steps; for anything but action it is an experiment. The previz is still made for the place and its views.

The fight rules below are the ones a real long-take fight was made by, seen on Seedance 2.5 ([[Flow v3.5 - 13 Services and costs#The default video model]]). Add nothing to them that a landed fight did not use.

## Steps

### The take, its start picture and its references

1. **One take per stretch of story, up to 30 seconds**: the joins happen inside the take, where the model keeps people, place and light.
2. **A start picture that is the real state**: a frame of the clip this take follows in the cut, by frame index, else a painted picture of the opening state. Check it against the film's who-is-where record (`$FILM/continuity.md`, who stands where and who is down) and upscale it ([[Flow v3.5 - Task - About to send paid videos]], step 3). The prompt says "the video opens on the START FRAME exactly".
3. **References:** the start picture; still character sheets for how the characters look, and a character's video element only when he speaks, as the fight that worked was sent; the views of the place. No storyboard panels. This is the exception for fights to "the element only"; the others: [[Flow v3.5 - 3 Voices and video elements]], step 32.

### Writing the passages

4. **Keep the situation simple and the action rich.** Never more than two people on one person at any moment. Nobody is struck while on a rope or in the air. Nothing turns the set over. All the detail goes into speed, impact, pace and acting. The fight that worked was unarmed, so a fight with a weapon is new ground: say so on its go card. A blade or a sword is a prop written into the hands and the passages, its purpose in positive words, no style lock.
5. **Write the prompt in this order.** Aim at 8,000 to 10,000 characters, never past about 15,000 ([[Flow v3.5 - 6 Scene prompts]], step 2); the fight that worked used about 7,400 for 30 seconds.
   - one opening paragraph: what it is, the length, the tone;
   - WHO IS WHO: each person named by what he wears in the start picture and tied to his reference; whose voice comes from which video;
   - THE PLACE: what is behind whom, by compass side; sizes that must hold;
   - WHAT HAPPENS: numbered passages: who does what to whom, where his feet are, which way he looks on screen, his line;
   - SPEED: fast strikes at full commitment; nobody waits his turn, resets or poses;
   - IMPACT: a real fight, not a staged dance; full contact; every hit shows on the man who takes it, who drops where he stands; skin stays clean;
   - CAMERA: handheld and close, chasing each blow and jolting on contact;
   - ACTING, LIGHT AND LOOK, SOUND (each line once, by whom, in whose voice; no music), the count of people in frame. No slow motion.
6. **Join the passages with one unbroken shot**: the camera whip-pans and runs to the next man, no cut inside.
7. **Write what happens**, not bans ("he lands, then is hit"); the standing exceptions: [[Flow v3.5 - 6 Scene prompts]], step 4.
8. **Leave time**: each line by the script's budget ([[Flow v3.5 - 1 Setup and story]], step 24), plus a second or two of slack; passage timings are followed loosely. At the 30-second ceiling, the slack comes out of the action, never by going over.

### Check, send and cut

9. **Assemble and check it by hand**: the prompt in step 5's order straight into `$FILM/generations/<G>/prompt/<G>-prompt-<v>.txt` (`assemble.py` needs a storyboard), the media list with `"long_take": true` ([[Flow v3.5 - 6 Scene prompts#A media list written by hand]]). Then the manual read and the QC critic, up to three rounds or until 8.5, which checks: more action than the seconds hold, a start picture that does not match the words, an impossible move, a camera on the wrong side of the line, missing eyelines, a camera asked to see what it cannot.
10. **Propose the number of takes** (one, or two or three of one prompt at once) with its cost; the user says yes to the number. Send by [[Flow v3.5 - Task - About to send paid videos]]. The user picks by watching.
11. **Notes on a take become edits to the passages concerned**, then the next takes of the same prompt.
12. **In the cut**: the clip before it is trimmed to end on the frame the start picture was taken from; the rest: [[Flow v3.5 - Task - Putting takes into the cut]].

## The gate
A long take keeps its own go card beside the one previz approval, since the previz review shows no storyboard of it: the passages in plain words, the start picture, the references, the proposed number of takes with its cost (step 10), and for a weapon, that it is new ground (step 4). Card rule 6 ([[Flow v3.5 - Card]]) for the rest.

## To be tested first, not standard (and everything above, on a new model)
An end picture for the join into the next scene; an empty picture of the place against invented onlookers; how more than two speakers hold over 30 seconds; how well the app cuts a long take into its shots.

## What was seen (Seedance 2.5)
- Still frames could not rank fight takes: the takes are picked by watching them.
- How the passages join was tested four ways on one fight (a cut to a new camera at each new attacker, a cut on a look, the next man already running in, one unbroken shot); the unbroken shot won: no join to go wrong, the background the same all the way. For dialogue inside a long take, cuts written in the prompt were honoured.
- A line needs about 2.5 to 3 words a second plus half a second after it; the model leaves a pause between an action and a line unless told "at once".
- With several people it can swap who is who unless each is named by his clothes; faces it must invent off the start picture come from the sheets.
- Stray sounds can open a take: start the clip half a second in if so.

The older way, kept only as a fallback: a fight made the previz way, [[Flow v3.5 - 6c Fight scene]]. The long take on this page is the normal way for action.
