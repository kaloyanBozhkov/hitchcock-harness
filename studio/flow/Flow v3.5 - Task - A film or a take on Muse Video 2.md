---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
status: live
---
# Flow v3.5 · Task · A film or a take on Muse Video 2

Open this page before you plan, prompt, send, redo or finish anything on Muse Video 2, a video model on Higgsfield. It applies only when the user names Muse Video 2 for a film or for a take. The default video model stays the default ([[Flow v3.5 - Card]], rule 5): this page does not change it, and every other page holds as written.

A rule marked "(from the model's own guide, not yet tested here)" comes from Meta's prompting guide for the model (https://dev.meta.ai/docs/skills/muse-video-2-guide.md), written for Meta's own API, while we reach the model through Higgsfield: a wording may behave differently here, so check the first take that uses it.

## The card rules this moment needs
Rules 5 and 6 of [[Flow v3.5 - Card]]: another model only on the user's word; nothing spent without a go, except as [[Flow v3.5 - 0 Standing rules#Spending]] allows.

## Steps

### The facts of the model

1. **Check the model's facts.** Its arguments, limits and price: [[Flow v3.5 - 13 Services and costs#Muse Video 2]]. Confirm them with `models_explore` (`action: get`, `model_id: muse_video_2_0`) before the film's first job on it, since they move. It renders 720p only and has no draft mode: where [[Flow v3.5 - Task - About to send paid videos]], step 3 checks the default model's settings, check this model's settings instead.

### References

2. **References.** Give each character his picture sheet (the locked head-to-toe sheet, [[Flow v3.5 - 2 Characters]]) as an image reference and a short sample of his voice (the element line cut from the picked voice's sample, [[Flow v3.5 - 3 Voices and video elements]]) as an audio reference. Do not send his video element: the picture sheet held the look better (seen on Muse Video 2). Give the location as pictures of its views, shown empty, and each prop as its picture. Name every reference in the prompt by its number ("image 4", "his voice is audio 1"). At a person's first mention write the name with its reference ("Maren from image 1"), then the name alone; never make a bare reference the subject of a sentence ("image 1 pours the wine") (from the model's own guide, not yet tested here).
   - So a film made wholly on Muse needs no video element. The voice pick still runs; the element's clip, its go card and its finalize do not.
   - The voices came out higher than their samples, and two men could sound alike (seen on Muse Video 2). Listen to every take for it.
   - **Bind the location picture as the setting,** in words: "The whole scene takes place in image N". Without it the place can come out as a poster or a screen inside the shot. Give no second, competing location instruction (from the model's own guide, not yet tested here).
   - **A picture to start from** goes in as an image reference (step 1, the model's facts). Say the clip "opens directly on" it; for a later shot, "Shot 2 opens on image N" (from the model's own guide, not yet tested here).
   - **A dark scene.** The model adds fill light to darkness and silhouettes. To hold a dark look, make a still of it first and give it as an image reference (from the model's own guide, not yet tested here).

### The prompt

3. **The prompt.** Write the scene as prose, in the order it happens.
   - First who is who (each with his reference numbers and his clothes), the place, where each person is, and what goes on all through the scene. Then what happens, in order, with each line of dialogue word for word under its speaker's name.
   - **Write the acting into the scene, between the lines,** where it happens: what each person wants and what he does about it. Never as a block of acting notes at the end, and never as words for the voice ("low, clear, unhurried", "dry"): those made the delivery flat (seen on Muse Video 2).
   - **Write no seconds and no timeline.** They barely steer the model: they set neither the cuts nor the pace, and lines landed up to a few seconds off their marks (seen on Muse Video 2).
   - **Choose the take's length from the lines.** The length sets the pace: the model fills the time it is given with silence between the lines. Time the lines as [[Flow v3.5 - 1 Setup and story]], step 24 does, then add only the time the staging needs (an entrance, a reaction, an exit), and choose the shortest whole second that holds it. For four short lines of about 13 seconds of speech, 22 to 23 s was tight and lively, 25 s in between, and 30 s left long silences; at 22 s an entrance walk was squeezed out (seen on Muse Video 2).
   - **About 10 seconds is where the model is strongest.** This adds to the finding above and does not replace it. A take of about 20 seconds or more may add a jump cut by itself: for one unbroken shot write "one continuous shot, no cuts", and check the take for it (from the model's own guide, not yet tested here).
   - **Never repeat a word of a spoken line inside a stage direction.** The character says it (seen on Muse Video 2).
   - **A reaction after a line** is written as "When X has finished the line, Y chuckles. Y does not speak here."
   - **Say where each person walks and how far apart they keep** ("keeps to the path, a few steps away"). Without it, one walked right up to the other (seen on Muse Video 2).
   - **Write "Nobody looks into the camera",** and still check every take for eyes into the lens: it happened even so (seen on Muse Video 2).
   - **A name the model says wrong** is not fixed by spelling it another way (seen on Muse Video 2 and on Seedance 2.5). Keep the name out of the dialogue where the script allows; otherwise plan to re-voice that one word as a word fix ([[Flow v3.5 - Tool - Retake - Word fix]]).
   - **Sound.** Write "no music" in every prompt: the film's music is added in the edit. It is sometimes ignored, and then the music is replaced in the edit. Write "no speech" where nobody is to talk: people may speak even when the prompt has no dialogue (from the model's own guide, not yet tested here).
   - **Action.** Name every prop a person holds, say at the start of each shot what has changed since the last (damage, who holds what), and keep the shots short: props vanish from hands and damage resets after a cut. A fixed camera on fast movement rarely works, and fast movement and fast camera moves cost fine detail (from the model's own guide, not yet tested here).

### Previz and shot plans

4. **Previz and shot plans.** The previz, its review and its approval stay as [[Flow v3.5 - 5 Previz and storyboards]] and [[Flow v3.5 - 0 Standing rules#Spending]] give them. On Muse the previz is for agreeing the staging with the user: where each person is and walks, and what the camera sees. It does not steer the cuts. Muse cuts each take its own way, three to seven shots for the same prompt, and does not repeat a walk or a cutting plan from one take to the next, so a timed shot plan is not followed (seen on Muse Video 2). Write the agreed staging into the prompt in words (step 3).
   - A take asked for again with one part changed comes back as a different take (seen on Muse Video 2). To change one part of a take, edit it (step 7) or build from pieces (step 6).
   - **A previz still or layout picture as a reference.** Call it "a layout" and ask for a photoreal result. Never write "render", "mannequin", "placeholder" or "Blender" in the prompt: those words make the people come out as mannequins. Do not put a grey-background sheet beside a layout picture (from the model's own guide, not yet tested here).

### Takes and spending

5. **Takes and spending.** Every spend rule holds as [[Flow v3.5 - 0 Standing rules#Spending]] writes it. Send each job by [[Flow v3.5 - Task - About to send paid videos]]. Every job is quoted with `get_cost: true`; at the quoted price a take costs about its length in seconds in credits. Land and check each take by [[Flow v3.5 - Task - Takes just landed]].

### Building the film from several takes

6. **Building the film from several takes.** Expect no single take to be right all through (seen on Muse Video 2). Lay the best piece of each take with the take tool, as [[Flow v3.5 - Task - Putting takes into the cut]] says. Each take is cut its own way, so its pieces do not line up with the planned shots or with another take's: name the place of each piece of another take yourself, by the clip of the cut it replaces. Run the word check at every join (the same page, step 5), and carry a clipped word's tail over the cut on a second sound track ([[Flow v3.5 - 9 Edit]], steps 3 and 4).

### A redo by the edit mode

7. **A redo by the edit mode.** For one small change to a shot (a gesture, an object put in), edit the shot rather than make a new take: [[Flow v3.5 - Tool - Retake - Edit mode]], On Muse Video 2. This is method 9 (edit mode, words only) on Muse. Choose the method by [[Flow v3.5 - Drawer - Retake]]; its default stays. Its go is that of any redo (the drawer, The go).
   - **Not for replacing or changing one object inside a finished shot** (a prop swapped, a prop that changes shape). Its edit mode redrew the whole picture, put in a stretch of its own, smeared the object as it moved and remade a spoken line (seen on Muse Video 2). Use method 7 on Happy Wan: [[Flow v3.5 - Tool - Retake - Object replacement on Happy Wan]].

### Finishing

8. **Finishing.** A Muse take is 720p and has no draft, so it cannot be finalized. Its route to 1080p is the one [[Flow v3.5 - Task - Finishing and 1080p]] gives a take that cannot be finalized: an upscale, quoted, on the user's go. When the user says to make the master without an upscale, the master scales the 720p take up as it renders.

## Not known yet
These are not settled. Use your judgment on each, and say in the one line (or on the card) which way you took.
- A child's face and voice.
- A film made without a previz. The previz stays until the user says otherwise (step 4).
- More than two speakers in a scene.
- Action: a fight, a chase, a run. The model's own guide advises on it: step 3, Action.
- `video_extend` in a film.
- Whether a video element ever beats a picture sheet.
- Whether what is seen here holds on a film other than a short dialogue scene.

The model's facts and price: [[Flow v3.5 - 13 Services and costs#Muse Video 2]].
