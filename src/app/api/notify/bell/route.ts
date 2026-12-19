// The bell's list. GET, read a page at a time (round 2):
//   (nothing)            every pinned event (cards waiting, stops not opened) and the newest 40 of the rest
//   ?before=<cursor>     "Show earlier": the next 40 older than the cursor (the last row's `<at>|<id>`), no pinned
//   ?since=<rev>         while the panel is open: only the events added or changed after that change number
// each with {pinned, events (newest first), more, rev, readUpTo, needs, news}; the numbers alone come on GET
// /api/notify (`event: bell`).
// POST, one of:
//   {read: [{id, at}]}   the rows the panel had on screen, as it showed them: each read (round 2)
//   {read: "<ISO>"}      everything up to that time is read (the first version's panel; the mark never moves back)
//   {read: "all"}        "Mark all seen": every row read, the pinned stops let go; answers {readUpTo} (the server's now)
//   {seen: "<id>"}       a page watching the film saw Alma's turn end: it does not go in the list
//   {opened: "<id>"}     the user opened the event's place (a stop is let go; Alma's own waits line stops waiting)
//   {reset: true}        sample data only (MOCK=boards): the sample events again, for the browser test ('quiet': none
//                        waiting or pinned)
import { connection } from 'next/server';
import { isMock } from '@/fixtures/mock';
import { bell } from '@/server/bell';
import { NO_STORE } from '@/server/edit/http';
import { mockState } from '@/fixtures/mock';
import { findFilm } from '@/server/films/registry';
import { sceneNamesOfFilm } from '@/server/films/read/sceneNames';
import { sceneLabel, sceneText, type SceneNames } from '@/lib/scene-id';
import type { BellEvent } from '@/lib/bell';

/** Each film's events with its scenes' shown names: the title, the scenes a burst names, a stop's subject. */
async function withSceneNames<T extends { events: BellEvent[]; pinned?: BellEvent[] }>(list: T): Promise<T> {
  const films = [...new Set([...list.events, ...(list.pinned ?? [])].map((e) => e.film).filter((f): f is string => !!f && f !== 'library' && f !== 'settings'))];
  const by = new Map<string, SceneNames>();
  for (const f of films) {
    const names = isMock() ? mockState(f)?.sceneNames : await findFilm(f).then((r) => (r ? sceneNamesOfFilm(f, r.folder) : undefined)).catch(() => undefined);
    if (names && Object.keys(names).length) by.set(f, names);
  }
  if (!by.size) return list;
  const one = (e: BellEvent): BellEvent => {
    const n = e.film ? by.get(e.film) : undefined;
    if (!n) return e;
    return { ...e, title: sceneText(n, e.title), ...(e.items ? { items: e.items.map((x) => sceneText(n, sceneLabel(n, x))) } : {}), ...(e.subject ? { subject: sceneText(n, e.subject) } : {}) };
  };
  return { ...list, events: list.events.map(one), ...(list.pinned ? { pinned: list.pinned.map(one) } : {}) };
}

export async function GET(req: Request): Promise<Response> {
  await connection();
  const q = new URL(req.url).searchParams;
  const since = q.get('since');
  const before = q.get('before');
  const limit = Number(q.get('limit'));
  const list = bell().list({
    ...(since !== null && Number.isFinite(Number(since)) ? { since: Number(since) } : {}),
    ...(before && before.length < 400 ? { before } : {}),
    ...(Number.isFinite(limit) && limit > 0 ? { limit } : {}),
  });
  return Response.json(await withSceneNames(list), { headers: NO_STORE });
}

export async function POST(req: Request): Promise<Response> {
  await connection();
  const body = ((await req.json().catch(() => ({}))) ?? {}) as { read?: unknown; seen?: unknown; opened?: unknown; reset?: unknown };
  const b = bell();
  let readUpTo: string | undefined;
  if (body.read === 'all') readUpTo = b.readAll();
  else if (Array.isArray(body.read)) {
    const seen = body.read.slice(0, 120).filter((x): x is { id: string; at: string } => !!x && typeof x === 'object' && typeof (x as { id?: unknown }).id === 'string' && typeof (x as { at?: unknown }).at === 'string');
    b.readSeen(seen);
  } else if (typeof body.read === 'string' && Number.isFinite(Date.parse(body.read))) b.read(body.read);
  else if (typeof body.seen === 'string' && body.seen.length < 300) b.seen(body.seen);
  else if (typeof body.opened === 'string' && body.opened.length < 300) b.opened(body.opened);
  else if ((body.reset === true || body.reset === 'quiet') && isMock()) b.reseed(body.reset === 'quiet');
  else return Response.json({ error: 'one of {read: [{id, at}] | "<ISO>" | "all"}, {seen: id}, {opened: id}' }, { status: 400, headers: NO_STORE });
  return Response.json({ ok: true, ...b.counts(), ...(readUpTo ? { readUpTo } : {}) }, { headers: NO_STORE });
}
