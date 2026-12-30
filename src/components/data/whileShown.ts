// The live streams of a page (EventSource), closed when the page is left and opened again when it comes back.
// A page that is left is not gone: the browser keeps it whole for the Back button (the back/forward cache), its open
// streams too, for about a minute. Over HTTP/1.1 a browser opens six connections to an address, for all its pages and
// tabs together, and a page here holds two or three streams: after three pages in a row the next one waited 56 s for a
// connection, with nothing on the screen saying why (measured in Chrome, 30 Dec 2026).

/** Calls `open` now, `close` when the page is left, and `open(true)` when the browser brings the same page back.
 *  Gives the stop: it closes, and listens no more. */
export function whileShown(open: (back: boolean) => void, close: () => void, page: Pick<EventTarget, 'addEventListener' | 'removeEventListener'> = window): () => void {
  let shown = true;
  const left = (): void => { if (shown) { shown = false; close(); } };
  const back = (): void => { if (!shown) { shown = true; open(true); } };
  page.addEventListener('pagehide', left);
  page.addEventListener('pageshow', back);
  open(false);
  return () => {
    page.removeEventListener('pagehide', left);
    page.removeEventListener('pageshow', back);
    left();
  };
}
