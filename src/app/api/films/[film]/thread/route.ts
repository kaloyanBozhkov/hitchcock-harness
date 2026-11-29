// GET  → ThreadEvent[] (history: the session transcript merged with this server's live events)
// GET ?view=tail → ThreadPage & {seq} (src/lib/threadTail.ts): the last turns only, with the facts the page needs from the
//     whole thread; &from=<event id> every event from that one on (the page holds the rest); &before=<event id> the turns
//     before it (the page scrolled up). `seq`: open the stream with ?after=<seq> for what comes next.
// GET ?info=1 → ThreadInfo
// POST {text, context?} → 202 {event, info}: queued for Alma; follow the stream route for her answer
// PATCH {model} → changes the model this film's Alma runs on; answers the new ThreadInfo
// DELETE → interrupts Alma's current turn (a sample film's open turn ends: src/fixtures/mock.ts mockStop)
import { connection } from 'next/server';
import { defuse } from '@/lib/defuse';
import { alma } from '@/server/claude/almas';
import { KeeperUnavailable, NOT_SENT_WORDS } from '@/server/keeper/client';
import { isAlmaModel } from '@/server/claude/model';
import { hasReserveKey, readReserve } from '@/server/claude/reserve';
import { isMock, mockPost, mockStop, mockThread } from '@/fixtures/mock';
import { hasCommand } from '@/server/context';
import { knownThread, parseContext, sendToAlma, threadHistory, threadInfo, validFilm } from '@/server/claude/thread';
import { threadPage } from '@/lib/threadTail';
import { jsonAnswer } from '@/server/answer';

type Ctx = { params: Promise<{ film: string }> };

const mockReserve = () => {
  const on = readReserve().on;
  const hasKey = hasReserveKey();
  return { on, hasKey, onKey: on && hasKey };
};

export async function GET(req: Request, ctx: Ctx): Promise<Response> {
  await connection();
  const { film } = await ctx.params;
  if (!validFilm(film)) return Response.json({ error: 'unknown film' }, { status: 404 });
  const q = new URL(req.url).searchParams;
  const tail = q.get('view') === 'tail';
  const opts = { from: q.get('from') || undefined, before: q.get('before') || undefined, turns: Number(q.get('turns')) || undefined };
  if (isMock()) {
    // workstream A's fixture shim, removed at integration; the info answer carries the real reserve switch
    if (q.get('info')) return Response.json({ film, messageCount: 0, running: [], reserve: mockReserve() });
    return jsonAnswer(req, tail ? threadPage(mockThread(film), opts) : mockThread(film));
  }
  if (q.get('info')) return Response.json(await threadInfo(film));
  // the stream's place before the history is read: the stream opened after it from here misses nothing
  const seq = tail ? alma(film).currentSeq() : 0;
  const { events, warnings } = await threadHistory(film);
  const headers: Record<string, string> = warnings.length ? { 'X-Harness-Warnings': encodeURIComponent(warnings.join(' | ')) } : {};
  // compressed when the browser accepts it (src/server/encoding.ts)
  if (tail) return jsonAnswer(req, { ...threadPage(events, opts), seq }, headers);
  return jsonAnswer(req, events, headers);
}

export async function POST(req: Request, ctx: Ctx): Promise<Response> {
  await connection();
  const { film } = await ctx.params;
  if (!validFilm(film)) return Response.json({ error: 'unknown film' }, { status: 404 });
  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return Response.json({ error: 'body must be JSON {text, context}' }, { status: 400 });
  }
  const b = (body ?? {}) as { text?: unknown; context?: unknown; key?: unknown };
  // a <harness-action> tag typed by hand is defused: only the harness's own buttons write the real one
  const text = typeof b.text === 'string' ? defuse(b.text.trim()) : '';
  // a message can be a button's ask alone (a chip that carries it, the box left empty: 22 Nov 2026)
  const context = parseContext(film, b.context);
  if (!text && !hasCommand(context)) return Response.json({ error: 'text is empty' }, { status: 400 });
  if (isMock()) {
    mockPost(film, text, context);
    return Response.json({ ok: true }, { status: 202 });
  }
  // only a film the registry knows (or the library or settings thread) gets an Alma
  if (!(await knownThread(film))) return Response.json({ error: 'unknown film' }, { status: 404 });
  // "/compact" (alone, or followed by what to keep) is Claude Code's own command: it only works as the first thing
  // in the message, so it goes to Alma without the page context in front of it
  const command = /^\/compact(\s|$)/.test(text);
  // the page's key for the message: a retry of one Alma's keeper already took is the same message (docs/keeper.md)
  const key = typeof b.key === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(b.key) ? `page:${b.key}` : undefined;
  try {
    const result = await sendToAlma(film, text, command ? undefined : context, key);
    return Response.json(result, { status: 202 });
  } catch (e) {
    // only with HARNESS_KEEPER=1: the keeper could not be reached, so nothing was queued; the page shows "Not sent"
    if (e instanceof KeeperUnavailable) return Response.json({ error: e.message.startsWith(NOT_SENT_WORDS) ? e.message : `${NOT_SENT_WORDS} (${e.message})` }, { status: 503 });
    throw e;
  }
}

export async function PATCH(req: Request, ctx: Ctx): Promise<Response> {
  await connection();
  const { film } = await ctx.params;
  if (!validFilm(film)) return Response.json({ error: 'unknown film' }, { status: 404 });
  const b = ((await req.json().catch(() => ({}))) ?? {}) as { model?: unknown };
  if (!isAlmaModel(b.model)) return Response.json({ error: 'model is not one of the offered ones' }, { status: 400 });
  if (isMock()) return Response.json({ ok: true });
  const a = alma(film);
  const r = await a.setModel(b.model);
  return Response.json({ ...r, info: a.info() }, { status: r.ok ? 200 : 409 });
}

export async function DELETE(_req: Request, ctx: Ctx): Promise<Response> {
  await connection();
  const { film } = await ctx.params;
  if (!validFilm(film)) return Response.json({ error: 'unknown film' }, { status: 404 });
  if (isMock()) {
    mockStop(film);
    return Response.json({ ok: true });
  }
  const r = await alma(film).interrupt();
  return Response.json(r, { status: r.ok ? 200 : 409 });
}
