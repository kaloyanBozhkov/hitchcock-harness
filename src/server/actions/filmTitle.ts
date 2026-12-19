// A title for a film started with the title left empty. It is made before new_film.py runs, so the folder, the code,
// films.txt, brief.md, the cards and the thread all carry it from the start. One short one-shot call to the Claude Code CLI
// on the user's own login (a small model, no tools, no session kept); when that fails, times out or says nothing
// usable, the first meaningful words of the idea, and with no idea either "Untitled" and the date. Titling never
// stops a film from starting. Dry run and the tests never call Claude: see setTitler.
import { spawn } from 'node:child_process';
import os from 'node:os';
import { claudeConfig } from '../claude/config';
import { almaEnv } from '../claude/reserve';
import { accountEnv, accountHomes } from '../claude/accounts';
import { isNoTitle } from '@/lib/newFilm';

export { isNoTitle };

export const TITLE_MAX = 60;

/** The model's answer made into a title: the first line that holds letters, without quotes, markdown, a "Title:"
 *  label or trailing punctuation, no "/", at most 5 words and TITLE_MAX characters. '' when nothing usable is left. */
export function cleanTitle(raw: string): string {
  const line = raw.split(/\r?\n/).map((l) => l.trim()).find((l) => /[\p{L}\p{N}]/u.test(l)) ?? '';
  let t = line
    .replace(/^(#+|[-*•>]+)\s*/, '')
    .replace(/^\*\*(.*)\*\*$/, '$1')
    .replace(/^(film\s+)?title\s*[:：-]\s*/i, '')
    .replace(/[*_`]/g, '')
    .replace(/\//g, ' ')
    .replace(/^["'“”‘’«»„]+|["'“”‘’«»„]+$/g, '')
    .replace(/[\s.,;:!?…"'“”‘’«»-]+$/, '')
    .replace(/^["'“”‘’«»„\s]+/, '')
    .replace(/\s+/g, ' ')
    .trim();
  const words = t.split(' ');
  if (words.length > 5) t = words.slice(0, 5).join(' ');
  if (t.length > TITLE_MAX) t = t.slice(0, TITLE_MAX).replace(/\s+\S*$/, '') || t.slice(0, TITLE_MAX);
  t = t.replace(/[\s.,;:!?…-]+$/, '').trim();
  if (!/[A-Za-z0-9]/.test(t.normalize('NFKD'))) return '';   // the folder name needs letters or digits
  return isNoTitle(t) ? '' : t;
}

const SMALL = new Set(['a', 'an', 'the', 'and', 'or', 'but', 'of', 'in', 'on', 'at', 'to', 'for', 'with', 'by', 'from', 'is', 'are', 'was', 'be', 'it', 'its', 'this', 'that', 'about', 'as', 'into', 'so', 'i', 'we', 'you', 'my', 'our', 'me', 'please', 'film', 'video', 'story', 'idea', 'short', 'make', 'want', 'alma']);

/** Without Claude: the first four meaningful words of the idea in title case ("a man who sells his shadow" → Man Who
 *  Sells Shadow); with no idea, "Untitled" and the date. */
export function fallbackTitle(idea: string, now = new Date()): string {
  const words = idea.normalize('NFKD').replace(/[̀-ͯ]/g, '').replace(/['’]/g, '').split(/[^A-Za-z0-9]+/).filter(Boolean);
  const kept = words.filter((w) => !SMALL.has(w.toLowerCase()) && (w.length > 1 || /\d/.test(w))).slice(0, 4);
  if (kept.length) return kept.map((w) => w[0].toUpperCase() + w.slice(1).toLowerCase()).join(' ');
  const d = now.toISOString().slice(0, 10);
  return `Untitled ${d}`;
}

/** What the titler is given. */
export interface TitleAsk { idea: string; files: string[] }
/** A titler answers with the model's raw text, or undefined; it may throw. */
export type Titler = (ask: TitleAsk, signal: AbortSignal) => Promise<string | undefined>;

export const TITLE_TIMEOUT_MS = 20_000;

export function titlePrompt(ask: TitleAsk): string {
  const idea = ask.idea.trim().slice(0, 6000) || '(no idea text)';
  const files = ask.files.length ? `\n\nFiles attached with the idea: ${ask.files.join(', ')}` : '';
  return `Give this short film one title: 1 to 5 words, no quotes, no full stop at the end, nothing else in the answer.\n\nThe idea:\n\n${idea}${files}`;
}

/** The real titler: `claude -p` on the user's own login (no API key: almaEnv drops it, and no reserve key is passed),
 *  Haiku, no tools, no MCP servers, no session saved, in the temp folder so no project's CLAUDE.md is read. */
export const claudeTitler: Titler = (ask, signal) => new Promise((resolve, reject) => {
  const { claudeBin } = claudeConfig();
  const args = ['-p', '--model', 'haiku', '--output-format', 'text', '--no-session-persistence', '--tools', '', '--strict-mcp-config',
    '--disable-slash-commands', '--system-prompt', 'You name short films. Answer with the title only.'];
  const child = spawn(claudeBin, args, { cwd: os.tmpdir(), env: accountEnv(almaEnv(process.env), accountHomes()[0]), stdio: ['pipe', 'pipe', 'ignore'], signal });
  let out = '';
  child.stdout.setEncoding('utf8');
  child.stdout.on('data', (d: string) => { if (out.length < 4000) out += d; });
  child.on('error', reject);
  child.on('close', (code) => (code === 0 ? resolve(out) : reject(new Error(`claude exited ${code}`))));
  child.stdin.on('error', () => undefined);
  child.stdin.end(titlePrompt(ask));
});

const g = globalThis as unknown as { __filmTitler?: Titler | null };

/** Tests put a fake titler in place (null puts the default back). */
export function setTitler(t: Titler | null): void {
  g.__filmTitler = t;
}

/** The titler in use: an injected one, else none under dry run (the fallback is used), else Claude. */
function currentTitler(): Titler | undefined {
  if (g.__filmTitler) return g.__filmTitler;
  if (process.env.HARNESS_ALMA_DRYRUN === '1') return undefined;   // as almaDryRun() in claude/process.ts
  return claudeTitler;
}

export interface MadeTitle { title: string; by: 'claude' | 'fallback' }

/** A title for the idea; never throws, answers within timeoutMs (and a little). */
export async function makeTitle(ask: TitleAsk, opts: { timeoutMs?: number; now?: Date } = {}): Promise<MadeTitle> {
  const fallback = (): MadeTitle => ({ title: fallbackTitle(ask.idea, opts.now), by: 'fallback' });
  const titler = currentTitler();
  if (!titler) return fallback();
  const ctl = new AbortController();
  let timer: NodeJS.Timeout | undefined;
  try {
    const raw = await Promise.race([
      // a titler that fails late (after the time limit) must not leave a rejection unhandled
      titler(ask, ctl.signal).catch(() => undefined),
      new Promise<undefined>((resolve) => { timer = setTimeout(() => { ctl.abort(); resolve(undefined); }, opts.timeoutMs ?? TITLE_TIMEOUT_MS); }),
    ]);
    const t = cleanTitle(raw ?? '');
    return t ? { title: t, by: 'claude' } : fallback();
  } catch {
    return fallback();   // a titler that throws at once
  } finally {
    clearTimeout(timer);
    if (!ctl.signal.aborted) ctl.abort();
  }
}

/** The title made unique against folders that exist or are being made: "Everyone Takes" → "Everyone Takes 2". */
export function uniqueTitle(title: string, isTaken: (title: string) => boolean): string {
  if (!isTaken(title)) return title;
  for (let n = 2; n < 1000; n++) {
    const t = `${title} ${n}`;
    if (!isTaken(t)) return t;
  }
  return `${title} ${Date.now()}`;
}
