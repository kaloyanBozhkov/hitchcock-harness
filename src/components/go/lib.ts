'use client';
// The go for the video, on the client: the review from GET /api/films/[film]/go (re-read whenever the film's
// files change), which scenes the go starts, the message it puts in the composer, and the last balance the
// thread mentions. Nothing here spends: the go is the user's own message to Alma (SPEC principle 7). A scene on Blender
// (GoScene.route) is a render: 0 credits, and about N minutes of the Mac from its render quote; a film with no Blender
// scene reads every word here as it always did.
import { useEffect, useState } from 'react';
import { useFilm } from '@/components/data/film';
import type { GoRate, GoReview, GoScene, ThreadEvent } from '@/server/types';
import { plural } from '@/components/lib/format';

export interface GoData { review?: GoReview; error?: string; loading: boolean }

/** The review, for every scene or one (`scene`, optionally at an older prompt `version`). */
export function useGo(film: string, opts: { scene?: string; version?: string } = {}): GoData {
  const stamp = useFilm().state?.updatedAt;
  const { scene, version } = opts;
  const [data, setData] = useState<GoData>({ loading: true });
  useEffect(() => {
    const q = new URLSearchParams();
    if (scene) q.set('scene', scene);
    if (scene && version) q.set('version', version);
    const ctl = new AbortController();
    fetch(`/api/films/${encodeURIComponent(film)}/go${q.size ? `?${q}` : ''}`, { signal: ctl.signal, cache: 'no-store' })
      .then(async (r) => {
        const j = (await r.json()) as GoReview & { error?: string };
        if (!r.ok || j.error) throw new Error(j.error ?? `HTTP ${r.status}`);
        setData({ review: j, loading: false });
      })
      .catch((e: unknown) => {
        if ((e as Error).name === 'AbortError') return;
        setData((d) => ({ review: d.review, error: (e as Error).message, loading: false }));
      });
    return () => ctl.abort();
  }, [film, scene, version, stamp]);
  return data;
}

/** The scenes on the page: every scene still without a take, or every scene (a re-run). */
export function goList(r: GoReview | undefined, includeTaken: boolean): GoScene[] {
  return (r?.scenes ?? []).filter((s) => includeTaken || s.takes === 0);
}

export const fmtCr = (n: number): string => `${Number.isInteger(n) ? n : n.toFixed(1)} cr`;
export const totalCredits = (scenes: GoScene[]): number => Math.round(scenes.reduce((a, s) => a + (s.credits ?? 0), 0) * 100) / 100;
export const totalSeconds = (scenes: GoScene[]): number => scenes.reduce((a, s) => a + (s.duration ?? 0), 0);

/** A scene Blender renders, not one Higgsfield generates. */
export const isRender = (s: GoScene): boolean => s.route === 'blender';
/** The render minutes of the scenes whose render quote reads. */
export const totalMinutes = (scenes: GoScene[]): number => scenes.reduce((a, s) => a + (s.render?.minutes ?? 0), 0);
/** "about 31 min", "about 1 h 5 min", "under 1 min": rounded up to a whole minute. */
export function fmtMinutes(n: number): string {
  if (n < 1) return 'under 1 min';
  const m = Math.ceil(n);
  return m < 60 ? `about ${m} min` : `about ${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ''}`;
}
/** What the scenes' render quotes come to: "14 to 19 min" ("50 min to 1 h 10 min") when any of them is a range, else
 *  "about 31 min". */
export function renderTime(scenes: GoScene[]): string {
  const most = totalMinutes(scenes), least = scenes.reduce((a, s) => a + (s.render ? s.render.low ?? s.render.minutes : 0), 0);
  if (Math.ceil(least) >= Math.ceil(most)) return fmtMinutes(most);
  const words = (n: number) => fmtMinutes(Math.ceil(n)).replace(/^about /, '');
  return most > 59 ? `${words(least)} to ${words(most)}` : `${Math.ceil(least)} to ${Math.ceil(most)} min`;
}
/** Only Blender renders: no generation, so the 0 credits are exact (no "≈"), and no seedance rate is spoken of. The
 *  functions below take it from the scenes they are given; the page passes its own when none of them is ready yet. */
export const onlyRenders = (scenes: GoScene[]): boolean => scenes.length > 0 && scenes.every(isRender);

/** The go's quote: "≈ 171 cr", or "0 cr" when it only renders; and "about 31 min" (or a range) when it renders on Blender. */
export function goQuote(scenes: GoScene[], only = onlyRenders(scenes)): { cr: string; time?: string } {
  const renders = scenes.filter(isRender);
  return { cr: `${only ? '' : '≈ '}${fmtCr(totalCredits(scenes))}`, ...(renders.length ? { time: renderTime(renders) } : {}) };
}

/** The page's title and its button: "3 generations · ≈ 171 cr", "2 renders · 0 cr · about 31 min" when it only renders,
 *  or both counts on a mixed film: "3 generations · 2 renders · ≈ 171 cr · about 31 min". */
export function goSummary(scenes: GoScene[], only = onlyRenders(scenes)): string {
  const q = goQuote(scenes, only);
  const renders = scenes.filter(isRender).length;
  return [only ? '' : plural(scenes.length - renders, 'generation'), only || renders ? plural(renders, 'render') : '', q.cr, q.time].filter(Boolean).join(' · ');
}

/** The footer's second line: "3 generations · 61 s at 3 cr/s", "2 renders · 25 s · about 31 min to render", or both:
 *  "3 generations · 2 renders · 61 s at 3 cr/s · about 31 min to render" (the seconds the rate is paid on). */
export function goCounts(scenes: GoScene[], rate?: GoRate, only = onlyRenders(scenes)): string {
  const renders = scenes.filter(isRender);
  const gens = scenes.filter((s) => !isRender(s));
  return [
    only ? '' : plural(gens.length, 'generation'),
    only || renders.length ? plural(renders.length, 'render') : '',
    only ? `${totalSeconds(renders)} s` : `${totalSeconds(gens)} s${rate ? ` at ${rate.crPerSec} cr/s` : ''}`,
    renders.length ? `${renderTime(renders)} to render` : '',
  ].filter(Boolean).join(' · ');
}

/** The go's chip: "Go · S1 S2 S3 · ≈ 171 cr", with " · about 14 min" when it renders on Blender. */
export function goLabel(scenes: GoScene[]): string {
  const q = goQuote(scenes);
  return `Go · ${scenes.map((s) => s.id).join(' ')} · ${q.cr}${q.time ? ` · ${q.time}` : ''}`;
}

/** "Go for the video: S1, S2, S3 (prompt v7, v11, v6). Total ≈ 171 cr."; with Blender scenes "…; S3 (Blender render).
 *  Total ≈ 171 cr, about 14 min to render.", or "Go for the video: S1, S2 (Blender renders). Total 0 cr, about 31 min to render." */
export function goMessage(scenes: GoScene[]): string {
  const gens = scenes.filter((s) => !isRender(s));
  const renders = scenes.filter(isRender);
  const ids = (xs: GoScene[]) => xs.map((s) => s.id).join(', ');
  const vs = gens.map((s) => s.prompt?.version ?? '?').join(', ');
  const q = goQuote(scenes);
  const what = [onlyRenders(scenes) ? '' : `${ids(gens)} (prompt ${vs})`, renders.length ? `${ids(renders)} (Blender ${renders.length === 1 ? 'render' : 'renders'})` : ''].filter(Boolean).join('; ');
  return `Go for the video: ${what}. Total ${q.cr}${q.time ? `, ${q.time} to render` : ''}.`;
}

/** A Blender scene's quote on its card: "0 cr · about 14 min to render". */
export const renderWords = (s: GoScene): string => (s.render ? `${fmtCr(0)} · ${renderTime([s])} to render` : 'no quote');

/** The credits basis for a hover: "25 s × 3 cr/s · 3 cr/s at 480p draft: …"; a Blender scene's, where its minutes came
 *  from and its quote file (or why it has no quote). */
export function creditsBasis(s: GoScene, r?: GoReview): string {
  if (isRender(s)) return s.render ? `${s.render.basis.replace(/\.$/, '')}. Rendered at ${s.render.resolution}; the quote is ${s.render.path}. A Blender render costs 0 credits.` : (s.blockers[0] ?? 'no render quote yet');
  if (s.credits === undefined || !r?.rate) return r?.rate ? 'no length to quote from' : 'no seedance_2_5 rate in spend.md yet';
  const from = s.prompt?.media?.settings.duration !== undefined ? 'the media list' : 'the shots file';
  return `${s.duration} s (${from}) × ${r.rate.crPerSec} cr/s = ${fmtCr(s.credits)}. Rate: ${r.rate.basis}. Alma quotes the exact price with get_cost before submitting.`;
}

/** The last Higgsfield balance the thread mentions (Alma's text or a tool line), with its date (src/lib/threadTail.ts: the
 *  thread route gives the whole thread's as a fact too). */
export { threadBalance } from '@/lib/threadTail';
