// The Workshop's rules and words that the page and the server share: how many rounds go by before Alma asks, what a
// version's checks come to at a glance, and what its rig and mouth are in plain words. Pure: no React, no node.
// The checks come from the version's review sheet (studio/tools/blender/README.md, The review sheet).

/** Rounds of one model before Alma asks how to go on, instead of the next one starting by itself. */
export const ROUND_CAP = 3;

/** What one round of notes, or a brief, may hold (model.py's own limit). */
export const WORDS_MAX = 4000;
export const NAME_MAX = 40;
/** What a new model starts from: shapes built by hand, a model generated on fal.ai, or a file (model.py's own words). */
export type Start = 'build' | 'generate' | 'refine';
export const STARTS: readonly Start[] = ['build', 'generate', 'refine'];
/** The model files a start can be made from: whole in one file (model.py FILES). */
export const MODEL_FILES = ['.glb', '.vrm', '.fbx', '.blend'] as const;
export const isModelFile = (name: string): boolean => MODEL_FILES.some((e) => name.toLowerCase().endsWith(e));
export const isPicture = (name: string): boolean => /\.(png|jpe?g|webp)$/i.test(name);
/** Where a file came from, in the owner's words. */
export const FROM_MAX = 300;
export const HEIGHT_MIN = 0.05;
export const HEIGHT_MAX = 20;

/** Metres: the height a style's new character starts at, and the least and the most one passes its checks at. */
export interface Heights { start: number; least: number; most: number }
const metres = (n: number): string => (Number.isInteger(n) ? n.toFixed(1) : String(n));
/** The height the form starts at; 1.0 where the style's own is not known. */
export const startHeight = (h: Heights | undefined): string => metres(h?.start ?? 1);
const KIND_OF: Record<Start, string> = { build: 'characters built by hand', generate: 'generated characters', refine: 'characters like this' };
export const heightHint = (style: string, h: Heights | undefined, start: Start = 'build'): string =>
  `The height counts everything, a hat too.${h ? ` In the ${style} style, ${KIND_OF[start]} pass their checks from ${metres(h.least)} to ${metres(h.most)} m.` : ''}`;
/** What to know before making one of another height; undefined inside the range, or with none known. */
export const heightWarning = (n: number, h: Heights | undefined, start: Start = 'build'): string | undefined =>
  (h && Number.isFinite(n) && (n < h.least || n > h.most) ? `${start === 'build' ? 'Built by hand, a' : start === 'generate' ? 'Generated, a' : 'A'} character ${metres(n)} m tall usually fails its checks. You can go on all the same.` : undefined);

/** Euros as the page says them: "€0.19", "€10". */
export const euros = (n: number): string => (n > 0 && n < 0.005 ? 'under €0.01' : `€${Number.isInteger(n) ? n : n.toFixed(2)}`);
/** What the services ask, which count in dollars: "about $0.20", "under $0.01". */
export const dollars = (n: number): string => (n > 0 && n < 0.005 ? 'under $0.01' : `about $${n.toFixed(2)}`);

/** Minutes after which a job that is under way may be asked after, whatever Alma is doing. */
const LONG_MIN = 15;
export const longAgo = (at?: string): boolean => !!at && Date.now() - Date.parse(at) > LONG_MIN * 60_000;
/** Whether voices the owner said yes to are still to come, so that no others are asked for: not when they will never be sent
 *  (`why`), and not when they are long overdue, since fal may no longer have what it made. */
export const voicesComing = (j: { kind: string; state: string; at?: string; why?: string }): boolean =>
  j.kind.startsWith('voice') && ((j.state === 'given' && !j.why) || (j.state === 'making' && !!j.at && !longAgo(j.at)));

/** A preset's name as it is said: "Deep_Voice_Man" is Deep Voice Man, Kokoro's "am_adam" is Adam. */
export const voiceName = (id: string): string => { const v = id.replace(/^[a-z]{2}_(?=[a-z])/, '').replace(/_/g, ' '); return v.charAt(0).toUpperCase() + v.slice(1); };

/** How high a voice is, for the ear: a man's usual pitch is low, a woman's or a child's high. */
export const pitchWord = (hz: number): string => (hz < 140 ? 'low' : hz < 185 ? 'medium' : 'high');

export type GateResult = 'pass' | 'warn' | 'fail' | 'not_run' | 'n/a' | 'unknown';
export interface Measure { name: string; value: number | string | null; limit: string | null; state: 'ok' | 'fail' | 'warn' | 'reported'; note?: string }
export interface Gate { key: string; title: string; result: GateResult; failed: string[]; measures: Measure[] }

const RESULTS: readonly GateResult[] = ['pass', 'warn', 'fail', 'not_run', 'n/a'];
/** A result as written; a word nobody knows is "unknown", never a pass. */
export const gateResult = (v: unknown): GateResult => (RESULTS.includes(v as GateResult) ? (v as GateResult) : 'unknown');

export const GATE_WORD: Record<GateResult, string> = {
  pass: 'Passed', warn: 'Passed, with a warning', fail: 'Failed', not_run: 'Not checked', 'n/a': 'Not needed', unknown: 'Not known',
};
/** What each check looks at, for someone who never opened Blender. */
export const GATE_ABOUT: Record<string, string> = {
  import: 'the size, the pose and the proportions', rig: 'the bones, and how the body bends', face: 'the mouth and the blink', scene: 'standing, walking, sitting and reaching',
};

export type Tone = 'ok' | 'warn' | 'bad' | 'unknown';
export interface Verdict { tone: Tone; words: string }

/** A version's checks in one line, the worst first: a failure is never hidden behind what passed, and a check that did
 *  not run is never counted as one that did. */
export function verdict(gates: Pick<Gate, 'title' | 'result'>[] | undefined): Verdict {
  if (!gates?.length) return { tone: 'unknown', words: 'No checks were kept with this version' };
  const of = (...r: GateResult[]) => gates.filter((g) => r.includes(g.result)).map((g) => g.title);
  const failed = of('fail');
  const warned = of('warn');
  const open = of('not_run');
  const dark = of('unknown');
  const passed = of('pass');
  if (!failed.length && !warned.length && !open.length && !dark.length) return passed.length ? { tone: 'ok', words: 'All checks passed' } : { tone: 'unknown', words: 'Nothing here needed a check' };
  const words = [
    failed.length ? `Failed: ${failed.join(', ')}` : '',
    warned.length ? `A warning: ${warned.join(', ')}` : '',
    open.length ? `Not checked: ${open.join(', ')}` : '',
    dark.length ? `Not known: ${dark.join(', ')}` : '',
  ].filter(Boolean).join(' · ');
  return { tone: failed.length ? 'bad' : warned.length ? 'warn' : 'unknown', words };
}

/** What stands against approving a version, in one line for the second press; undefined when nothing does. */
export function againstApproving(v: { gates?: Gate[]; sheet: boolean; noSheet?: string }): string | undefined {
  const said = verdict(v.gates);
  const parts = [said.tone === 'ok' ? '' : `${said.words}.`, v.noSheet ? 'It has no review sheet of its own.' : !v.sheet ? 'It has no review sheet.' : ''].filter(Boolean);
  return parts.length ? parts.join(' ') : undefined;
}

/** "Let my assistant approve for me" (server/workshop/assistant.ts): whether it is on, and what the assistant is called. */
export interface Assistant { on: boolean; name: string }
export const ASSISTANT_NAME_MAX = 40;
/** What a check found that an assistant approved a version despite: a warning or a failure, in the check's own words, and why it may stay. */
export interface Despite { result: 'warn' | 'fail'; said: string; reason: string }
/** An approval an assistant made for the owner: who, what it looked at, when, and what the checks found that it let stay. */
export interface ForYou { name: string; looked: string; at: string; despite?: Despite[] }
/** What the switch allows and what it does not, in the page's words. */
export const ASSISTANT_MAY = 'It may approve a character’s new version for you. It says what it looked at, and for each warning or failed check why that may stay. This switch allows nothing else: no spending money, no paid voices, no deleting.';
/** `waits`: it is the newest version and no round is open, so it is the owner's to decide on again. */
export const TAKEN_BACK = (v: number, waits: boolean): string => `${waits ? `v${v} waits for you again.` : `v${v} is no longer approved, and only you can approve it again.`} Films that already have it keep theirs.`;

/** Where a model stands, in one line for its page's title (`next`), its bar (`bar`) and its card on the list. The version
 *  films get is always the approved one, which need not be the newest. */
export interface Standing { newest?: number; open?: { v: number; round: number; mine: boolean }; approved?: number; notReady?: boolean; newestApproved?: boolean; waits: boolean; rounds: number }
export function standing(s: Standing): { next: string; bar: string } {
  const { newest: n, approved: a } = s;
  const films = a === undefined ? '' : s.notReady ? `v${a} is approved, but films cannot use it yet` : `v${a} is approved, and films get it`;
  if (s.open) {
    const made = s.open.v === 1 ? 'Round 1 is open. The first version shows here once the Modeler hands it in.' : `Round ${s.open.round} is open, from ${s.open.mine ? 'your notes' : 'what Alma asked for'}. It makes v${s.open.v}.`;
    return { next: films ? `${made} Meanwhile ${films}.` : made, bar: films || `v${s.open.v} is being made` };
  }
  if (n === undefined) return { next: '', bar: '' };
  if (a === n) return { next: `${films}. A change makes a new version, and v${a} stays as it is.`, bar: films };
  const newer = s.newestApproved ? `v${n} is newer, and was approved before` : `v${n} is newer and not approved`;
  if (a !== undefined && !s.waits) return { next: `${films}. ${newer}.`, bar: `v${a} is approved; ${newer}` };
  return { next: `v${n} waits for you: turn it, read the checks, then approve it or give notes.${films ? ` Until then ${films}.` : ''}`, bar: a === undefined ? `v${n} waits for you` : `v${n} waits for you; films get v${a}` };
}

/** What a press answered in words, on the page until the next press, or until the owner puts it away. A refusal is about
 *  the model as it was, so it goes once that has moved on; `keep` is for what still holds then (Alma did not get the
 *  message of the very press that opened the round). */
export interface Said { text: string; keep?: boolean }
export const onceMoved = (s: Said | undefined): Said | undefined => (s?.keep ? s : undefined);

export interface RigFacts { kind: string; map?: string | null }
export interface FaceFacts { mouth?: string; blink?: string | boolean | null }

/** The rig's path as the tools name it, A to D; undefined for one the model brought itself (review_sheet.py rig_path). */
export const rigPath = (r: RigFacts): string | undefined => (r.kind === 'auto_weights' && r.map ? 'D' : ({ rigid_parts: 'A', auto_weights: 'B', external: 'C' } as Record<string, string>)[r.kind]);
/** "path B, a skin that bends" */
export function rigWords(r: RigFacts | null | undefined): string {
  if (!r) return 'no rig yet';
  const path = rigPath(r);
  const what = path === 'A' ? 'stiff parts' : path === 'B' ? 'a skin that bends' : path === 'C' ? 'the rig it came with' : path === 'D' ? 'a bought rig' : r.kind === 'own' ? 'its own rig and movements' : r.kind;
  return path ? `path ${path}, ${what}` : what;
}
/** "drawn mouth, blinks" */
export function faceWords(f: FaceFacts | null | undefined): string {
  if (!f) return 'no mouth yet';
  const mouth = f.mouth === 'texture' ? 'drawn mouth' : f.mouth ? 'its own mouth shapes' : 'no mouth';
  return `${mouth}, ${f.blink ? 'blinks' : 'does not blink'}`;
}

/** A film character's voice that came with a character of the Workshop, as its pages call it: its own, or the one of a character
 *  that was in its place before. */
export const WORKSHOP_VOICES = ['Its own voice, from the Workshop', 'From the Workshop, the voice of the character before this one'];
