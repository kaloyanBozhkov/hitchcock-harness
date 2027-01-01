'use client';
// The posts, for the page and for the menu alike, so that a number in the menu is never another one than the page's. Read at the start, when the
// page is opened, when the app comes back into view, every 15 s while it is seen, and after each press.
import { useEffect, useSyncExternalStore } from 'react';
import { inOrder, type Post, type PostList } from '@/lib/post';
import { NO_ANSWER } from '@/components/pages/postCommon';

const EVERY_MS = 15_000;
/** `since`: since when it could not be read again, while something older shows. */
export interface PostsRead { data?: PostList; error?: string; since?: string }

let current: PostsRead = {};
const listeners = new Set<() => void>();
/** Counts what was asked and what was pressed: an answer from before a press is never put over it. */
let turn = 0;
let asText = '';

const put = (next: PostsRead): void => { current = next; for (const l of listeners) l(); };

/** An answer, as it is shown from now on; the same one again draws nothing. */
export function takePosts(data: PostList): void {
  const text = JSON.stringify(data);
  if (text === asText && !current.error) return;
  put({ data: text === asText ? current.data : data });
  asText = text;
}

export async function readPosts(): Promise<void> {
  const mine = ++turn;
  let error: string;
  try {
    const r = await fetch('/api/posts', { cache: 'no-store' });
    const j = (await r.json().catch(() => ({}))) as PostList & { error?: string };
    if (mine !== turn) return;
    if (r.ok && Array.isArray(j.posts)) { takePosts(j); return; }
    error = j.error ?? `${r.status}`;
  } catch {
    if (mine !== turn) return;
    error = NO_ANSWER;
  }
  put({ ...current, error, since: current.since ?? new Date().toTimeString().slice(0, 5) });
}

/** One post as a press left it, at once; the rest is read again behind it. */
export function putPost(post: Post): void {
  turn++;
  if (current.data) takePosts({ ...current.data, posts: inOrder(current.data.posts.map((p) => (p.id === post.id ? post : p))) });
  void readPosts();
}

const listen = (l: () => void): (() => void) => { listeners.add(l); return () => listeners.delete(l); };
const now = (): PostsRead => current;
// while the browser takes over the server's page it shows what the server did: nothing yet
const NOTHING: PostsRead = {};
const first = (): PostsRead => (typeof window === 'undefined' ? current : NOTHING);

export const usePosts = (): PostsRead => useSyncExternalStore(listen, now, first);

/** Keeps them read; once, in the app's frame (Shell.tsx). */
export function useReadingPosts(): void {
  useEffect(() => {
    void readPosts();
    const look = () => { if (document.visibilityState === 'visible') void readPosts(); };
    const t = setInterval(look, EVERY_MS);
    document.addEventListener('visibilitychange', look);
    window.addEventListener('focus', look);
    return () => { clearInterval(t); document.removeEventListener('visibilitychange', look); window.removeEventListener('focus', look); };
  }, []);
}
