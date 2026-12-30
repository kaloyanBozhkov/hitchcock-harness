'use client';
// Unread per film, across the whole app. One EventSource on GET /api/notify (every film's thread at once);
// a notice counts as unread when the user is not looking at its film (another film is open, the tab is
// hidden, or the window is not focused). Unread counts and the last notice seen live in localStorage, so a
// reload keeps them and asks the server only for what came after. Shown two ways: the tab title
// "(2) Hitchcock Harness" (and the sidebar mark's tooltip), and a browser notification when the user switched them on
// (NotifyToggle in the thread header). Unread never makes a row's dot white: only what waits for the user does.
// The same stream says which films' Alma is at work (`event: running`, the sidebar's glowing orb), how many items each
// film's "Waiting for you" lists (`event: waiting`, the sidebar's white dot), and when something new came to wait in
// each film (`moved`, the sidebar's order), and when a film's group changed (`event: groups`: In progress or Delivered,
// after a tick of "Publish on every platform" or a platform posted, here, in another tab or by Alma), so none of them
// needs a poll.
// And the header bell's numbers (`event: bell`, what needs the user, the other unread events; the list is the
// server's, src/server/bell.ts): a turn of Alma's that ends while the user looks at that film is said to the server
// (POST /api/notify/bell {seen}), so it does not go in the bell's list.
//
// TODO(web-push): a notification on a locked iPhone needs real Web Push (a VAPID key, a push subscription
// stored on the server, a push handler in public/sw.js), and that needs a stable https origin: the quick
// tunnel's name changes on every start. Build it once the harness sits behind Tailscale. Until then a
// notification shows only while a harness page is open somewhere (a tab, or the home-screen app awake).
import { useParams, usePathname, useRouter } from 'next/navigation';
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { whileShown } from '@/components/data/whileShown';
import type { FilmRef, HarnessNotice } from '@/server/types';
import { noticePlace } from './noticePlace';

export interface Unread { count: number; last?: string; at?: string }
/** A film's sidebar group as the server last told it (src/server/films/groups.ts). */
/** `needs`: cards waiting and stops not opened (the amber count); `news`: the other events not read (a plain dot). */
export interface BellNumbers { needs: number; news: number; waits: number; stopped: number; tick: number }
const NO_BELL: BellNumbers = { needs: 0, news: 0, waits: 0, stopped: 0, tick: 0 };
export interface FilmGroup { status: FilmRef['status']; releasing: NonNullable<FilmRef['releasing']> | null }
type Permission = NotificationPermission | 'unsupported';

interface NotifyValue {
  unread: Record<string, Unread>;
  /** The films whose Alma is at work now, as the server last said (GET /api/notify, `event: running`). */
  running: ReadonlySet<string>;
  /** How many items each film's "Waiting for you" lists, as the server last counted ({slug: n}, films with any;
   *  `event: waiting`). */
  waiting: Readonly<Record<string, number>>;
  /** When a notice that moves a film up the sidebar (something new waits for the user) last came in, per film,
   *  watched or not. */
  moved: Readonly<Record<string, string>>;
  /** The films whose group changed since the films list was read, as the server told it (`event: groups`). */
  groups: Readonly<Record<string, FilmGroup>>;
  /** The header bell: what needs the user and the other unread events, as the server last said; `tick` grows with each change
   *  of its list (an open panel reads the list again). */
  bell: BellNumbers;
  total: number;
  /** Notifications switched on in this browser (and allowed by it). */
  enabled: boolean;
  permission: Permission;
  /** Asks the browser once; a refusal leaves the badges and the tab title working. */
  enable: () => Promise<void>;
  disable: () => void;
  clear: (film: string) => void;
}

const NONE: ReadonlySet<string> = new Set();
const NO_COUNTS: Readonly<Record<string, number>> = {};
const NO_GROUPS: Readonly<Record<string, FilmGroup>> = {};
const Ctx = createContext<NotifyValue>({ unread: {}, running: NONE, waiting: NO_COUNTS, moved: {}, groups: NO_GROUPS, bell: NO_BELL, total: 0, enabled: false, permission: 'unsupported', enable: async () => {}, disable: () => {}, clear: () => {} });

const UNREAD_KEY = 'hh:unread';
const SEQ_KEY = 'hh:notify:seq';
const ON_KEY = 'hh:notify';
const BASE_TITLE = 'Hitchcock Harness';
const TITLE_COUNT = /^\(\d+\)\s+/;

function read<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch { return fallback; }
}
function write(key: string, v: unknown): void {
  try { localStorage.setItem(key, JSON.stringify(v)); } catch { /* storage blocked */ }
}

/** The thread a page belongs to: the film in the URL, "library" on /library. */
function threadOf(film: string | undefined, pathname: string | null): string | undefined {
  if (film) return film;
  if (pathname === '/library' || pathname?.startsWith('/library/')) return 'library';
  return undefined;
}

function hrefOf(film: string): string {
  return film === 'library' ? '/library#thread' : `/films/${film}#thread`;
}

function permissionNow(): Permission {
  return typeof window !== 'undefined' && 'Notification' in window ? Notification.permission : 'unsupported';
}

export function NotifyProvider({ children }: { children: React.ReactNode }) {
  const params = useParams<{ film?: string }>();
  const pathname = usePathname();
  const router = useRouter();
  const current = threadOf(params?.film, pathname);
  const [unread, setUnread] = useState<Record<string, Unread>>({});
  const [running, setRunning] = useState<ReadonlySet<string>>(NONE);
  const [waiting, setWaiting] = useState<Readonly<Record<string, number>>>(NO_COUNTS);
  const [moved, setMoved] = useState<Record<string, string>>({});
  const [groups, setGroups] = useState<Readonly<Record<string, FilmGroup>>>(NO_GROUPS);
  const [bell, setBell] = useState<BellNumbers>(NO_BELL);
  const [on, setOn] = useState(false);
  const [permission, setPermission] = useState<Permission>('unsupported');
  const [looking, setLooking] = useState(true);

  // refs for the EventSource handler, which lives as long as the page
  const currentRef = useRef(current);
  const lookingRef = useRef(true);
  const onRef = useRef(false);
  const routerRef = useRef(router);
  useEffect(() => { currentRef.current = current; }, [current]);
  useEffect(() => { onRef.current = on && permission === 'granted'; }, [on, permission]);
  useEffect(() => { routerRef.current = router; }, [router]);

  // restore after mount (localStorage is not there during the server render)
  useEffect(() => {
    /* eslint-disable react-hooks/set-state-in-effect -- restoring per-browser state from storage after mount */
    setUnread(read<Record<string, Unread>>(UNREAD_KEY, {}));
    setOn(read<boolean>(ON_KEY, false));
    setPermission(permissionNow());
    /* eslint-enable react-hooks/set-state-in-effect */
  }, []);

  // looking = the tab is visible and the window has focus
  useEffect(() => {
    const update = () => {
      const v = document.visibilityState === 'visible' && document.hasFocus();
      lookingRef.current = v;
      setLooking(v);
    };
    update();
    window.addEventListener('focus', update);
    window.addEventListener('blur', update);
    document.addEventListener('visibilitychange', update);
    return () => {
      window.removeEventListener('focus', update);
      window.removeEventListener('blur', update);
      document.removeEventListener('visibilitychange', update);
    };
  }, []);

  const clear = useCallback((film: string) => {
    setUnread((u) => {
      if (!u[film]) return u;
      const next = { ...u };
      delete next[film];
      write(UNREAD_KEY, next);
      return next;
    });
  }, []);

  // looking at a film reads it
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- opening a film (or coming back to the tab) marks it read
    if (current && looking) clear(current);
  }, [current, looking, clear]);

  const show = useCallback(async (n: HarnessNotice) => {
    const title = `Alma · ${n.filmTitle}`;
    const opts: NotificationOptions = { body: n.text, tag: `hh-${n.film}`, icon: '/icons/icon-192.png', badge: '/icons/icon-192.png', data: { url: hrefOf(n.film) } };
    try {
      const note = new Notification(title, opts);
      note.onclick = () => {
        window.focus();
        routerRef.current.push(hrefOf(n.film));
        note.close();
      };
    } catch {
      // Chrome on Android and the iPhone home-screen app only show notifications through the service worker
      try {
        const reg = await navigator.serviceWorker?.getRegistration();
        await reg?.showNotification(title, opts);
      } catch { /* notifications are not available here: the badges still count */ }
    }
  }, []);

  // one stream for every film; ?after= asks only for what this browser has not seen
  useEffect(() => {
    let es: EventSource | null = null;
    const place = noticePlace();
    const open = (back: boolean) => {
      // brought back by the Back button: what other pages of this browser counted and read meanwhile, as a new page has it
      if (back) setUnread(read<Record<string, Unread>>(UNREAD_KEY, {}));
      es = new EventSource(place.address(read<number | null>(SEQ_KEY, null)));
      es.addEventListener('hello', (m) => {
        try { place.heard((JSON.parse((m as MessageEvent<string>).data) as { seq?: unknown }).seq); } catch { /* a partial frame */ }
      });
      es.onmessage = (m) => {
        let n: HarnessNotice;
        try { n = JSON.parse(m.data) as HarnessNotice; } catch { return; }
        write(SEQ_KEY, n.seq);
        place.heard(n.seq);
        // something new waiting for the user moves the film up the sidebar, seen here or not (the server keeps the
        // same); her reply alone does not
        if (n.kind === 'pick') setMoved((m) => (m[n.film] && m[n.film] >= n.at ? m : { ...m, [n.film]: n.at }));
        const watching = lookingRef.current && currentRef.current === n.film;
        // the bell lists a turn only when nobody watched it end (server/bell.ts holds it a moment for this word)
        if (watching && n.kind === 'turn') void fetch('/api/notify/bell', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ seen: n.id }) }).catch(() => undefined);
        if (watching) return;
        setUnread((u) => {
          const next = { ...u, [n.film]: { count: (u[n.film]?.count ?? 0) + 1, last: n.text, at: n.at } };
          write(UNREAD_KEY, next);
          return next;
        });
        if (onRef.current) void show(n);
      };
      // a new set only when it changed: the sidebar draws again only then
      es.addEventListener('running', (m) => {
        let list: unknown;
        try { list = JSON.parse((m as MessageEvent<string>).data); } catch { return; }
        if (!Array.isArray(list)) return;
        const films = list.filter((x): x is string => typeof x === 'string');
        setRunning((cur) => (films.length === cur.size && films.every((f) => cur.has(f)) ? cur : films.length ? new Set(films) : NONE));
      });
      // the same for the counts of "Waiting for you"
      es.addEventListener('waiting', (m) => {
        let raw: unknown;
        try { raw = JSON.parse((m as MessageEvent<string>).data); } catch { return; }
        if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return;
        const next: Record<string, number> = {};
        for (const [f, n] of Object.entries(raw)) if (typeof n === 'number' && n > 0) next[f] = n;
        setWaiting((cur) => {
          const a = Object.keys(cur), b = Object.keys(next);
          return a.length === b.length && b.every((f) => cur[f] === next[f]) ? cur : b.length ? next : NO_COUNTS;
        });
      });
      // the bell's numbers; each one is a change of its list
      es.addEventListener('bell', (m) => {
        let raw: unknown;
        try { raw = JSON.parse((m as MessageEvent<string>).data); } catch { return; }
        const r = raw as Partial<BellNumbers> | null;
        if (!r || typeof r.needs !== 'number' || typeof r.news !== 'number') return;
        setBell((cur) => ({ needs: r.needs!, news: r.news!, waits: typeof r.waits === 'number' ? r.waits : 0, stopped: typeof r.stopped === 'number' ? r.stopped : 0, tick: cur.tick + 1 }));
      });
      // a film moved between In progress and Delivered: laid over the films list (data/films.tsx), no list read again
      es.addEventListener('groups', (m) => {
        let raw: unknown;
        try { raw = JSON.parse((m as MessageEvent<string>).data); } catch { return; }
        if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return;
        const got: Record<string, FilmGroup> = {};
        for (const [f, v] of Object.entries(raw as Record<string, Partial<FilmGroup>>)) {
          if (!v || (v.status !== 'delivered' && v.status !== 'in-progress')) continue;
          const r = v.releasing;
          got[f] = { status: v.status, releasing: r && typeof r.platforms === 'number' && typeof r.posted === 'number' ? { platforms: r.platforms, posted: r.posted } : null };
        }
        setGroups((cur) => {
          const same = Object.entries(got).every(([f, v]) => JSON.stringify(cur[f]) === JSON.stringify(v));
          return same ? cur : { ...cur, ...got };
        });
      });
    };
    return whileShown(open, () => es?.close());
  }, [show]);

  // the service worker makes the app installable (and shows notifications where `new Notification` cannot)
  useEffect(() => {
    if (!('serviceWorker' in navigator)) return;
    navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(() => undefined);
    const onMsg = (e: MessageEvent) => {
      const url = (e.data as { open?: string } | null)?.open;
      if (typeof url === 'string' && url.startsWith('/')) routerRef.current.push(url);
    };
    navigator.serviceWorker.addEventListener('message', onMsg);
    return () => navigator.serviceWorker.removeEventListener('message', onMsg);
  }, []);

  const total = useMemo(() => Object.values(unread).reduce((a, u) => a + u.count, 0), [unread]);

  // the tab title carries the count; pages that set their own title keep it, with the count in front
  useEffect(() => {
    const apply = () => {
      const base = document.title.replace(TITLE_COUNT, '') || BASE_TITLE;
      const want = total ? `(${total}) ${base}` : base;
      if (document.title !== want) document.title = want;
    };
    apply();
    const el = document.querySelector('title');
    if (!el) return;
    const mo = new MutationObserver(apply);
    mo.observe(el, { childList: true, characterData: true, subtree: true });
    return () => mo.disconnect();
  }, [total, pathname]);

  const enable = useCallback(async () => {
    if (!('Notification' in window)) { setPermission('unsupported'); return; }
    let p = Notification.permission;
    if (p === 'default') {
      try { p = await Notification.requestPermission(); } catch { p = Notification.permission; }
    }
    setPermission(p);
    const yes = p === 'granted';
    setOn(yes);
    write(ON_KEY, yes);
  }, []);
  const disable = useCallback(() => { setOn(false); write(ON_KEY, false); }, []);

  const value = useMemo<NotifyValue>(() => ({ unread, running, waiting, moved, groups, bell, total, enabled: on && permission === 'granted', permission, enable, disable, clear }),
    [unread, running, waiting, moved, groups, bell, total, on, permission, enable, disable, clear]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useNotify = () => useContext(Ctx);
