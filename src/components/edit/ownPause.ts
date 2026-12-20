// Which pauses of a media element the page made itself (the phone's notes at a stop, PhoneNotes.tsx). The
// players stop their own elements all the time (the paused page, a join in the live cut, a parked back player); a
// `pause` event the page did not make while it plays is the system's: on an iPhone, the microphone starting for
// dictation (a dictation app), a call, another app's sound. Every pause the players make goes through `ownPause`, so the
// phone can tell the two apart.

const made = new WeakMap<HTMLMediaElement, number>();
const now = () => (typeof performance !== 'undefined' ? performance.now() : Date.now());

/** Pauses the element as the page's own pause (a no-op when it is paused already). */
export function ownPause(el: HTMLMediaElement): void {
  if (el.paused) return;
  made.set(el, now());
  el.pause();
}

/** The element's last pause was the page's own, made within the last second (its `pause` event comes a task later). */
export function pausedByPage(el: HTMLMediaElement): boolean {
  const t = made.get(el);
  return t !== undefined && now() - t < 1000;
}
