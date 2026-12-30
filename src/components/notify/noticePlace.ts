// How far this page is in the notices (GET /api/notify), so that a stream opened again asks for what came in between. A stream that is closed takes
// its own memory of that along (Last-Event-ID), and the number kept in the browser is only that of the last notice: a browser that has had none
// has no number, and after a new start of the app it is one the server no longer knows. So the server's own number counts too, said as a stream opens.

export function noticePlace(): { heard: (seq: unknown) => void; address: (kept: number | null) => string } {
  let last = 0;
  return {
    /** The server's number as the stream opened, or a notice's. */
    heard: (seq) => { if (typeof seq === 'number' && seq > last) last = seq; },
    /** `kept`: the last notice any page of this browser had. */
    address: (kept) => { const after = Math.max(kept ?? 0, last); return `/api/notify${after ? `?after=${after}` : ''}`; },
  };
}
