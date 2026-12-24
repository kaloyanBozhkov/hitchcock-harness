// The Workshop's rules and words that the page and the server share: how many rounds go by before Alma asks, what a
// version's checks come to at a glance, and what its rig and mouth are in plain words. Pure: no React, no node.
// The checks come from the version's review sheet (studio/tools/blender/README.md, The review sheet).

/** Rounds of one model before Alma asks how to go on, instead of the next one starting by itself. */
export const ROUND_CAP = 3;

/** What one round of notes, or a brief, may hold (model.py's own limit). */
export const WORDS_MAX = 4000;
export const NAME_MAX = 40;
export const HEIGHT_MIN = 0.05;
export const HEIGHT_MAX = 20;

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
