// A talk: the owner tells something on their phone, in parts, and the film comes after (/talk, /api/talks). What the app answers
// about one, and what the page may send. No film belongs to it; its files are in studio/assets/talks/<slug>/.

/** What can be spoken, one a part. */
export const LANGUAGES = [['en', 'English'], ['bg', 'Bulgarian']] as const;
export type Language = (typeof LANGUAGES)[number][0];
export const isLanguage = (x: unknown): x is Language => LANGUAGES.some(([l]) => l === x);

/** What a recording can be: Safari's, Chrome's, and what a file from elsewhere is, too. */
export const SOUND_KINDS = ['m4a', 'webm', 'mp3', 'wav'] as const;
export type SoundKind = (typeof SOUND_KINDS)[number];
export const isSoundKind = (x: unknown): x is SoundKind => SOUND_KINDS.some((k) => k === x);
/** All of a part, at most. */
export const PART_BYTES = 200 * 1024 * 1024;

/** One piece of a recording, at most (Next hands on only the first 10 MB of a request). */
export const PIECE_BYTES = 4 * 1024 * 1024;
/** The page ends a part by itself here, and keeps it. */
export const PART_SECONDS = 30 * 60;

/** Where a recording's words stand. kept: here, and nobody writes it down (it is left out, say) · waits: its turn comes ·
 *  writing: `percent`, or `why` it takes longer (a language's model comes to the Mac first, once) · written: `text` · nothing: no words were heard in it · failed: `why`, and it can be tried again. */
export type WordsState = 'kept' | 'waits' | 'writing' | 'written' | 'nothing' | 'failed';

export interface TalkRecording {
  /** "P02-1", and "P02-2" once it was recorded again. */
  id: string;
  /** The id the page gave it (`take`), so that it knows its own. */
  take: string;
  /** To the tenth. */
  seconds: number;
  /** When it began. */
  at: string;
  /** It was cut off: here is what came up to then. */
  cut?: true;
  /** Its address, for a player. */
  sound: string;
}

/** What stands at one place: Whisper's words `n` to `to` (the same when it is one), as the owner put them right, if they did: then `text` is
 *  theirs, of one word or more, and `heard` is Whisper's. */
export interface TalkWord { n: number; to: number; text: string; /** Whisper was not sure of it. */ unsure?: true; heard?: string }
/** What one mend can hold, at most. */
export const MEND_LETTERS = 80;

/** `id` to `sound` are the recording that counts. */
export interface TalkPart extends TalkRecording {
  /** "P02", for files and presses. Given once, when the recording begins, and never to another, so one can be missing. */
  part: string;
  /** The number a person reads, the same everywhere: its place among all parts of the talk, also the ones left out. A late part that goes
   *  back to its place moves those after it. */
  n: number;
  language: Language;
  /** Left out by the owner. */
  out?: true;
  state: WordsState;
  percent?: number;
  why?: string;
  /** A paragraph and the second it begins at; its words one by one, to be tapped. */
  text?: { at: number; text: string; words?: TalkWord[] }[];
  /** Seconds where somebody clearly speaks and no words were written down. */
  unwritten?: { at: number; to: number }[];
  /** Its other recordings: each stays, and any of them can count again (`use`). */
  others?: TalkRecording[];
}

/** A recording on its way: some of it is here and its end is not. */
export interface Coming { take: string; part: string; /** The place it has, or gets. */ n: number; at: string; bytes: number }

/** `slug`: the talk's folder and address, 2026-12-29-k7qd: a day and some letters, never its title, which can be private.
 *  `GET /api/talks/<slug>`, and the answer to `end` and to every press. */
export interface TalkView {
  slug: string;
  title: string;
  /** What to talk about, as the director asked it. */
  prompts: string[];
  /** What the next part is spoken in. */
  language: Language;
  /** It goes up with every press, and a press carries the one it saw. A recording that arrives leaves it as it is. */
  rev: number;
  /** In the order they were begun. */
  parts: TalkPart[];
  coming: Coming[];
  /** The owner said so. A part begun afterwards opens the talk again. */
  done: boolean;
  /** Done, and every part that counts is written down. */
  complete: boolean;
  /** The files with the text are not as far as this page: look again. */
  behind?: true;
  /** False: the Mac's disk is nearly full, and no recording can begin. */
  room: boolean;
}

/** One line of `GET /api/talks`. `seconds` and `parts`: of what counts. */
export interface TalkCard { slug: string; title: string; at: string; seconds: number; parts: number; state: 'open' | 'done' | 'complete' }
/** `GET /api/talks`, the newest first. `POST /api/talks` {title?, language?} answers the new one's TalkView (201). */
export interface TalkList { talks: TalkCard[]; room: boolean }

/** `POST …/begin`. The same `take` again changes nothing and says how much of it is here, whatever became of it: one that
 *  ended, or was closed meanwhile, goes on with the next piece, with all that came before. It is the same part, and the longer one counts. `part`: this is that part, recorded again.
 *  `spare`: only beside the one that counts, however long it is and however it ends, until the owner says otherwise (`use`). It can be said
 *  at any time, in another `begin` of the same `take`, also when that one counts already: then the one before counts again.
 *  `file`: it was made elsewhere, and picked on the page: what is wrong with it is said in other words. */
export interface BeginBody { take: string; ext: SoundKind; language: Language; part?: string; spare?: true; file?: true }
/** The answer to `begin` and `piece`: how many bytes of this recording the Mac has. The page goes on from there, whatever it thought. */
export interface Have { have: number }
/** `POST …/piece` is the bytes, with these headers: whose they are, and the place of the first. */
export const TAKE_HEADER = 'x-take';
export const OFFSET_HEADER = 'x-offset';
/** `POST …/end`. `bytes`: all of them. `how`: the owner paused it · the part was full · something cut it off (a call, the lock screen).
 *  One recorded again and cut off counts only when it is longer than what it was to replace. */
export interface EndBody { take: string; bytes: number; how: 'stop' | 'full' | 'cut'; seen?: Seen }
/** What the phone did while it recorded, for whoever has to find out why sound is missing: times in seconds since it began, by the clock on
 *  the wall. No words and nothing personal. `hidden`: the page was out of sight (the screen locked, another app) · `muted`: the phone took
 *  the microphone away · `still`: nothing of the page ran · `lock`: what became of keeping the screen on · `dark`: what the recorder handed
 *  out while the page was hidden · `bytes`: all it handed out · `end`: why it ended. `talk.py seen` shows it. */
export interface Seen { by: string; seconds: number; hidden: [number, number?][]; muted: [number, number?][]; still: [number, number?][]; lock: [number, string][]; dark: { pieces: number; bytes: number }; bytes: number; end: string }

/** The presses, `POST …/<act>`. */
export interface TalkActs {
  /** Leave a part out, or take it back in. */
  out: { part: string; out: boolean; rev: number };
  /** What a part was spoken in, which writes it down again; without `part`, what the next one will be. */
  language: { part?: string; language: Language; rev: number };
  /** Another recording of the part counts. */
  use: { part: string; id: string; rev: number };
  /** I'm done. What is still on its way is closed with what came. */
  done: { rev: number };
  /** Words put right, in any part: `id` is the recording that counts there, `from` and `to` are places as TalkWord has them. Without
   *  `text` it is as it was heard again. All of them or none; the answer has the new text already. */
  mend: { changes: { part: string; id: string; from: number; to: number; text?: string }[]; rev: number };
  /** Write it down again. */
  again: { part: string; rev: number };
}

/** Every refusal, in words for the page. By status: 400 a bad field · 403 not the page · 404 no such talk, part or act · 409 `have`: a
 *  piece (or the end) that does not fit what is here, go on from there; `stale`: another tab changed something, look again; `saved`: it is made, and the text comes later (`behind`); none of them:
 *  not now (4 on their way that still move, 50 parts) · 410 no such recording was begun here (or its beginning was lost): begin it, and go on from `have` · 413 a
 *  piece over 4 MB, or a recording over 200 MB: end it · 422 not a sound recording, or no sound in it · 507 no room on the disk; try later. */
export interface TalkError { error: string; have?: number; stale?: true; saved?: true }
