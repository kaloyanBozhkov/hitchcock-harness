'use client';
// The bell in the page header: wherever the user is, one click shows the latest events of every film. The
// user: "I think we need a notification system so that wherever I am in the app, I can just click on the notification
// system and I can see the latest notifications." (A paid job had stopped and sat unseen for an hour.)
// The numbers come with the notices' stream (NotifyProvider, `event: bell`): an amber count of what needs the user (cards
// waiting, stops not opened yet), else a plain dot when other events are new. The list is the server's
// (src/server/bell.ts), read a page at a time when the panel opens and then only what changed (round 2):
// "Stopped" first (red, pinned until the row is opened or "Mark all seen"), then "Waiting for you" by film, then the rest by
// day. A row is read once it was on screen for a moment (SeenClock), nothing else. A popover under the bell on the
// desktop, a modal sheet from the top on the phone; everything slides or fades (usePresence, Reveal). Escape and a click
// outside close it (that click does nothing else); a row opens its place in this window and closes it.
import Link from 'next/link';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  bellLabelWords, bellView, byDay, canMarkAll, cursorOf, filmUnread, isUnread, lineOf, openEvent, readAllEvents, SeenClock, whenWords,
  type BellEvent, type BellKind, type BellRow, type FilmWaits,
} from '@/lib/bell';
import { cn } from '@/lib/utils';
import { Reveal, usePresence } from '@/components/shell/Reveal';
import { IconAlert, IconBell, IconChat, IconCheck, IconChevronDown, IconExpand, IconFilm, IconHand, IconInfo, IconMusic, IconScissors, IconUpdate, IconX } from '@/components/shell/icons';
import { useNotify } from './NotifyProvider';

const ICON: Record<BellKind, (p: { size?: number }) => React.ReactNode> = {
  waits: IconHand, stopped: IconAlert, task: IconCheck, takes: IconFilm, full: IconExpand, music: IconMusic, cut: IconScissors, turn: IconChat, app: IconUpdate, info: IconInfo,
};
const KIND_WORD: Record<BellKind, string> = {
  waits: 'Waiting for you', stopped: 'Stopped', task: 'Job finished', takes: 'Takes', full: 'Full-size takes', music: 'Music', cut: 'The cut', turn: 'Alma', app: 'The app', info: 'From Alma',
};
const JSON_POST = { method: 'POST', headers: { 'content-type': 'application/json' } } as const;
const post = (body: unknown) => { void fetch('/api/notify/bell', { ...JSON_POST, body: JSON.stringify(body) }).catch(() => undefined); };

const exact = (iso: string) => new Date(iso).toLocaleString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

type Page = { pinned: BellEvent[]; events: BellEvent[]; more: boolean; rev: number; readUpTo?: string };

export function Bell({ phone }: { phone?: boolean }) {
  const { bell } = useNotify();
  const [open, setOpen] = useState(false);
  const p = usePresence(open);
  // every event read so far while open, by id (the first page, the pages after it, and what changed since)
  // with the rows that came after the first page (a change while open, "Show earlier"): they fade and slide in
  const [data, setData] = useState<{ map: Record<string, BellEvent>; arrived: ReadonlySet<string> }>();
  const items = data?.map;
  const setItems = useCallback((f: (cur: Record<string, BellEvent>) => Record<string, BellEvent>) => {
    setData((d) => (d ? { ...d, map: f(d.map) } : d));
  }, []);
  const [readUpTo, setReadUpTo] = useState<string>();
  const [more, setMore] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [failed, setFailed] = useState(false);
  const [now, setNow] = useState(() => Date.now());
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(new Set());
  const box = useRef<HTMLSpanElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const btn = useRef<HTMLButtonElement>(null);
  const rev = useRef<number | undefined>(undefined);

  /** `replace`: the full page (the first open, or after a failed read). `quiet`: the read as the panel opens again (what
   *  changed while it was shut): drawn with the panel, no entrance of its own. */
  const upsert = useCallback((xs: BellEvent[], replace = false, quiet = false) => {
    setData((cur) => {
      const map: Record<string, BellEvent> = replace || !cur ? {} : { ...cur.map };
      const arrived = new Set(replace || quiet || !cur ? [] : cur.arrived);
      for (const e of xs) {
        if (!replace && !quiet && cur && !cur.map[e.id]) arrived.add(e.id);
        map[e.id] = e;
      }
      return { map, arrived };
    });
  }, []);

  const get = useCallback(async (q: string): Promise<Page> => {
    const r = await fetch(`/api/notify/bell${q}`, { cache: 'no-store' });
    if (!r.ok) throw new Error(String(r.status));
    return (await r.json()) as Page;
  }, []);

  // the full page once (the first open, or after a failed read: every pinned event and the newest 40); from then on,
  // open again or a change while open, only what changed since the change number held (kept across opens)
  const opening = useRef(false);
  useEffect(() => { if (open) opening.current = true; }, [open]);
  useEffect(() => {
    if (!open) return;
    let gone = false;
    const since = rev.current;
    const quiet = opening.current;
    opening.current = false;
    void (async () => {
      try {
        const j = await get(since === undefined ? '' : `?since=${since}`);
        if (gone) return;
        upsert([...(j.pinned ?? []), ...(j.events ?? [])], since === undefined, quiet);
        if (since === undefined) setMore(!!j.more);
        rev.current = Math.max(rev.current ?? 0, j.rev ?? 0);
        setReadUpTo(j.readUpTo);
        setFailed(false);
        setNow(Date.now());
      } catch {
        // the next read is the full page again
        rev.current = undefined;
        if (!gone) setFailed(true);
      }
    })();
    return () => { gone = true; };
    // bell.tick: each change of the server's list
  }, [open, bell.tick, get, upsert]);

  const view = useMemo(() => bellView(Object.values(items ?? {}), readUpTo), [items, readUpTo]);
  const days = useMemo(() => {
    const all = byDay(view.rest, now);
    // all of it today: no heading over it (with sections above it, "Earlier"... is not needed: "Today" says it)
    return all.length === 1 && all[0].day === 'Today' && !view.waiting.length && !view.stopped.length ? [{ day: '', events: all[0].events }] : all;
  }, [view, now]);

  const showEarlier = async () => {
    const last = view.rest[view.rest.length - 1];
    if (!last || loadingMore) return;
    setLoadingMore(true);
    try {
      const j = await get(`?before=${encodeURIComponent(cursorOf(last))}`);
      upsert(j.events ?? []);
      setMore(!!j.more);
    } catch { /* the button stays */ }
    setLoadingMore(false);
  };

  // the times say "4 min ago": kept true while it is open
  useEffect(() => {
    if (!open) return;
    const t = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(t);
  }, [open]);

  // ---- read only what was on screen: each unread row seen for SEEN_DWELL_MS, sent in small batches
  const clock = useRef(new SeenClock());
  useEffect(() => {
    const root = scroller.current;
    if (!open || !root || !items) return;
    const io = new IntersectionObserver((entries) => {
      const t = performance.now();
      for (const en of entries) {
        const el = en.target as HTMLElement;
        const id = el.dataset.bellEvent, at = el.dataset.bellAt;
        if (!id || !at) continue;
        if (en.isIntersecting && en.intersectionRatio >= 0.6 && el.dataset.bellNew) clock.current.enter(id, at, t);
        else clock.current.leave(id, at);
      }
    // the faded bottom edge (the mask's 36 px) is not on screen
    }, { root, threshold: [0, 0.6, 1], rootMargin: '0px 0px -36px 0px' });
    for (const el of root.querySelectorAll<HTMLElement>('[data-bell-event][data-bell-at]')) io.observe(el);
    const tick = setInterval(() => {
      if (document.hidden) return;
      // a row no longer drawn (its group closed, the list changed) is not on screen
      clock.current.prune((id, at) => !!root.querySelector(`[data-bell-event="${CSS.escape(id)}"][data-bell-at="${CSS.escape(at)}"]`));
      const due = clock.current.due(performance.now());
      if (!due.length) return;
      setItems((cur) => {
        const next = { ...cur };
        for (const d of due) { const e = next[d.id]; if (e && e.at === d.at) next[d.id] = { ...e, readAt: e.at }; }
        return next;
      });
      post({ read: due });
    }, 200);
    return () => { io.disconnect(); clearInterval(tick); };
  }, [open, items, expanded, setItems]);
  // closed: nothing behind it is being seen
  useEffect(() => { if (!open) clock.current.clear(); }, [open]);

  // ---- the soft edges of the list: a fade at the bottom while more is below, at the top once scrolled
  const [edges, setEdges] = useState({ top: false, bottom: false });
  const measure = useCallback(() => {
    const el = scroller.current;
    if (!el) return;
    const top = el.scrollTop > 2, bottom = el.scrollTop + el.clientHeight < el.scrollHeight - 2;
    setEdges((c) => (c.top === top && c.bottom === bottom ? c : { top, bottom }));
  }, []);
  useEffect(() => {
    const el = scroller.current;
    if (!open || !el) return;
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    if (el.firstElementChild) ro.observe(el.firstElementChild);
    return () => ro.disconnect();
  }, [open, items, measure, p.mounted]);

  const close = useCallback((refocus: boolean) => { if (refocus) btn.current?.focus(); setOpen(false); }, []);

  // the phone's sheet is modal: the page behind it does not scroll while it is open (put back as it was on close)
  useEffect(() => {
    if (!open || !phone) return;
    const els = [document.documentElement, document.body];
    const was = els.map((e) => e.style.overflow);
    for (const e of els) e.style.overflow = 'hidden';
    // a scroll container of the page (the shell's columns) is held too: wheel and touch move only the sheet's list
    const inList = (t: EventTarget | null) => !!(t instanceof Node && scroller.current?.contains(t));
    const hold = (e: Event) => { if (!inList(e.target)) e.preventDefault(); };
    document.addEventListener('wheel', hold, { passive: false, capture: true });
    document.addEventListener('touchmove', hold, { passive: false, capture: true });
    return () => {
      els.forEach((e, i) => { e.style.overflow = was[i]; });
      document.removeEventListener('wheel', hold, true);
      document.removeEventListener('touchmove', hold, true);
    };
  }, [open, phone]);

  useEffect(() => {
    if (!open) return;
    // a click outside closes it, and only that: the press and its click do not reach what was under it
    const eat = (e: Event) => { e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation(); };
    const away = (e: PointerEvent) => {
      const t = e.target as Node;
      if (box.current?.contains(t) || panel.current?.contains(t)) return;
      if (phone) return; // the sheet has its own backdrop
      eat(e);
      window.addEventListener('click', eat, { capture: true, once: true });
      window.addEventListener('mousedown', eat, { capture: true, once: true });
      setTimeout(() => { window.removeEventListener('click', eat, true); window.removeEventListener('mousedown', eat, true); }, 700);
      if (panel.current?.contains(document.activeElement)) btn.current?.focus();
      setOpen(false);
    };
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.stopPropagation(); close(true); return; }
      // the phone's sheet is modal: Tab goes round inside it
      if (phone && e.key === 'Tab' && panel.current) {
        const f = [...panel.current.querySelectorAll<HTMLElement>('a[href], button:not([disabled]), [tabindex="0"]')].filter((x) => x.getClientRects().length > 0 && !x.closest('[inert]'));
        if (!f.length) return;
        const first = f[0], last = f[f.length - 1];
        const at = document.activeElement as HTMLElement | null;
        if (e.shiftKey && (at === first || !panel.current.contains(at))) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && (at === last || !panel.current.contains(at))) { e.preventDefault(); first.focus(); }
      }
    };
    // pointerdown, in the capture phase: the timeline cancels its pointerdowns, and then no mousedown follows
    document.addEventListener('pointerdown', away, true);
    document.addEventListener('keydown', key, true);
    // the keyboard goes into the panel as it opens
    const f = requestAnimationFrame(() => panel.current?.focus({ preventScroll: true }));
    return () => {
      document.removeEventListener('pointerdown', away, true); document.removeEventListener('keydown', key, true); cancelAnimationFrame(f);
    };
  }, [open, close, phone]);

  // "Mark all seen": the time is the server's (its answer), not this browser's clock
  const markAll = async () => {
    try {
      const r = await fetch('/api/notify/bell', { ...JSON_POST, body: JSON.stringify({ read: 'all' }) });
      const j = (await r.json()) as { readUpTo?: string };
      if (!r.ok || !j.readUpTo) throw new Error(String(r.status));
      setReadUpTo(j.readUpTo);
      setItems((cur) => Object.fromEntries(readAllEvents(Object.values(cur)).map((e) => [e.id, e])));
    } catch { setFailed(true); }
  };

  /** A row opened: a stop it is or carries is let go (here at once, on the server for every browser). */
  const opened = (ids: string[], go: boolean) => {
    for (const id of ids) post({ opened: id });
    setItems((cur) => {
      let list = Object.values(cur);
      for (const id of ids) list = openEvent(list, id);
      return Object.fromEntries(list.map((e) => [e.id, e]));
    });
    if (go) close(false);
  };

  const arrows = (e: React.KeyboardEvent) => {
    if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(e.key)) return;
    const rows = [...(panel.current?.querySelectorAll<HTMLElement>('[data-bell-row]') ?? [])].filter((x) => x.getClientRects().length > 0);
    if (!rows.length) return;
    e.preventDefault();
    const i = rows.indexOf(document.activeElement as HTMLElement);
    const to = e.key === 'Home' ? 0 : e.key === 'End' ? rows.length - 1 : i < 0 ? (e.key === 'ArrowDown' ? 0 : rows.length - 1) : Math.min(rows.length - 1, Math.max(0, i + (e.key === 'ArrowDown' ? 1 : -1)));
    rows[to]?.focus();
  };

  const { needs, news } = bell;
  const label = bellLabelWords(bell);
  const canMark = canMarkAll(Object.values(items ?? {}), readUpTo);
  const fresh = (id: string) => !!data?.arrived.has(id);
  const row = (e: BellRow, day?: string, tone?: 'wait' | 'bad', shape?: 'card' | 'nested') => (
    <Row key={e.id} e={e} day={day} tone={tone} shape={shape} unread={isUnread(e, readUpTo)} now={now} fresh={fresh(e.id)}
      onGo={() => opened([e.id, ...(e.cause ? [e.cause.id] : [])], !!e.link)} />
  );
  const toggle = (film: string) => setExpanded((cur) => { const n = new Set(cur); if (n.has(film)) n.delete(film); else n.add(film); return n; });
  const mask = edges.top || edges.bottom
    ? `linear-gradient(to bottom, ${edges.top ? 'transparent 0, #000 28px' : '#000 0'}, ${edges.bottom ? '#000 calc(100% - 36px), transparent 100%' : '#000 100%'})`
    : undefined;

  const body = (
    <div ref={panel} tabIndex={-1} role="dialog" aria-modal={phone ? true : undefined} aria-label="Notifications" onKeyDown={arrows} data-bell-panel
      className="flex max-h-full min-h-0 flex-col outline-none">
      <div className="flex flex-none items-center gap-2 border-b border-line px-4 py-3">
        <span className="text-[13.5px] font-semibold tracking-[-0.01em] text-ink">Notifications</span>
        <span className="text-[12px] text-mute">every film</span>
        <button type="button" data-bell-markall onClick={() => void markAll()} disabled={!canMark}
          title="Every row seen and the stops let go. Cards stay until they are answered."
          className="ml-auto inline-flex h-7 cursor-pointer items-center rounded-md px-2 text-[12px] text-sub transition-colors duration-150 hover:bg-raised hover:text-ink disabled:cursor-default disabled:text-faint disabled:hover:bg-transparent">
          Mark all seen
        </button>
        {phone && (
          <button type="button" aria-label="Close notifications" onClick={() => close(true)}
            className="-mr-1.5 flex size-11 flex-none cursor-pointer items-center justify-center rounded-[10px] text-sub hover:text-ink"><IconX size={14} /></button>
        )}
      </div>
      {/* a read that failed while the list is shown: said, quietly */}
      <Reveal open={failed && !!items}>
        <div role="status" data-bell-failed className="border-b border-line px-4 py-1.5 text-[12px] text-mute">Could not update just now.</div>
      </Reveal>
      <div ref={scroller} onScroll={measure} data-bell-scroll data-bell-fade={[edges.top && 'top', edges.bottom && 'bottom'].filter(Boolean).join(' ') || undefined}
        style={mask ? { maskImage: mask, WebkitMaskImage: mask } : undefined}
        className="scroll min-h-0 flex-1 overflow-y-auto overscroll-contain px-1.5 pb-2">
        {!items ? (
          <div className="px-3 py-8 text-center text-[12.5px] text-mute">{failed ? 'The harness server is not answering' : 'Reading…'}</div>
        ) : !Object.keys(items).length ? (
          // one rule: no event at all is "Nothing yet."; with events, the sections say what there is
          <div data-bell-empty className="px-3 py-10 text-center text-[13px] text-sub duration-200 animate-in fade-in-0">Nothing yet.</div>
        ) : (
          <div className="duration-200 animate-in fade-in-0">
            {/* a stop first: with many films waiting, under them it was out of sight */}
            {view.stopped.length > 0 && (
              <section aria-label="Stopped" data-bell-stopped>
                <div className="lbl flex items-center gap-1.5 px-2.5 pb-1 pt-3 !text-bad"><span aria-hidden="true" className="size-1.5 rounded-full bg-bad" />Stopped · {view.stopped.length}</div>
                <ul className="m-0 flex list-none flex-col gap-px p-0">{view.stopped.map((e) => row(e, undefined, 'bad'))}</ul>
              </section>
            )}
            {view.waiting.length > 0 && (
              <section aria-label="Waiting for you" data-bell-waits>
                <div className={cn('lbl flex items-center gap-1.5 px-2.5 pb-1 !text-warn', view.stopped.length ? 'pt-4' : 'pt-3')}><span aria-hidden="true" className="size-1.5 rounded-full bg-warn" />Waiting for you · {view.waiting.length}</div>
                <ul className="m-0 flex list-none flex-col gap-px p-0">
                  {view.films.map((f) => (f.cards.length === 1 ? row(f.cards[0], undefined, 'wait', 'card') : (
                    <FilmGroup key={`film:${f.film}`} f={f} open={expanded.has(f.film)} onToggle={() => toggle(f.film)} fresh={fresh(f.cards[0].id)} unread={filmUnread(f, readUpTo)} now={now}>
                      {f.cards.map((c) => row(c, undefined, 'wait', 'nested'))}
                    </FilmGroup>
                  )))}
                </ul>
              </section>
            )}
            {days.map((d, i) => (
              <section key={d.day || 'all'} aria-label={d.day || 'Latest'} data-bell-day={d.day || undefined}>
                {(d.day || view.waiting.length > 0 || view.stopped.length > 0) && (
                  <div className={cn('lbl px-2.5 pb-1', i === 0 && !view.waiting.length && !view.stopped.length ? 'pt-3' : 'pt-4')}>{d.day || 'Latest'}</div>
                )}
                <ul className="m-0 flex list-none flex-col gap-px p-0">{d.events.map((e) => row(e, d.day || undefined))}</ul>
              </section>
            ))}
            {more && (
              <div className="flex justify-center pb-1 pt-2">
                <button type="button" data-bell-earlier onClick={() => void showEarlier()} disabled={loadingMore}
                  className="inline-flex h-8 cursor-pointer items-center rounded-lg border border-edge px-3 text-[12px] text-sub transition-colors duration-150 hover:bg-raised hover:text-ink disabled:cursor-default disabled:text-faint">
                  {loadingMore ? 'Reading…' : 'Show earlier'}
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );

  return (
    <span ref={box} className="relative flex flex-none">
      <button ref={btn} type="button" aria-label={label} title={label} aria-haspopup="dialog" aria-expanded={open} data-bell data-bell-needs={needs} data-bell-news={news}
        onClick={() => { if (!open) setExpanded(new Set()); setOpen(!open); }}
        className={cn('relative flex cursor-pointer items-center justify-center text-ink transition-colors duration-150',
          phone ? 'size-11 flex-none rounded-[10px]' : 'size-8 rounded-lg border border-edge hover:bg-raised', open && !phone && 'bg-raised')}>
        <IconBell size={phone ? 18 : 15} />
        <Mark needs={needs} news={news} phone={phone} />
      </button>
      {p.mounted && (phone ? (
        <div className="fixed inset-0 z-50">
          <button type="button" aria-label="Close notifications" tabIndex={-1} onClick={() => close(true)}
            className={cn('absolute inset-0 cursor-default bg-black/60 transition-opacity duration-200 ease-out motion-reduce:transition-none', p.shown ? 'opacity-100' : 'opacity-0')} />
          <div onTransitionEnd={(e) => { if (e.target === e.currentTarget) p.done(); }} inert={!open || undefined}
            className={cn('absolute inset-x-0 top-0 flex max-h-[85dvh] flex-col rounded-b-[16px] border-b border-edge bg-panel pt-[env(safe-area-inset-top)] shadow-[0_12px_32px_rgba(0,0,0,.6)] transition-[transform,opacity] duration-300 ease-[cubic-bezier(0.32,0.72,0,1)] motion-reduce:transition-none',
              p.shown ? 'translate-y-0 opacity-100' : '-translate-y-6 opacity-0')}>
            {body}
          </div>
        </div>
      ) : (
        <div onTransitionEnd={(e) => { if (e.target === e.currentTarget) p.done(); }} inert={!open || undefined}
          className={cn('absolute right-0 top-[calc(100%+6px)] z-30 flex h-auto max-h-[min(560px,calc(100dvh-80px))] w-[384px] flex-col overflow-hidden rounded-[12px] border border-edge bg-panel shadow-[0_12px_32px_rgba(0,0,0,.55)] transition-[transform,opacity] duration-150 ease-out motion-reduce:transition-none',
            p.shown ? 'translate-y-0 opacity-100' : 'pointer-events-none -translate-y-1 opacity-0')}>
          {body}
        </div>
      ))}
    </span>
  );
}

/** The bell's one mark: an amber count of what needs the user (cards waiting, stops not opened); else, when other
 *  events are new, a small plain dot with no number. Grows and fades in, and goes the same way. */
function Mark({ needs, news, phone }: { needs: number; news: number; phone?: boolean }) {
  const on = needs > 0 || news > 0;
  const p = usePresence(on);
  // the last thing it said, kept while it fades out
  const [kept, setKept] = useState({ needs, news });
  if (on && (kept.needs !== needs || kept.news !== news)) setKept({ needs, news });
  if (!p.mounted) return null;
  const n = kept.needs;
  return (
    <span aria-hidden="true" onTransitionEnd={(e) => { if (e.target === e.currentTarget) p.done(); }} data-bell-mark={n ? 'count' : 'dot'}
      className={cn('pointer-events-none absolute flex items-center justify-center rounded-full font-semibold tabular-nums transition-[transform,opacity,background-color] duration-200 ease-out motion-reduce:transition-none',
        // the ring is the colour of the bar it sits on, so the mark reads as cut out of the button's corner
        phone ? 'ring-2 ring-bg' : 'ring-2 ring-hdr',
        n ? 'h-4 min-w-4 bg-warn px-1 text-[10px] leading-none text-black' : 'size-2 bg-ink',
        n ? (phone ? 'right-1 top-1' : '-right-1.5 -top-1.5') : (phone ? 'right-2.5 top-2.5' : '-right-0.5 -top-0.5'),
        p.shown ? 'scale-100 opacity-100' : 'scale-50 opacity-0')}>
      {n ? (n > 99 ? '99+' : n) : null}
    </span>
  );
}

/** A film with more than one card waiting: one row ("The Lighthouse · 4 waiting", the newest card's question and time under
 *  it, the amber dot when any card is unread) that opens in place to its cards; open, its question fades out (the first
 *  card says it). */
function FilmGroup({ f, open, onToggle, fresh, unread, now, children }: { f: FilmWaits; open: boolean; onToggle: () => void; fresh: boolean; unread: boolean; now: number; children: React.ReactNode }) {
  const top = f.cards[0];
  const id = `bell-film-${f.film}`;
  return (
    <li data-bell-film={f.film} data-bell-new={unread || undefined} data-bell-waiting className={cn(fresh && 'duration-300 animate-in fade-in-0 slide-in-from-top-1')}>
      <button type="button" data-bell-row aria-expanded={open} aria-controls={id} onClick={onToggle}
        className="flex w-full cursor-pointer items-start gap-3 rounded-[9px] px-2.5 py-2.5 text-left outline-none transition-colors duration-150 hover:bg-raised focus-visible:bg-raised">
        <span aria-hidden="true" className="mt-px flex size-7 flex-none items-center justify-center rounded-[8px] border border-warn/40 bg-warn/[0.08] text-warn"><IconHand size={13} /></span>
        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span className="flex min-w-0 items-baseline gap-1.5 text-[13px] leading-snug text-ink">
            <span className="min-w-0 truncate font-medium">{f.filmTitle}</span>
            <span aria-hidden="true" className="text-faint">·</span>
            <span className="flex-none text-warn">{f.cards.length} waiting</span>
          </span>
          <Reveal open={!open}><span data-bell-film-line className="line-clamp-2 text-[12.5px] leading-snug text-ink-3">{lineOf(top)}</span></Reveal>
          <time dateTime={top.at} title={exact(top.at)} className="text-[12px] text-mute">{whenWords(top.at, undefined, now)}</time>
        </span>
        <span aria-hidden="true" data-bell-dot className={cn('mt-2 size-1.5 flex-none rounded-full bg-warn transition-opacity duration-300 motion-reduce:transition-none', unread ? 'opacity-100' : 'opacity-0')} />
        {unread && <span className="sr-only">, unread</span>}
        <span aria-hidden="true" className={cn('mt-1.5 -ml-1 flex-none text-mute transition-transform duration-200 ease-out motion-reduce:transition-none', open && 'rotate-180')}><IconChevronDown size={13} /></span>
      </button>
      <Reveal open={open}>
        <ul id={id} aria-label={`${f.filmTitle}: waiting for you`} className="m-0 ml-[38px] flex list-none flex-col gap-px border-l border-line p-0 pl-1">{children}</ul>
      </Reveal>
    </li>
  );
}

/** One event. `shape`: `card`, a film's one card waiting, film first (the film in the strong line, the question under
 *  it), as a film's group row reads; `nested`, one of a film's cards under its group row (a small amber dot, no tile, the
 *  film not said again). */
function Row({ e, day, tone, shape, unread, now, fresh, onGo }: { e: BellRow; day?: string; tone?: 'wait' | 'bad'; shape?: 'card' | 'nested'; unread: boolean; now: number; fresh: boolean; onGo: () => void }) {
  const Icon = ICON[e.kind];
  const strong = tone === 'wait' || tone === 'bad';
  const bad = e.kind === 'stopped';
  const cause = e.cause && (
    <span data-bell-cause={e.cause.id} className="line-clamp-2 text-[12px] leading-snug text-bad">{e.cause.reason ? `Stopped: ${e.cause.reason}` : e.cause.line}</span>
  );
  const time = <time dateTime={e.at} title={exact(e.at)} className="flex-none whitespace-nowrap text-mute">{whenWords(e.at, day, now)}</time>;
  const lead = shape === 'nested' ? (
    // read: the dot stays as a ring, so the list keeps its rhythm
    <span aria-hidden="true" className="flex w-3 flex-none justify-center pt-[6px]">
      <span className={cn('size-1.5 rounded-full border border-warn transition-colors duration-300 motion-reduce:transition-none', unread ? 'bg-warn' : 'bg-transparent')} />
    </span>
  ) : (
    <span aria-hidden="true" className={cn('mt-px flex size-7 flex-none items-center justify-center rounded-[8px] border',
      tone === 'wait' ? 'border-warn/40 bg-warn/[0.08] text-warn' : bad ? 'border-bad/30 bg-bad/[0.06] text-bad' : 'border-line bg-well text-sub')}>
      <Icon size={13} />
    </span>
  );
  const inner = (
    <>
      {lead}
      {shape === 'card' ? (
        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span className="min-w-0 truncate text-[13px] font-medium leading-snug text-ink">{e.filmTitle ?? 'The app'}</span>
          <span className="line-clamp-2 text-[12.5px] leading-snug text-ink-3">{lineOf(e)}</span>
          {cause}
          <span className="flex min-w-0 items-center gap-1.5 text-[12px]"><span className="sr-only">{KIND_WORD[e.kind]} · </span>{time}</span>
        </span>
      ) : (
        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span className={cn('line-clamp-2 text-[13px] leading-snug transition-colors duration-300', unread || strong ? 'text-ink' : 'text-ink-3')}>{lineOf(e)}</span>
          {cause}
          <span className="flex min-w-0 items-center gap-1.5 text-[12px] text-sub">
            <span className="sr-only">{KIND_WORD[e.kind]} · </span>
            {e.filmTitle && shape !== 'nested' && <span className="min-w-0 truncate">{e.filmTitle}</span>}
            {e.filmTitle && shape !== 'nested' && <span aria-hidden="true" className="text-faint">·</span>}
            {time}
          </span>
        </span>
      )}
      {shape !== 'nested' && (
        <span aria-hidden="true" className={cn('mt-2 size-1.5 flex-none rounded-full transition-opacity duration-300 motion-reduce:transition-none', tone === 'wait' ? 'bg-warn' : tone === 'bad' ? 'bg-bad' : 'bg-ink', unread ? 'opacity-100' : 'opacity-0')} />
      )}
      {unread && <span className="sr-only">, unread</span>}
    </>
  );
  const cls = 'flex w-full items-start gap-3 rounded-[9px] px-2.5 py-2.5 text-left no-underline outline-none transition-colors duration-150';
  return (
    <li data-bell-event={e.id} data-bell-at={e.at} data-bell-kind={e.kind} data-bell-new={unread || undefined} data-bell-waiting={e.waiting || undefined} data-bell-pinned={e.pinned || undefined}
      className={cn(fresh && 'duration-300 animate-in fade-in-0 slide-in-from-top-1')}>
      {e.link ? (
        <Link href={e.link} data-bell-row onClick={onGo} className={cn(cls, 'cursor-pointer hover:bg-raised focus-visible:bg-raised')}>{inner}</Link>
      ) : (
        <div data-bell-row tabIndex={0} role="button" onClick={onGo} onKeyDown={(k) => { if (k.key === 'Enter' || k.key === ' ') { k.preventDefault(); onGo(); } }}
          className={cn(cls, 'cursor-pointer hover:bg-raised focus-visible:bg-raised')}>{inner}</div>
      )}
    </li>
  );
}
