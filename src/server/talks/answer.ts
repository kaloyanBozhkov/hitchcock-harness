// How a talk's addresses answer: the page's state, or a refusal in words with what the page needs to go on (src/lib/talk.ts TalkError).
import { isMock } from '@/fixtures/mock';
import { BROKE, PRESS_BROKE } from '@/lib/broke';
import { notAClick } from '../workshop/click';
import { NO_ROOM } from './store';
import { TalkRefused } from './files';

const HEADERS = { 'cache-control': 'no-store' };
export const refuse = (error: string, status: number, more: object = {}): Response => Response.json({ error, ...more }, { status, headers: HEADERS });

/** `of`: what is said in the app's log when something nobody foresaw goes wrong. */
export async function answer(of: string, run: () => Promise<unknown>, { status = 200, press = false } = {}): Promise<Response> {
  if (isMock()) return refuse('The sample films have no talks.', 404);
  try {
    const got = await run();
    return got instanceof Response ? got : Response.json(got, { status, headers: HEADERS });
  } catch (e) {
    if (e instanceof TalkRefused) return refuse(e.message, e.status, e.more);
    // a full disk, in the middle of whatever: nothing is half written (files.ts)
    if ((e as NodeJS.ErrnoException).code === 'ENOSPC') return refuse(NO_ROOM, 507);
    console.error(`[talk] ${of}:`, e);
    return refuse(press ? PRESS_BROKE : BROKE, 500);
  }
}

/** A change: only from the app's own page. */
export async function change(req: Request, of: string, run: () => Promise<unknown>, status = 200): Promise<Response> {
  const no = notAClick(req.headers, 'This is the owner’s own: it works only on the talk page, in a browser');
  return no ? refuse(no, 403) : answer(of, run, { status, press: true });
}

export async function bodyOf(req: Request): Promise<Record<string, unknown>> {
  const body = (await req.json().catch(() => undefined)) as Record<string, unknown> | undefined;
  if (!body || typeof body !== 'object' || Array.isArray(body)) throw new TalkRefused('body must be JSON', 400);
  return body;
}
