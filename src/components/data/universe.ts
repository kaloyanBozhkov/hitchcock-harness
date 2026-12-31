'use client';
// The universe picked on the Workshop's page: whose characters it shows, and what a new model goes into. A way of looking, so it is this browser's
// and no setting: the phone and the computer may differ. '' is All, which it starts at.
import { useSyncExternalStore } from 'react';

const KEY = 'hh-universe';
const listeners = new Set<() => void>();
let current: string | undefined;

function read(): string {
  if (current === undefined) try { current = window.localStorage.getItem(KEY) ?? ''; } catch { current = ''; /* private window */ }
  return current;
}

export function pickUniverse(id: string): void {
  current = id;
  try { window.localStorage.setItem(KEY, id); } catch { /* private window */ }
  for (const l of listeners) l();
}

/** The id picked; the page takes one that is not there any more for All. */
export function useUniversePick(): string {
  return useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l); }, read, () => '');
}
