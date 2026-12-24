// The owner's own click. Every button of the Workshop is theirs, approving above all, and Alma runs on the same Mac with
// permissions off. Three things stand between her and an approval, none of them a wall:
//  1. a request of the Workshop's buttons must carry what a browser puts on a page's own fetch, Sec-Fetch-Site:
//     same-origin, Sec-Fetch-Mode: cors, and the app's own address as its Origin, none of which a page can set. This only
//     deters: curl can send them;
//  2. a hook on her shell, her writes and her browser tools refuses such a call, and any write to a model's meta.json
//     (scripts/workshop-approve-hook.py: claude/almaSettings.ts);
//  3. every press of Approve, let through or refused, is a line here with the headers it came with
//     (harness/workshop-approvals.jsonl), written before the approval is made: one that cannot be written down is not
//     made. An approval in meta.json that no line here stands behind is not ready for a film (ready.ts), and approving
//     that version once more, with the same button and the same checks, is what makes it so.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { claudeConfig } from '../claude/config';

export const approvalsLog = (): string => path.join(claudeConfig().harnessDir, 'workshop-approvals.jsonl');

/** Why a request is not a click on the app's own page; undefined when it reads as one. */
export function notAClick(headers: Headers): string | undefined {
  let from: string | undefined;
  try { from = new URL(headers.get('origin') ?? '').host; } catch { from = undefined; }
  const own = !!from && [headers.get('host'), headers.get('x-forwarded-host')].includes(from);
  if (own && headers.get('sec-fetch-site') === 'same-origin' && headers.get('sec-fetch-mode') === 'cors') return undefined;
  return 'This is the owner’s own button: it works only from the Workshop page, in a browser';
}

/** The headers that say where a request came from, as they came. Never a cookie. */
const ORIGIN = ['host', 'origin', 'referer', 'sec-fetch-site', 'sec-fetch-mode', 'sec-fetch-dest', 'user-agent', 'x-forwarded-for', 'x-forwarded-host', 'forwarded', 'cf-connecting-ip', 'tailscale-user-login'] as const;
export function originOf(headers: Headers): Record<string, string> {
  return Object.fromEntries(ORIGIN.flatMap((k) => { const v = headers.get(k); return v === null ? [] : [[k, v.slice(0, 300)]]; }));
}

/** `clicked`: let through (written before the approval is made); `refused`: not a click; `not made`: a click the model
 *  could not take (no such version, already approved, changed files). */
export interface ApprovalLine { at: string; model: string; v: number | null; decision: 'clicked' | 'refused' | 'not made'; why?: string; origin: Record<string, string> }

export async function logApproval(line: Omit<ApprovalLine, 'at'>): Promise<void> {
  const file = approvalsLog();
  await fs.mkdir(path.dirname(file), { recursive: true });
  await fs.appendFile(file, `${JSON.stringify({ at: new Date().toISOString(), ...line })}\n`);
}

/** The presses that made an approval, as logged: let through, and not taken back by a `not made` line after it. A line
 *  that does not read is skipped. */
export async function clicks(): Promise<ApprovalLine[]> {
  const text = await fs.readFile(approvalsLog(), 'utf8').catch(() => '');
  const out: ApprovalLine[] = [];
  for (const l of text.split('\n')) {
    let x: ApprovalLine | null;
    try { x = JSON.parse(l) as ApprovalLine | null; } catch { continue; }
    if (x?.decision === 'clicked') out.push(x);
    else if (x?.decision === 'not made') {
      const i = out.findLastIndex((c) => c.model === x.model && c.v === x.v);
      if (i >= 0) out.splice(i, 1);
    }
  }
  return out;
}

/** How long after its press an approval may be stamped (the version's files are summed in between). */
const WITHIN_MS = 120_000;

/** The versions of a model with an approval that no press here stands behind. A press of Approve stands behind the
 *  approval it made, and behind any earlier one of the same version: the owner looked at that version and said yes. */
export function withoutClick(model: string, approvals: { v: number; at: string }[], pressed: ApprovalLine[]): number[] {
  const mine = pressed.filter((c) => c.model === model);
  return [...new Set(approvals.filter((a) => !mine.some((c) => c.v === a.v && Date.parse(c.at) > Date.parse(a.at) - WITHIN_MS)).map((a) => a.v))];
}
