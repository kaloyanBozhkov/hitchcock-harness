'use client';
// The New takes page on the phone: a take in the film plays "in the cut" only from the cut's one
// 480p file (cut/renders/v<n>-proxy.mp4), never live from its separate clips (that stutters on a phone). This reads where
// the 480p of the saved version the cut is stands (GET …/cut/render/<v>), follows its percent while it is made, and asks
// for it on a press only (POST …/cut/render, the same render as the Edit page's), never by itself.
import { useCallback, useEffect, useState } from 'react';
import type { R480 } from '@/components/edit/Render480';

interface ProxyState { state?: string; percent?: number; path?: string; error?: string }

/** `version`: the saved version the cut is exactly; undefined (nothing read, nothing asked) when the cut has edits since
 *  or this is not the phone. `path`: the 480p's file (relative to the film folder) once it is there. */
export function use480(film: string, version: string | undefined): { path?: string; r: R480; ask: () => void; read: boolean } {
  const [p, setP] = useState<{ v: string; s: ProxyState }>();
  const s = p && p.v === version ? p.s : undefined;
  const busy = s?.state === 'queued' || s?.state === 'running';
  const read = useCallback((v: string, off: { gone: boolean }) => fetch(`/api/films/${encodeURIComponent(film)}/cut/render/${v}`, { cache: 'no-store' })
    .then((r) => r.json() as Promise<{ proxy?: ProxyState }>)
    .then((j) => { if (!off.gone) setP({ v, s: j.proxy ?? { state: 'none' } }); })
    .catch(() => {}), [film]);
  // read once for the version; while it is being made, again every second
  useEffect(() => {
    if (!version) return;
    const off = { gone: false };
    void read(version, off);
    return () => { off.gone = true; };
  }, [version, read]);
  useEffect(() => {
    if (!version || !busy) return;
    const off = { gone: false };
    const t = setInterval(() => void read(version, off), 1000);
    return () => { off.gone = true; clearInterval(t); };
  }, [version, busy, read]);
  const ask = useCallback(() => {
    if (!version) return;
    setP({ v: version, s: { state: 'queued', percent: 0 } });
    void fetch(`/api/films/${encodeURIComponent(film)}/cut/render`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ version, kind: 'proxy' }) })
      .then(async (r) => {
        const j = (await r.json().catch(() => ({}))) as ProxyState & { error?: string };
        setP({ v: version, s: r.ok ? j : { state: 'failed', error: j.error ?? `The server answered ${r.status}` } });
      })
      .catch(() => setP({ v: version, s: { state: 'failed', error: 'The harness server is not answering' } }));
  }, [film, version]);
  const path = s?.state === 'done' && s.path ? s.path : undefined;
  const r: R480 = busy ? { state: 'running', percent: s?.percent } : s?.state === 'failed' ? { state: 'failed', error: s.error } : { state: 'ask' };
  return { path, r, ask, read: !!s };
}
