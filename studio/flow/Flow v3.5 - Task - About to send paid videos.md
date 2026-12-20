---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
status: live
---
# Flow v3.5 · Task · About to send paid videos

Open this page before any paid video job: a take, a redo, a pick-up, a probe, an element clip, a test, an experiment or a 1080p pass.

## The card rules this moment needs
Rules 1, 2, 4, 5 and 6 of [[Flow v3.5 - Card]]: you send, an agent waits; which takes go together; faults; the 480p draft; the go and its exceptions. What counts as a go, in full: [[Flow v3.5 - 0 Standing rules#Spending]].

## Steps
1. **Name the go**: the user's word that covers this job, by "What counts as a go" ([[Flow v3.5 - 0 Standing rules#What counts as a go]]), in the user's own words. Feedback on a take is not a go.
2. **Hand the preparation to an agent** when it is more than a few files: the uploads (`.venv/bin/python tools/higgsfield/upload.py`, signed links never printed), the take-medias list and the quote with `get_cost: true`. Its report gives you the job's exact arguments and the price.
3. **Check the arguments yourself before sending:** the default video model with its settings, as [[Flow v3.5 - 13 Services and costs#The default video model]] gives them (`draft: true`, `resolution: 480p`), `count: 1`, `use_unlim: false`, whole seconds within the model's limits, the film's ratio, its folder id.
   - A `start_image` only for a long take's start picture, a redo's first frame or a take that starts from the clip before it. An `end_image` only for a redo made by the first-and-last-frame method, which is still an experiment ([[Flow v3.5 - Tool - Retake - First and last frame]]).
   - **Every picture fed to the model is upscaled first**, to about 4K, with Higgsfield's image upscale (`upscale_image`, its price checked like any still; a small still under [[Flow v3.5 - 0 Standing rules#Spending]]). Never send a 480p frame of a take as it is: upscale the frame, then send the upscaled picture.
   - **Every input the job uses is final and approved**, and a new prompt shape, route or model is tried on one generation first ([[Flow v3.5 - 0 Standing rules#Spending]], "Inputs final before video").
4. **Before a batch over 50 credits**, say the count and the cost back and wait, unless a go already covers the job. These cover it, each as "What counts as a go" ([[Flow v3.5 - 0 Standing rules#What counts as a go]]) gives it: a go card the user answered whose quote named this job (a long take's, a second take's, a video element's); a redo or retake the user asked for; the yes on an element's draft clip, for its finalize; the user's "this looks good" or "you can send it" on work seen with its quote; a standing word; the first round the script lock covers; the approval of the previz with its quote, for the first takes. Then submit at once and say in one line what went out and its cost: that line is the say-back. This step is the home of the over-50 rule.
   - **"This looks good" or "you can send it"** covers what the quote the user saw named (the count and the price), nothing more. So show the count and the cost with the work, every time. When the user said it having seen no quote, say the count and the cost back once and send on their next word. When to stop and ask even so: [[Flow v3.5 - 0 Standing rules#What counts as a go]], "A yes on work seen".
5. **Submit every independent job in one message**, one call each, by card rule 2. At most about 12 jobs in flight.
6. **Read back from each reply** the model, the resolution and the draft flag before you say it is running. A 1080p job sent by mistake cannot be cancelled. This read-back holds for every video sent, at every stage.
7. **Write the records at once:** the job id into the take folder, one `spend.md` row with the user's go in their own words, and the record of what was sent (`.venv/bin/python tools/takes/record_sent.py`, [[Flow v3.5 - 7 Takes]], step 8).
   - **A take that will not follow its scene's plan** (a loose long take, one continuous shot standing for several planned shots, a take or a pick-up that runs over two scenes, a take with a moment the plan does not have) gets a list of what it is meant to hold, in the record of what was sent (`record_sent.py --holds`): per stretch, in order, the scene, the planned shots it covers, the lines spoken in it, whether those shots are one unbroken shot, and a new moment the plan does not have. The app files the take's pieces starting from that list, and flags where what is heard disagrees with it. A take made shot for shot from its previz needs none. The list's shape: the app's `../docs/take-holds.md`.
8. **At once, start one background agent for the waiting** (`model: "opus"`, `run_in_background: true`, described as `take · <G> take <N>`): it waits on the jobs, lands each with `land.py`, transcribes and checks it, checks the take's record of what was sent against what was meant, and reports by [[Flow v3.5 - Task - Takes just landed]]. Tell the user in one line what is running, its cost, and that the thread is free.
9. **On a transport time-out**, check whether the job went through before sending it again.

## When the filter refuses a job
A refused job costs nothing. What to change, and the one case where a word of a line may change: [[Flow v3.5 - 0 Standing rules#Moderation]].

## Costs to quote from
The default video model's prices per second: [[Flow v3.5 - 13 Services and costs#The default video model]]. Quote every job with `get_cost: true`, because the price moves.

Parameters and commands in full: [[Flow v3.5 - 7 Takes]], [[Flow v3.5 - 13 Services and costs]].
