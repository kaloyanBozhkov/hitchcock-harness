<!-- Read by: the app (src/server/films/read/brief.ts: the title line, the "- Aspect ratio:" line for the frame of the cut, the "- Video:" lines for the film's route, the "- Project:" line) and tools/blender/film_video.py (the "- Video:" lines) and tools/voices/fal_tts.py (a "- Voices:" line); every stage reads the rest by hand (the cast, locations, props and every decision the user made for this film).
     Described in: Flow v3.5 - 1 Setup and story (step 5); the corrections and a standing word from Flow v3.5 - 0 Standing rules (Saving corrections; What counts as a go); the Cast, Locations and Props entries grow in Flow v3.5 - 2 Characters, Flow v3.5 - 3 Voices and video elements and Flow v3.5 - 4 Locations and props. -->
# <Film> (<named by the user on <YYYY-MM-DD> | working title>; the folder is <film-slug>)

Started <YYYY-MM-DD>. Film Flow v3.5: Seedance 2.5 video built from character video elements; every paid job on Higgsfield through the `higgsfield` MCP server.

- Title: <Film>
- Code: <CODE> (Higgsfield element and upload names start with `<CODE>-`)
- Aspect ratio: 9:16
<On a Blender film only, here: "- Video: Blender, style <style-id>". No Video line: Higgsfield. A scene that goes the other way gets its own line, "- Video for <G>: Higgsfield" or "- Video for <G>: Blender", read but not used in v1, where a film is Blender as a whole. A Blender film's voices are made on fal.ai; "- Voices: Higgsfield" (or "- Voices: fal" on a Higgsfield film) says otherwise (tools/voices/fal_tts.py).>
<Only when the film belongs to a project, here: "- Project: <name>", on one line, up to 80 characters. The app reads it above the first "## " heading only. Keep the line new_film.py wrote.>
- Budget: 2000 credits (the setup default)
- Delivery folder: `assets/final-cuts/<YYYY-MM-DD> <Film>`

**Premise:** <one sentence a stranger gets: who, what they try, the stake. The twist stays out.>

## Decisions (<YYYY-MM-DD>)
The setup defaults hold unless the user said otherwise at the start:
- **Aspect ratio 9:16** <or 16:9, 21:9 or 1:1, for <platform>; the `- Aspect ratio:` line above is the one the app reads for the frame of the cut>.
- **Voices from Higgsfield:** preset voices, voices made from the face, variants of a preset. The element lines come from the picked voices.
- **Drafts: one generation per scene, 480p with the draft flag, no batches.** A second take only after the user's notes. 1080p only on the user's say-so for that action.
- **Video elements: 1920x1080, 5 s**, one per speaking character; extras go into scenes as their group picture, cropped to each scene.
- **1080p by Seedance 2.5 finalize** of the drafts the cut uses.
- **Budget: 2000 credits** <or the user's figure, in their words>.
- <Every further decision, one line each, in the user's words where they gave them.>

## Decisions, <YYYY-MM-DD> (<what this round was about>)
- <decision>.

## Corrections the user gave for this film
<One line each, in the user's own words, with the date: a correction holds for the rest of this film's thread and changes no note of the flow. A standing word ("don't ask me", "do it all on your own") goes here too, as said: it lifts the asking for the rest of this film, within its budget.>
- <YYYY-MM-DD>: "<the user's words>" (<what it is about>).

## Cast (working names until the user names them)
- **<CID> <Name>**, <the role: what they do, in which generations>. <"(no lines)" right after the name for a character who never speaks: the app counts them as non-speaking.>
  **Wardrobe brief (written before any look is made):** situation: <the occasion, what they are there to do, who they want to impress>; background: <class, wealth, trade, age, how they would want to be seen>; world and time: <what people of that kind really wore then and there: cloth, dye, borders, jewellery, shoes, hair; for a historical film from refs/research/, each point attested or inferred>. Contrast with the cast, after these: <the colour that keeps them apart from the others>. <Plain only if the story wants it, and why.>
  **Locked <YYYY-MM-DD>: face <round and pick> (cast/<CID>-<name>/pick-face.png), sheet <pick> (cast/<CID>-<name>/pick.png; element <CODE>-<CID>-<Name>-v<n>).** <Age and build; skin (Monk tone, texture); eyes, brows, nose, mouth closed at rest; hair; every costume piece head to toe; shoes.>
  **Voice:** <the Higgsfield voice: preset name, or the saved voice <Film> – <Name>> (<voice id>, <voice_type>), <pitch in Hz on the element line>, <accent and texture>.
  **Looks** (every change of look in the story, listed at the lock and again as each scene's references are chosen): <CID>a <what changes: a sword drawn, a helmet off, wet clothes, a wound>, first in <G>, in <G>, <G>; folder cast/<CID>a-<name>-<look>/, picked <YYYY-MM-DD>; element <CODE>-<CID>a-<Name>-<look>-v<n> where the cast is given as elements. <None: say so.>
- **<CID>a / <CID>b <Name>** (one character in two forms keeps its number with a letter): <what each form is, in which generations>.
- **<CID>, <CID> <the extras>** (no element): one group picture, cast/<CID>-<CID>-<name>/pick.png, cropped for each scene. <What they wear; how to tell them apart.>

## Locations
- **<LID> <name>**: <the design pick in a sentence: what the place is, its materials, its practical light sources>. Master: locations/<LID>-<name>/<file>.png.
  **Plan:** locations/<LID>-<name>/<LID>-<name>-top-v<n>.png. Compass: N <…>; E <…>; S <…>; W <…>. <Where the doors, the furniture and the practical lights are.>
  **Views** (a few, each made from an empty previz plate: a new one only where a camera sees a really different side of the place; cameras close together share one): front locations/<LID>-<name>/<LID>-<name>-front-v<n>.png (looking <compass>: <shots>); back …-back-v<n>.png (looking <compass>: the background of every face that looks <compass>); wide …-wide-<G>-<shot>-v<n>.png (<the wide it serves>).

## Look
<Lensing (anamorphic or not), the practical light sources, film stock and grain, the grade direction. Set with the first plate.>

## Props (image references)
- **<PID> <name>**: <size against a body part, material, colour; where it sits at the start; who handles it, in which generations>. Reference: props/<PID>-<name>/<PID>-<name>-v<n>.png, the picked one copied to props/<PID>-<name>/pick.png.
- **<PID> <name>, seen from inside and outside** (a car, a pod, a room with windows, a door): <the features seen from both, written once: the shape of its doors and windows, its materials, where things sit>. Inside references: <files; a place the scenes stand in has a location folder of the prop folder's name, locations/<LID>-<name>/>; outside references: <files>; checked side by side, matching, <YYYY-MM-DD>.
