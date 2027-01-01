// Saving a video or a cover to the phone's Photos: the file is fetched whole, then handed to the phone's own share sheet, which has Save Video. The
// sheet opens only for a tap of a moment ago, and a big file takes longer than that: then it waits for a second tap. Nobody is told that it was saved,
// since the browser doesn't say. The browser's parts are handed in, so that it can be tried without one.

export interface SaveBrowser {
  fetch: (url: string, init: { signal: AbortSignal }) => Promise<Response>;
  canShare?: (data: { files: File[] }) => boolean;
  /** Files only: a text or a title beside them can cost the sheet its "Save Video". */
  share?: (data: { files: File[] }) => Promise<void>;
}
export interface SaveWhat { url: string; name: string; type: string; bytes: number }
/** `ready`: it is here, and waits for a fresh tap. `broken`: it did not come whole. `link`: this phone takes no file from a page after all. */
export type SaveState = { step: 'idle' | 'ready' | 'broken' | 'link' } | { step: 'fetching'; got: number };

/** How a file gets out of the page: by the share sheet, as a download into the phone's Files, or as a download on a computer. */
export type SaveWay = 'share' | 'files' | 'computer';
export function saveWay(touch: boolean, type: string, b: SaveBrowser): SaveWay {
  if (!touch) return 'computer';
  try { return b.share && b.canShare?.({ files: [new File(['x'], 'x', { type })] }) ? 'share' : 'files'; } catch { return 'files'; }
}

/** "37 MB"; "1.2 MB" for a small one. `of`: the whole, when it is a part of it. */
export const megabytes = (n: number, of: number = n): string => (of >= 1e7 ? String(Math.round(n / 1e6)) : (n === of ? Math.max(n / 1e6, 0.1) : n / 1e6).toFixed(1));
export const typeOf = (name: string): string => (/\.mp4$/i.test(name) ? 'video/mp4' : /\.png$/i.test(name) ? 'image/png' : 'image/jpeg');

/** One fetch at a time: another one stops it. */
let stopGoing: (() => void) | undefined;

/** One file's button. `tap`: save it, or stop while it comes. `drop`: the page is left, so nothing is fetched or kept any more, and the button
 *  is as at the start: the app may bring the same page back. */
export function saver(what: SaveWhat, b: SaveBrowser, show: (s: SaveState) => void): { tap: () => void; drop: () => void } {
  let file: File | undefined;
  let going: AbortController | undefined;
  const stop = (): void => {
    going?.abort();
    going = undefined;
    if (stopGoing === stop) stopGoing = undefined;
    show({ step: 'idle' });
  };
  /** `fresh`: straight from a tap, so a refusal is no matter of time. */
  const hand = async (fresh: boolean): Promise<void> => {
    const data = { files: [file!] };
    if (!b.share || !b.canShare?.(data)) { show({ step: 'link' }); return; }
    show({ step: 'idle' });
    try {
      await b.share(data);
    } catch (e) {
      const { name } = e as { name?: string };
      if (name === 'NotAllowedError' && !fresh) show({ step: 'ready' });
      // closed by the user, or one is open already; anything else is a phone that won't take it
      else if (name !== 'AbortError' && name !== 'InvalidStateError') show({ step: 'link' });
    }
  };
  const get = async (): Promise<void> => {
    stopGoing?.();
    const mine = new AbortController();
    going = mine;
    stopGoing = stop;
    let got = 0;
    let said = '';
    const tell = (): void => { const t = megabytes(got, what.bytes); if (t !== said) { said = t; show({ step: 'fetching', got }); } };
    tell();
    try {
      const r = await b.fetch(what.url, { signal: mine.signal });
      if (!r.ok || !r.body) throw new Error(`${r.status}`);
      const parts: BlobPart[] = [];
      const reader = r.body.getReader();
      for (let x = await reader.read(); !x.done; x = await reader.read()) {
        if (going !== mine) return;
        parts.push(x.value as BlobPart);
        got += x.value.byteLength;
        tell();
      }
      if (got !== what.bytes) throw new Error('not whole');
      if (going !== mine) return;
      file = new File(parts, what.name, { type: what.type });
    } catch {
      if (going !== mine) return;
      stop();
      show({ step: 'broken' });
      return;
    }
    going = undefined;
    if (stopGoing === stop) stopGoing = undefined;
    await hand(false);
  };
  return {
    tap: () => { if (going) stop(); else void (file ? hand(true) : get()); },
    drop: () => { stop(); file = undefined; },
  };
}
