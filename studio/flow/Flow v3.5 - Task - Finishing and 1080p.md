---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
status: live
---
# Flow v3.5 · Task · Finishing and 1080p

Open this page before any 1080p work: a finalize, an upscale, a master or a delivery.

## The card rules this moment needs
Rules 1, 2, 5 and 6 of [[Flow v3.5 - Card]].

Resolution needs its own say-so, or a standing word: [[Flow v3.5 - 0 Standing rules#Drafts only]].

## The route, in this order
1. **Finalize every draft in the cut** (the default video model's: [[Flow v3.5 - 13 Services and costs#The default video model]]) as the same take: `generate_video` with the draft's own submitted parameters, `resolution: 1080p` and `draft_job_id`. It keeps the draft's frames and its action. A draft can be finalized only if it was made with `draft: true`. Its age does not rule it out: every draft in the cut goes on the quote, and an old one is sent and goes to an upscale only if Higgsfield refuses it. ([[Flow v3.5 - 10 Finish and 1080p]], step 3.)
2. **Upscale only a take that cannot be finalized** (made without draft mode, or refused by Higgsfield): Higgsfield's upscale (`upscale_video`), Topaz first, which keeps the skin texture ([[Flow v3.5 - 10 Finish and 1080p]], step 8). Everything stays on Higgsfield, so a contest that allows no AI upscaling outside Higgsfield needs nothing different; read its own rules text all the same, never a paraphrase of it.
   - A Muse Video 2 take is 720p with no draft, so it is such a take: [[Flow v3.5 - Task - A film or a take on Muse Video 2]], step 8. So is a Happy Wan take ([[Flow v3.5 - 13 Services and costs#Happy Wan]]).
3. **Never send a fresh 1080p job**: that is a new random take, not the one the user approved.

## Steps
1. **Name the version** going to 1080p: the newest version of the cut when the user says the film is ready for 1080p, or under a standing word; there is no yes card on the cut. Check the free space on this Mac's disk (under about 3 GB, ask what may go).
2. **List every take in the cut** with its draft flag.
3. **Quote** every finalize with `get_cost: true`: about 16 credits a second, billed on the draft's whole length, unused shots included. Quote any upscale on its own line.
4. **One go card** holds every finalize, each scene named with its credits, any upscale as its own line, and the total. Wait for the go, unless a standing word covers it; then send it and say what went and its cost.
5. **After the go, submit every finalize in one message**, and any upscale at the same time. Build each from the draft's parameters as they were sent (`show_generation_by_ids`, then `finalize_params.py`); never rebuild the prompt from the current files.
6. **Hand the waiting, the landing (`land.py --kind pass`) and the checks to a background agent.** Each finalize is compared with its draft frame for frame (`compare_finalize.py`); faces, hands and props must be what the draft had.
7. **The user checks every 1080p shot** on the Edit page's 1080p view. A shot that still did not come out well gets a proposed fix with its quote, on a go card (unless a standing word covers it).
8. **The master** is made once, at the end: after the 1080p pass, the sound and music ([[Flow v3.5 - 11 Sound and music]]) and the subtitles ([[Flow v3.5 - 12 Release]], steps 1 to 7), never after each change. The user's word that the film is finished is what starts it. Until then the user sees and hears every change on the Edit page, which plays the cut live with its tracks and subtitle lines, and on a 480p when they ask for one. How it is asked for (the marker or the user's press on "Render master", then end your turn), and the two files it makes: [[Flow v3.5 - 10 Finish and 1080p]], step 14. Title cards play from their full-size files and never go to an upscaler.
9. **The yes on the master**, the film's one yes at the end, comes on a yes card on the Sound page (`"at": "sound"`) that holds the master itself, its title naming the master and its version: the app counts a master's yes only from such a card. The cut, the 1080p shots and the mix have no yes card of their own: the user checks them on the Edit page along the way.
10. **Delivery**, once, after the master's yes (step 9): a background agent copies the master, and only the master, into the film's delivery folder `assets/final-cuts/<YYYY-MM-DD> <Title>/` with `tools/deliver.py` (a byte-for-byte compare), no 480p copy beside it. A master made again after a change is delivered again, after its own yes, in place of the old one: under the old one's name, which `deliver.py` replaces. This is delivery's one home.

## After a change on the timeline
Only the takes of the shots that changed go to 1080p again: finalize each one that can be, upscale only one that cannot, quoted together on one card.

Commands, file names and checks in full: [[Flow v3.5 - 10 Finish and 1080p]].
