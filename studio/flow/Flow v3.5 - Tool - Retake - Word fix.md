---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
chest: retake
tool: word-fix
name: Word fix
kind: method
does: "Fixes one wrong word: 4 s probes first, then the word in a voice made from the video's own voice."
good_for:
  - a wrong, garbled or clipped word
  - a name the model says wrong
  - a historical name, tested before a scene is spent on it
not_for:
  - words that must change (9 Edit, the fix ladder, rung 8)
  - re-voicing a whole character (only on the user's ask)
needs:
  - the shot the word is in, with its own references and storyboard panel and the sentence as it is
  - for the voice, 25 s or more of the character's lines from the keeper takes, as a Demucs vocal stem
cost: Each probe 12 (4 s, 480p draft, Seedance 2.5); the voice saved on Higgsfield at its price (13 Services and costs), then a few credits for the word's variations
go: One quote and one go for the set of probes; under 20 credits in all, no go (Spending). The voice save its own price and go. The pick by ID.
status: tried
experiment: no
seen_on: Seedance 2.5, names in two real films (probes, Nov and Dec 2026); the voice route not yet used
models: [seedance-2.5]
uses:
  - "Flow v3.5 - 0 Standing rules#What keeps its own quote and go"
  - "Flow v3.5 - 3 Voices and video elements#One wrong word"
---
# Flow v3.5 · Tool · Retake · Word fix
Only the word is fixed, never the whole shot. The order has its home in [[Flow v3.5 - 3 Voices and video elements]], "One wrong word" (printed below with the voice's steps): probes first, then the word said in a voice made from the character's own. The go of a probe set (0 Standing rules, Spending) is printed below too.

## More on when to use it
- **A name**: a name the model says wrong is not fixed by spelling it another way (seen on Muse Video 2 and on Seedance 2.5); keep the name out of the dialogue where the script allows, otherwise plan to re-voice that one word ([[Flow v3.5 - Task - A film or a take on Muse Video 2#The prompt]], "A name the model says wrong"). The script and the subtitles keep the name as written ([[Flow v3.5 - Card]], rule 9).
- A historical name is tested with probes before a scene is spent on it ([[Flow v3.5 - 1 Setup and story]]).
- **The order is probes first, for a name too.**

## Steps
The probes are pick-ups: they use the build of [[Flow v3.5 - 8 Redos]] from the span to the pre-submit check, then the quote and landing, with no boards beyond the shot's own panel. The voice route uses none of it.
1. **The probes**: 4 second probes of the word on the default video model, said in various ways, all made on the set's one go.
   - A probe is a pick-up of the shot the word is in, 4 seconds long, built as a pick-up is, with that shot's own references and storyboard panel and the sentence as it is.
   - Each probe writes the word a different way: spelled by its sound, a hyphen between its syllables, another stress.
   - Name them `FIX-<word>-<G>-a`, `-b`… and land each like any pick-up.
2. **If the probes do not give it: the voice** (printed below). Make a Higgsfield voice from the Demucs vocal stem of the character's own lines (`create_voice_from_confirmed_audio`), its price and its go first, and save only that one voice; say so in one line ([[Flow v3.5 - 3 Voices and video elements]]). Then the word's variations in it (`elevenlabs_v4` on Higgsfield).
3. **Either way, give the user all the options as video**, with the sentence as it is: each laid into the take or the cut that contains the word; a card that asks (a pick); the user's pick by ID (printed below).
4. **Lay the picked word in** through the app, one drop ([[Flow v3.5 - Card]], rule 8): the made word only, dry, its vowel peak on the original's (printed below), over the take's own sound as the app's edit recipe lays a spliced word (`recipes/edit.md`, "Splice a word", in the app's folder one level above the studio; [[Flow v3.5 - 9 Edit]], Tools). Not written: how a picked probe goes in; say which way you took in the one line.

## How to check
- A probe: transcribed on the Mac with Whisper (`.venv/bin/python tools/stt/transcribe.py "$FILM" <take folder>`); the word at its place, heard by ear.
- The made word: transcribed right at its place (`.venv/bin/python tools/stt/transcribe.py --audio <file> --words-out <file>`), no click at the clip's end, dry against the original ([[Flow v3.5 - 3 Voices and video elements#Checks]]).

## Evidence
- **A name matrix** (Seedance 2.5, Nov 2026): 39 probes at 12 credits each (respellings, a bracket, IPA, hyphens, a recording of the name as an audio guide, another model). Two passed the transcriber, the user's ear pending. The recording given as a guide worked 3 of 3 times in one character's voice and 0 of 8 in another's: the failure follows the voice, not the prompt.
- **Four spelling tests of one name** on a later film (Dec 2026): none right. The lesson then: the dependable fix is to re-voice the one word on a good take.
- The voice route for one word is not yet used in this studio.
