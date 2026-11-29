// A take whose cuts do not add up to its plan (for one, a take whose first cut was missed: 7
// shots shown where 8 were planned, and nothing said so). The server reads the plan (server/edit/takePlan.ts) and looks
// again when shots are missing (cutChoose.ts); when the count is still off, the take carries it: one quiet amber mark
// where its shots are listed (the Takes view, New takes), and Alma is told once when the take lands. A take corrected
// by hand (cuts.json) or with no plan known carries nothing.

export interface ShotCount {
  found: number;
  planned: number;
  /** Where the plan was read, in words ("the prompt it was sent with"). */
  from: string;
}

/** The count, when it is off: as many shots as cuts plus one against the plan's. */
export function shotCount(cuts: number[] | undefined, plan: { shots: number; from: string } | undefined): ShotCount | undefined {
  if (!cuts || !plan || plan.shots < 1) return undefined;
  const found = cuts.length + 1;
  return found === plan.shots ? undefined : { found, planned: plan.shots, from: plan.from };
}

const shots = (n: number) => `${n} ${n === 1 ? 'shot' : 'shots'}`;

/** The mark: "7 shots found, 8 planned". */
export const countWords = (c: ShotCount): string => `${shots(c.found)} found, ${c.planned} planned`;

/** What the mark means, for its tooltip. */
export function countTitle(c: ShotCount): string {
  return c.found < c.planned
    ? `The app found ${shots(c.found)} in this take; ${c.from} plans ${c.planned}. It looked again for soft cuts (a fade, a dissolve, a blur) and still found too few. A cut may be missed, often between two shots that look alike: watch the take. If one is missing, Alma writes its cuts in cuts.json and the take is split there.`
    : `The app found ${shots(c.found)} in this take; ${c.from} plans ${c.planned}. Every cut found is kept: the model sometimes adds one. Watch the take: if a cut is false, Alma writes the right cuts in cuts.json.`;
}

/** What Alma is told when the take lands: the line the thread shows, then what to do. */
export function countNote(take: string, file: string, c: ShotCount): { line: string; note: string } {
  const line = `${take} · ${countWords(c)}`;
  const what = c.found < c.planned
    ? `The harness found ${shots(c.found)} in ${file}; ${c.from} plans ${c.planned}. It looked again for soft cuts (fades, dissolves, blurs) near where the plan expects them and still found too few. Watch the take: if a cut was missed, write cuts.json in its folder with every cut in seconds (recipes/edit.md); if the model really made ${shots(c.found)}, leave it.`
    : `The harness found ${shots(c.found)} in ${file}; ${c.from} plans ${c.planned}. Every cut found is kept (the model sometimes adds a shot). Watch the take: if a cut is false, write cuts.json in its folder with the right cuts in seconds (recipes/edit.md); if the model added a shot, leave it.`;
  return { line, note: `${line}\n${what}` };
}

/** The line as the thread shows it: "S1 · take 2 · 7 shots found, 8 planned" (server/claude/accounts.ts reads it back). */
export const COUNT_LINE = / · \d+ shots? found, \d+ planned$/;
