// Alma's word at the top of every step: what the person does here and why the step sits where it does.
// Edit the texts here; nothing else needs to change. Two or three short sentences each, in Alma's voice: clear,
// brief, a little playful. A word of the app that must appear (previz, sheet, element, take) is explained in passing.
// The facts follow GUIDE.md and the stage notes in studio/flow/. A text may hold links written [label](https://…);
// they open in a new tab.
import { filmVideo, type FilmVideo } from '@/lib/video';

export const INTRO_KEYS = [
  'idea', 'story', 'loc', 'views', 'shots', 'shotlist', 'shotdetails', 'previz', 'faces', 'clothing', 'sheet', 'voices', 'gate', 'elements',
  'cast', 'character', 'object', 'go', 'scenes', 'scene', 'newtakes', 'edit', 'finish', 'sound', 'release', 'platform', 'debrief', 'library',
  'experiments', 'experiment', 'workshop', 'model',
] as const;

export type IntroKey = (typeof INTRO_KEYS)[number];

export interface Intro {
  /** The step's name, as the quiet "show again" control says it ("Alma on Faces"). */
  name: string;
  /** What Alma says, as one paragraph; [label](https://…) is drawn as a link. */
  text: string;
  /** What she says instead on the phone, where the page can do less; '' says nothing there (no intro, no mark). */
  phone?: string;
}

/** The Finish step's words on a film with Blender in it (components/pages/finishVideo.ts): Blender made the cut's takes, all
 *  of them or some; or what made some of them is not known, whether they are full size or not. */
export const FINISH_BLENDER = {
  blender: 'Blender makes your takes at full quality, 1080p, on your own computer, so there’s no 1080p to pay for. What’s left is the master: the whole cut in one file, with its sound.',
  mixed: 'Finishing brings your film to full quality, 1080p. The takes from Blender are made at full quality and cost nothing more. The others were quick drafts at 480p; they are made again with the same frames, only sharper. That’s the other big cost, so it has its own price and waits for your go-ahead.',
  unknown: 'I don’t know yet what made some of these takes, so I can’t plan their 1080p. Ask me and I’ll find out. Nothing is made for them before that.',
  full: 'Your takes are all at full quality already, 1080p. What’s left is the master: the whole cut in one file, with its sound.',
};

/** The Cast tab's words on a Blender film, whose people are 3D characters of the Workshop. */
export const CAST_BLENDER = 'Everyone and everything in your film: the people who speak, the ones who don’t, and the objects. This film is made in Blender, so each person is played by a 3D character you make and approve in the Workshop, then cast here. A voice you chose for it comes along.';
/** One person's page there: with a 3D character, and before one is cast. */
export const CHARACTER_BLENDER = {
  cast: 'One character, one page: the 3D character that plays them in every scene, and their voice. To give them another one, cast it on the Cast tab. Boards and takes you have keep the earlier one until they’re made again.',
  none: 'Nobody plays this person yet. This film is made in Blender: cast a 3D character from the Workshop on the Cast tab, and it stands in every scene as them. A voice you chose for it comes along.',
};

/** The words of a step on a Blender film, where the step's own speak of what only a Higgsfield film has (faces, sheets, video
 *  elements, prompts, a price a take). A step that is not here says the same on both. The Finish step's are above: they go
 *  by what made the takes; one person's page has CHARACTER_BLENDER. */
export const BLENDER_INTROS: Partial<Record<IntroKey, string>> = {
  loc: 'Pick a picture for each place. It stands behind your characters just as it is, a little out of focus. If none feels right, tell me what to change, or ask for a plain colour.',
  previz: 'Previz is a rough, free preview of every scene: grey figures the size of your characters, and cameras where the real shots will be. After it I show you each scene quickly in its real look, with its sound. Say what to change, or say yes, and the takes are made.',
  shotlist: 'Every shot of the film, scene by scene, in the order it plays. Each picture is the version in the film; a place keeps every time I made it, so nothing redone is ever lost. Open one to see how it was made.',
  shotdetails: 'One shot with its cards on the table: the scene as I staged it, and what Blender made it with. When a shot comes out wrong, the reason is usually on this page.',
  faces: 'Nothing to pick here: the 3D character you cast brings its own face. To change it, give notes on the character in the Workshop, or cast another one on the Cast tab.',
  clothing: 'Nothing to pick here: the 3D character already wears its clothes. To change them, give notes on it in the Workshop.',
  sheet: 'Nothing to approve here: you said yes to the 3D character in the Workshop, and it stands in every scene itself. A character sheet is for films whose video model has never met your cast.',
  voices: 'A voice you chose in the Workshop comes along with its character, so there’s often nothing to pick. For anyone without one, listen to the few I made and choose. You can also speak a character yourself: tell me who, and attach the recording in the chat.',
  elements: 'Nobody needs a video element here: the 3D characters are on screen themselves, the same in every scene.',
  cast: CAST_BLENDER,
  object: 'One object of your story, on its own page. The characters of a Blender film can’t hold or use one yet, so it isn’t in the takes. Tell me if a scene depends on it, and we’ll find a way to tell it.',
  go: 'Every scene is here with its shots and how long Blender needs to make it on your own computer. It costs no credits. Your yes to the previz is what starts the first takes.',
  scene: 'Watch this scene’s takes and pick the keeper. Each take is a separate try; tell me what’s wrong in plain words (“he looks into the camera”). Another take is free: Blender makes it on your own computer, in some minutes.',
  sound: 'Sound comes once the picture is final, so it fits the cut exactly. The takes hold only the voices, so the music is yours to choose: a track of your own, or a score I make on Higgsfield, with its price. You set the mix on the Edit page.',
};
/** The Locations step on a Blender film whose script names no place. */
const LOC_COLOUR = 'Nothing to pick here: a plain colour stands behind your characters. Would you rather have a place? Tell me which, and I build a picture of it.';
/** A step's words on this film, for StepIntro's `say`; none on a Higgsfield film, or where the step says the same on both. */
export const introSay = (s: { video?: FilmVideo; plainColour?: true }, step: IntroKey): string | undefined =>
  (filmVideo(s).backend !== 'blender' ? undefined : step === 'loc' && s.plainColour ? LOC_COLOUR : BLENDER_INTROS[step]);

export const INTROS: Record<IntroKey, Intro> = {
  idea: {
    name: 'the idea and Higgsfield',
    text: 'Tell me the film the way you’d tell a friend, in a few lines. I make everything on Higgsfield, so you’ll need a subscription there. If you don’t have one yet, here’s [an affiliate link](https://higgsfield.ai?fpr=zero-brainy). It helps support Hitchcock Harness if you use it to subscribe.',
  },
  story: {
    name: 'the story',
    text: 'Get the plot right here, while it’s still a page of prose. Then I write the script, and once you lock it I start on the faces, places and voices.',
  },
  loc: {
    name: 'locations',
    text: 'Pick a picture for each place. That picture becomes the place: I build a plain grey 3D room from it, so every later shot agrees on where the door is. Props just need a yes.',
  },
  views: {
    name: 'views',
    text: 'Nothing to pick here: these are your places from every camera angle, with nobody in them. They show the video model the set before the actors walk in. You’ll see them beside the scenes that use them.',
  },
  shots: {
    name: 'shots',
    text: 'Nothing here waits for you: this is each scene written out shot by shot. Who is in frame, what they do and feel, where they stand. The rough preview and the video are both built from this text, so they can’t disagree.',
  },
  shotlist: {
    name: 'the shots',
    text: 'Every shot of the film, scene by scene, in the order it plays. Each picture is the version in the film; a place keeps every time I made it, so nothing redone is ever lost. Open one to see exactly what I fed the model.',
  },
  shotdetails: {
    name: 'shot details',
    text: 'One shot with its cards on the table: the prompt I sent, cut into its parts, and every picture and clip that went in with it. When a shot comes out wrong, the reason is usually on this page. Option-click anything to put it in front of me.',
    phone: 'One shot with its cards on the table: the prompt I sent, cut into its parts, and every picture and clip that went in with it. When a shot comes out wrong, the reason is usually on this page.',
  },
  previz: {
    name: 'previz',
    text: 'Previz is a rough, free preview of every scene, before a credit goes on video. I stage it with grey stand-ins in a grey 3D set, cameras where the real shots will be. Fix framing and timing here, then say yes to the storyboard.',
  },
  faces: {
    name: 'faces',
    text: 'Faces first: pick your cast. Tell me “older” or “kinder” in the chat and I’ll try again. The clothes and the voice follow each face, so take your time.',
  },
  clothing: {
    name: 'clothing',
    text: 'Now we dress them: pick one of three outfits. Each is shown on the face you picked, so you judge clothes on the actual person and not on a hanger. Or point me somewhere (“same coat, more worn”).',
  },
  sheet: {
    name: 'the sheet',
    text: 'Give the character sheet a yes, or tell me what’s off. It’s the reference I hand the video model: the face and outfit you picked, in three photos. The plain grey backdrop is on purpose, so your film’s light comes from the scenes.',
  },
  voices: {
    name: 'voices',
    text: 'Pick a voice for each character. You’ll hear a few: Higgsfield’s ready-made voices, one made to fit the face (which is why voices wait for faces), and variations. Your pick is how they sound in every scene.',
  },
  gate: {
    name: 'your picks',
    text: 'Pick what you like: nothing is filmed until you do. I mark the one I’d bet you’ll pick, so I learn your taste.',
  },
  elements: {
    name: 'video elements',
    text: 'Each speaking character gets a five-second clip: face, clothes and voice, saying one line. Every scene gets it as a reference, which keeps them the same from first scene to last. It’s real video, so each has a price and waits for your go-ahead.',
  },
  cast: {
    name: 'the cast',
    text: 'Everyone and everything in your film, in one place: the people who speak, the ones who don’t, and the objects. Each row shows how far that one has come, from face to video element, and whatever waits for your pick glows amber. Open a row to meet them up close.',
    phone: 'Everyone and everything in your film: the people who speak, the ones who don’t, and the objects. Amber means it waits for your pick.',
  },
  character: {
    name: 'this character',
    text: 'One character, one page. The face, the outfit, the character sheet (their reference photos), the voice and the short clip that carries them into the scenes. Each is built on the pick before it, so a new face means the rest is made again.',
  },
  object: {
    name: 'this object',
    text: 'One prop, one page: its picture, the scenes it turns up in, and inside and outside side by side if it has both. Props just need a yes. If one looks off, tell me how (“older wood”, “half the size”) and I’ll make it again.',
  },
  go: {
    name: 'the go',
    text: 'This is the one hard stop, and the expensive step. Every scene is here with its prompt (my written instructions for the video model), what goes into it, and the total in credits. Nothing is filmed until you say go.',
  },
  scenes: {
    name: 'scenes',
    text: 'After your go-ahead, every scene is filmed: one video each, a few shots long. This page lists them with their takes, the versions that came back. Open a scene to watch it and tell me what’s off.',
  },
  scene: {
    name: 'this scene',
    text: 'Watch this scene’s takes and pick the keeper. Each take is a separate try; tell me what’s wrong in plain words (“he looks into the camera”). Another take, or a redo of one shot, has its own price and waits for your word.',
  },
  newtakes: {
    name: 'new takes',
    text: 'Fresh from the oven: every take that came back since you last looked. Each one plays right in the cut, from the shot before it on, so you judge it in context, not in a vacuum. Use it, keep it for later or throw it out; one key each.',
    phone: 'Fresh from the oven: every take that came back since you last looked. Each one plays in the cut, from the shot before it. Use it, keep it for later or throw it out.',
  },
  edit: {
    name: 'the edit',
    text: 'Here your scenes become a film. Move and trim them on the timeline, or just tell me. Every change can be undone.',
    phone: '',
  },
  finish: {
    name: 'finishing',
    text: 'Finishing renders your film again at full quality, 1080p. Until now every take was a quick draft at 480p; these are the same frames, only sharper. It’s the other big cost, so it has its own price and waits for your go-ahead.',
  },
  sound: {
    name: 'sound',
    text: 'Sound comes once the picture is final, so it fits the cut exactly. You tell me where you still hear music in a take and I take it out (free, on your Mac), then you choose: a score I make on Higgsfield, with its price, or a track of your own. You set the mix on the Edit page.',
  },
  release: {
    name: 'the release',
    text: 'The finish line: your film’s master, with its subtitles and without, already at the loudness social apps expect, lands in the final-cuts folder. For each platform I write two or three options for every text: title, description, caption. The posting is yours: you post each one by hand.',
  },
  platform: {
    name: 'this platform',
    text: 'One platform at a time: tap one of my options for each text, rewrite it, or ask for another. Pick the cover from my frames, or any frame of the film. Then post it yourself with the steps below, and paste the link so I can keep the record.',
  },
  debrief: {
    name: 'the debrief',
    text: 'Now that the film is out, I get to be nosy. Where you changed what I proposed and I couldn’t tell why, I ask here. Tap an answer, write your own or skip one: it all helps the next film start closer to your taste.',
  },
  library: {
    name: 'the library',
    text: 'Every face, voice, character and place you’ve picked, kept across films. Reuse one instead of making it again: just tell me when you start a film (“the same narrator as last time”).',
  },
  experiments: {
    name: 'experiments',
    text: 'When a shot won’t come out right, I make it again two or three ways and put the results side by side here, with what each way cost. Play them together and tell me which one wins; anything I need from you first, a still to approve or a go for a paid way, waits at the top.',
    phone: 'When a shot won’t come out right, I make it two or three ways and put them side by side here. Tell me which one works.',
  },
  experiment: {
    name: 'this experiment',
    text: 'One shot, made two or three ways. “Play all together” starts them at the same moment, so you compare like with like. Tell me which way wins, or that none does; a paid way waits for your go here first.',
    phone: 'One shot, made two or three ways. Play them together and tell me which one wins.',
  },
  workshop: {
    name: 'the Workshop',
    text: 'Here we make characters that any of your Blender films can use. You tell me who it is in a line or two, my Modeler builds it by hand in your open Blender, or starts from a generated model or a file of yours, and each try comes back as a version you can turn around. Nothing goes into a film until you approve it.',
  },
  model: {
    name: 'a model',
    text: 'Turn it, look at how it stands, bends and speaks, and read the checks: they say plainly what failed. Tell me what to change and I make the next version beside this one, or approve it. It can have a voice of its own as well: you hear a few and choose. Those clicks are always yours, never mine.',
  },
};
