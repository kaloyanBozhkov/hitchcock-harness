'use client';
// While the user types into a field on a page (the story, a script line; ASKS 64), the phone's Alma bar at the
// bottom slides out of the way and comes back when the field is left. A page says which field has the focus with
// `useTypingAway(key, focused)`; ThreadColumn reads `useTyping()`. On a desktop nothing moves.
//
// The focus alone is not typing (a line of the story selected to copy it would hide the bar, and the
// words in Alma's box and its buttons with it). A touch or a long-press that selects words puts the focus (and on an
// iPhone the keyboard) in the story too. So the bar steps aside only once keys go into the field, and comes back the
// moment words are selected in it or the field is left; the caret left after a selection keeps it there until the
// next key.
import { useEffect, useSyncExternalStore } from 'react';

const held = new Set<string>();   // the page's fields that have the focus now (one at a time in practice)
let typed = false;                // keys went into the field since it took the focus or since words were selected
const subs = new Set<() => void>();
const emit = (): void => subs.forEach((f) => f());
const subscribe = (f: () => void): (() => void) => { subs.add(f); return () => { subs.delete(f); }; };
const typing = (): boolean => held.size > 0 && typed;
const inField = (): boolean => held.size > 0;
const set = (v: boolean): void => { if (typed !== v) { typed = v; emit(); } };

const isAlma = (t: EventTarget | null): boolean => t instanceof Element && !!t.closest('aside[aria-label="Thread with Alma"]');
const onInput = (e: Event): void => { if (e.target === document.activeElement && !isAlma(e.target)) set(true); };
const onSelection = (): void => {
  const el = document.activeElement;
  if ((el instanceof HTMLTextAreaElement || el instanceof HTMLInputElement) && !isAlma(el)) {
    try { if (el.selectionStart !== null && el.selectionStart !== el.selectionEnd) set(false); } catch { /* an input without a selection */ }
  }
};

/** Whether the user is typing into a page's field now: the phone's bar is away. */
export function useTyping(): boolean {
  return useSyncExternalStore(subscribe, typing, () => false);
}

/** Whether a page's field has the focus, typed into or not (the bar then rides on the keyboard while it shows). */
export function usePageField(): boolean {
  return useSyncExternalStore(subscribe, inField, () => false);
}

/** `key` names the field; `focused` is whether it has the focus now. */
export function useTypingAway(key: string, focused: boolean): void {
  useEffect(() => {
    if (!focused) return;
    if (!held.size) {
      typed = false;
      document.addEventListener('input', onInput, true);
      // a text field's selectionchange is fired at the field (newer browsers) or the document; 'select' as well
      document.addEventListener('selectionchange', onSelection, true);
      document.addEventListener('select', onSelection, true);
    }
    held.add(key);
    emit();
    return () => {
      held.delete(key);
      if (!held.size) {
        typed = false;
        document.removeEventListener('input', onInput, true);
        document.removeEventListener('selectionchange', onSelection, true);
        document.removeEventListener('select', onSelection, true);
      }
      emit();
    };
  }, [key, focused]);
}
