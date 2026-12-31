// POST /api/workshop/<id>/<button> → {view, untold?} (src/server/workshop/actions.ts):
//   approve {v, files} (the version's sum as the page showed it) · take-back {v} (an approval their assistant made) · go {card, sum, yes} (a paid job, with the sum of what the page showed)
//   · tell {card} (a yes that Alma may not have got) · notes {text, v, more?} · again · voice {key, of} (the voice's sum as the page played it) · ask-voices {text?} · heard-voices {round}
//   · discard · restore · delete → {deleted: true}
// Each is the owner's own click: 403 unless the request carries what a browser puts on a page's own fetch
// (workshop/click.ts). A press of approve, take-back or voice is logged with where it came from, let through or refused.
import { connection } from 'next/server';
import { isMock } from '@/fixtures/mock';
import { answerPaid, approve, askAgain, askVoices, chooseVoice, discard, heardVoices, remove, sendNotes, takenBack, tellAgain, type Done } from '@/server/workshop/actions';
import { logApproval, notAClick, originOf } from '@/server/workshop/click';
import { failure } from '@/server/workshop/failure';

type Act = (id: string, body: Record<string, unknown>, headers: Headers) => Promise<Done | { deleted: true }>;
const ACTS: Record<string, Act> = {
  approve: (id, b, headers) => approve(id, b.v, b.files, headers),
  'take-back': (id, b, headers) => takenBack(id, b.v, headers),
  notes: (id, b) => sendNotes(id, typeof b.text === 'string' ? b.text : '', b.v, b.more === true),
  go: (id, b, headers) => answerPaid(id, b.card, b.sum, b.yes === true, headers),
  tell: (id, b) => tellAgain(id, b.card),
  again: (id) => askAgain(id),
  voice: (id, b, headers) => chooseVoice(id, b.key, b.of, headers),
  'heard-voices': (id, b) => heardVoices(id, b.round),
  'ask-voices': (id, b) => askVoices(id, typeof b.text === 'string' ? b.text : ''),
  discard: (id) => discard(id, true),
  restore: (id) => discard(id, false),
  delete: async (id) => { await remove(id); return { deleted: true }; },
};

export async function POST(req: Request, { params }: RouteContext<'/api/workshop/[id]/[act]'>): Promise<Response> {
  await connection();
  const { id, act } = await params;
  const run = Object.hasOwn(ACTS, act) ? ACTS[act] : undefined;
  if (!run) return Response.json({ error: 'no such button' }, { status: 404 });
  const body = ((await req.json().catch(() => ({}))) ?? {}) as Record<string, unknown>;
  const no = notAClick(req.headers);
  if (no) {
    if (act === 'go') await logApproval({ model: id.slice(0, 200), v: null, what: 'job', decision: 'refused', why: `${no}: ${String(body.card).slice(0, 100)}`, origin: originOf(req.headers) }).catch(() => undefined);
    if (act === 'approve' || act === 'voice' || act === 'take-back') await logApproval({ model: id.slice(0, 200), v: typeof body.v === 'number' ? body.v : null, ...(act === 'approve' ? {} : { what: act === 'voice' ? ('voice' as const) : ('back' as const) }), decision: 'refused', why: no, origin: originOf(req.headers) }).catch(() => undefined);
    return Response.json({ error: no }, { status: 403 });
  }
  if (isMock()) return Response.json({ error: 'the sample server changes no models' }, { status: 409 });
  try {
    return Response.json(await run(id, body, req.headers), { headers: { 'cache-control': 'no-store' } });
  } catch (e) {
    return failure(e);
  }
}
