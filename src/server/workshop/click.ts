// The owner's own click. Every button of the Workshop is theirs, approving above all, and Alma runs on the same Mac with
// permissions off. Three things stand between her and an approval, none of them a wall:
//  1. a request of the Workshop's buttons must carry what a browser puts on a page's own fetch, Sec-Fetch-Site:
//     same-origin, Sec-Fetch-Mode: cors, and the app's own address as its Origin, none of which a page can set. This only
//     deters: curl can send them;
//  2. a hook on her shell, her writes and her browser tools refuses such a call, and any write to a model's meta.json
//     (scripts/workshop-approve-hook.py: claude/almaSettings.ts);
//  3. every press of Approve, let through or refused, is a line here with the headers it came with
//     (harness/workshop-approvals.jsonl), written before the approval is made: one that cannot be written down is not
//     made. The line holds the version and one sum over the files it was handed in with. An approval in meta.json that
//     the model's last press does not stand behind, version and files alike, is not ready for a film (ready.ts), and approving
//     that version once more, with the same button and the same checks, is what makes it so.
// Choosing a model's default voice is such a click too, in the same log under `what: 'voice'` with one sum over the voice
// (its fal voice, its settings and its recording). The two never answer for each other: a line with a `what` is no press
// of Approve, so a voice changed without a click leaves the approved version ready and is itself left out (ready.ts).
//
// The owner may let an assistant of theirs approve for them (assistant.ts): one that works for them outside this app, never
// Alma or anybody she sends. Their click on that switch is a line here too (`what: 'assistant'`), and so is each approval such
// an assistant makes with `model.py approve`: `by: 'assistant'`, its name, what it looked at, `decision: 'approved'` and never
// 'clicked'. It counts only when the last click on the switch before it, in this log, let that very name approve: neither the
// switch's file nor a meta.json written by hand is enough. The owner's "Take it back" is a click of its own
// (`what: 'back'`), after which that approval counts no more.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import type { Despite } from '../../lib/workshop';
import { claudeConfig } from '../claude/config';

export const approvalsLog = (): string => path.join(claudeConfig().harnessDir, 'workshop-approvals.jsonl');

/** Why a request is not a click on the app's own page; undefined when it reads as one. `why`: the words, for a page that
 *  is not the Workshop's. */
export function notAClick(headers: Headers, why = 'This is the owner’s own button: it works only from the Workshop page, in a browser'): string | undefined {
  let from: string | undefined;
  try { from = new URL(headers.get('origin') ?? '').host; } catch { from = undefined; }
  const own = !!from && [headers.get('host'), headers.get('x-forwarded-host')].includes(from);
  if (own && headers.get('sec-fetch-site') === 'same-origin' && headers.get('sec-fetch-mode') === 'cors') return undefined;
  return why;
}

/** The headers that say where a request came from, as they came. Never a cookie. */
const ORIGIN = ['host', 'origin', 'referer', 'sec-fetch-site', 'sec-fetch-mode', 'sec-fetch-dest', 'user-agent', 'x-forwarded-for', 'x-forwarded-host', 'forwarded', 'cf-connecting-ip', 'tailscale-user-login'] as const;
export function originOf(headers: Headers): Record<string, string> {
  return Object.fromEntries(ORIGIN.flatMap((k) => { const v = headers.get(k); return v === null ? [] : [[k, v.slice(0, 300)]]; }));
}

/** `files`: one sum over the version's files as handed in (library/models.ts handedInAs), so a press says yes to them and
 *  not to whatever meta.json calls that version later. `clicked`: let through (written before the approval is made); `refused`: not a click; `not made`: a click the model
 *  could not take (no such version, already approved, changed files). */
export interface ApprovalLine { at: string; model: string; v: number | null; /** Not an approval: a default voice, a paid job's go, the switch for an assistant, an assistant's approval taken back. */ what?: 'voice' | 'job' | 'assistant' | 'back'; /** The switch as it was clicked. */ on?: boolean; /** An approval that is no click: an assistant's, its name and what it looked at. */ by?: 'assistant'; name?: string; looked?: string; /** What the checks found that it let stay, and why. */ despite?: Despite[]; /** The voice's sum (voice.ts voiceSum). */ voice?: string; /** A paid job's quote, its sum as the card has it, and the answer: the tool that pays reads them here (studio/tools/fal/fallib.py _pressed). */ quote?: string; sum?: string; yes?: boolean; files?: string; decision: 'clicked' | 'approved' | 'refused' | 'not made'; why?: string; origin: Record<string, string> }

export async function logApproval(line: Omit<ApprovalLine, 'at'>): Promise<void> {
  const file = approvalsLog();
  await fs.mkdir(path.dirname(file), { recursive: true });
  await fs.appendFile(file, `${JSON.stringify({ at: new Date().toISOString(), ...line })}\n`);
}

/** The log's lines in their order. A line that does not read is skipped. */
async function lines(): Promise<ApprovalLine[]> {
  const text = await fs.readFile(approvalsLog(), 'utf8').catch(() => '');
  return text.split('\n').flatMap((l) => {
    try { const x = JSON.parse(l) as ApprovalLine | null; return x && typeof x === 'object' && !Array.isArray(x) ? [x] : []; } catch { return []; }
  });
}

/** The presses of one kind that counted, as logged: let through, and not taken back by a `not made` line of the same
 *  press after it (`same`). */
async function counted(mine: (x: ApprovalLine) => boolean, same: (a: ApprovalLine, b: ApprovalLine) => boolean): Promise<ApprovalLine[]> {
  const out: ApprovalLine[] = [];
  for (const x of await lines()) {
    if (!mine(x)) continue;
    if (x.decision === 'clicked') out.push(x);
    else if (x.decision === 'not made') {
      const i = out.findLastIndex((c) => c.model === x.model && same(c, x));
      if (i >= 0) out.splice(i, 1);
    }
  }
  return out;
}

/** The approvals that count, in their order: the owner's presses, and those an assistant made while the owner's switch, as
 *  this log has it at that place, let it. */
export async function clicks(): Promise<ApprovalLine[]> {
  const out: ApprovalLine[] = [];
  const switched: ApprovalLine[] = [];
  const back: { model: string; v: number | null; at: number; /** What it took; none when nothing counted. */ line?: ApprovalLine }[] = [];
  const last = (x: ApprovalLine, by: ApprovalLine['by']) => out.findLastIndex((c) => c.model === x.model && c.v === x.v && c.by === by);
  for (const x of await lines()) {
    if (x.what === 'assistant') {
      if (x.decision === 'clicked') switched.push(x);
      else if (x.decision === 'not made') switched.pop();
    } else if (x.what === 'back') {
      if (x.decision === 'clicked') {
        const i = last(x, 'assistant');
        back.push({ model: x.model, v: x.v, at: i, ...(i >= 0 ? { line: out.splice(i, 1)[0] } : {}) });
      } else if (x.decision === 'not made') {
        // undoes the press it is of, never an older one that was made
        const k = back.findLastIndex((b) => b.model === x.model && b.v === x.v);
        const was = k >= 0 ? back.splice(k, 1)[0] : undefined;
        if (was?.line) out.splice(was.at, 0, was.line);
      }
    } else if (x.what === undefined) {
      const now = switched.at(-1);
      const may = x.by === undefined ? x.decision === 'clicked' : x.by === 'assistant' && x.decision === 'approved' && now?.on === true && !!x.name && now.name === x.name && !!x.looked?.trim();
      if (may) out.push(x);
      else if (x.decision === 'not made') { const i = last(x, x.by); if (i >= 0) out.splice(i, 1); }
    }
  }
  return out;
}

/** The owner's last click on the switch for an assistant; undefined when there is none. */
export const lastSwitch = async (): Promise<{ on: boolean; name: string } | undefined> => {
  const x = (await counted((l) => l.what === 'assistant', () => true)).at(-1);
  return x && { on: x.on === true, name: x.name ?? '' };
};
/** The presses that chose a default voice. */
export const voiceClicks = (): Promise<ApprovalLine[]> => counted((x) => x.what === 'voice', (a, b) => a.voice === b.voice);

/** The owner's yeses to paid jobs. */
export const jobClicks = (): Promise<ApprovalLine[]> => counted((x) => x.what === 'job' && x.yes === true, (a, b) => a.quote === b.quote && a.sum === b.sum && b.yes === true);

/** The press that stands behind a model's approved version: its last one that counted, when that was for this version
 *  with these files. Nothing of meta.json's own is asked (its times, its order, an older approval): it can be rewritten,
 *  and this cannot be without this log too. A line with no `files` (none was ever written outside a test) stands behind
 *  nothing; pressing Approve once more mends that, as it does every other case. `by`: whose approval meta.json calls it;
 *  the owner's press stands behind either, an assistant's only behind its own. */
export type Behind = 'yes' | 'never' | 'other version' | 'other files';
export function pressBehind(model: string, v: number, files: string | undefined, pressed: ApprovalLine[], by: 'owner' | 'assistant' = 'owner'): Behind {
  const mine = pressed.filter((c) => c.model === model);
  if (!mine.some((c) => c.v === v)) return 'never';
  const last = mine[mine.length - 1];
  if (last.v === v && last.by === 'assistant' && by === 'owner') return 'never';          // (an assistant's approval, written down as the owner's)
  return last.v !== v ? 'other version' : files !== undefined && last.files === files ? 'yes' : 'other files';
}
