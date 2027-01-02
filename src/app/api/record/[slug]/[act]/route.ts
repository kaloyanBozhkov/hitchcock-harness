// POST /api/record/<film>/take {line, file, rev}: a recording that came up through /api/films/<film>/upload becomes the line's.
// POST /api/record/<film>/voice {character, voice: own | ai, rev}: who speaks a character.
// POST /api/record/<film>/answer {line, answer: mine | script | none, rev}: what the owner says to a line said in other words; none takes it back.
// POST /api/record/<film>/sound {character | line, how: raw | clean | studio, rev}: how those lines sound in the film (hear.ts).
// POST /api/record/<film>/whose {character, whose: own | <voice>, how?, rev}: in whose voice those lines are said (voices.ts), and with which edit.
// POST /api/record/<film>/again {line, rev}: another go at a sound that could not be made, on the page and in the film.
// POST /api/record/<film>/send {rev} → 202: everything recorded and not in the film yet goes in, behind the answer (send.ts).
// Each answers the page's new state (RecordView), or {error, stale?, sound?}: 400 a bad field · 403 not a press on the page (which only
// deters, as the Workshop's: Send approves nothing and pays nothing) · 404 no such film or act · 409 not now; with `stale`, look
// again first · 422 not a sound recording, too long or too large (`sound`: another try with the same one is no use).
import { connection } from 'next/server';
import { isMock } from '@/fixtures/mock';
import { PRESS_BROKE } from '@/lib/broke';
import { send } from '@/server/record/send';
import { RecordRefused } from '@/server/record/sheet';
import { answerWords, chooseSound, chooseVoice, chooseWhose, keepTake, sayAgain, type RecordView } from '@/server/record/state';
import { notAClick } from '@/server/workshop/click';

const fresh = { 'cache-control': 'no-store' };
const ACTS: Record<string, (slug: string, input: Record<string, unknown>) => Promise<RecordView>> = { take: keepTake, voice: chooseVoice, answer: answerWords, sound: chooseSound, whose: chooseWhose, again: sayAgain, send };

export async function POST(req: Request, { params }: RouteContext<'/api/record/[slug]/[act]'>): Promise<Response> {
  await connection();
  const { slug, act } = await params;
  const run = Object.hasOwn(ACTS, act) ? ACTS[act] : undefined;
  if (!run || isMock()) return Response.json({ error: 'There is nothing to press at this address.' }, { status: 404, headers: fresh });
  const no = notAClick(req.headers, 'This is the owner’s own button: it works only on the record page, in a browser');
  if (no) return Response.json({ error: no }, { status: 403, headers: fresh });
  const body = (await req.json().catch(() => undefined)) as Record<string, unknown> | undefined;
  if (!body || typeof body !== 'object') return Response.json({ error: 'body must be JSON' }, { status: 400, headers: fresh });
  try {
    return Response.json(await run(slug, body), { status: act === 'send' ? 202 : 200, headers: fresh });
  } catch (e) {
    if (e instanceof RecordRefused) return Response.json({ error: e.message, ...(e.stale ? { stale: true } : {}), ...(e.sound ? { sound: true } : {}) }, { status: e.status, headers: fresh });
    console.error(`[record page] ${slug}, ${act}:`, e);
    return Response.json({ error: PRESS_BROKE }, { status: 500, headers: fresh });
  }
}
