'use client';
// Pieces shared by the Experiments list and one experiment's page: the status word with its dot, the film's name
// from its slug, and the file route's address.
import { useFilms } from '@/components/data/films';
import { Dot } from '@/components/shell/atoms';
import type { ExperimentStatus } from '@/server/experiments';

const STATUS_WORD: Record<ExperimentStatus, string> = { planned: 'Planned', running: 'Running', done: 'Done' };
const STATUS_DOT = { planned: 'waiting', running: 'running', done: 'done' } as const;

export function Status({ status }: { status?: ExperimentStatus }) {
  if (!status) return null;
  return (
    <span className="inline-flex h-5 flex-none items-center gap-1.5 rounded-[10px] border border-edge-strong px-[7px] text-[11px] font-medium text-ink">
      <Dot state={STATUS_DOT[status]} />{STATUS_WORD[status]}
    </span>
  );
}

/** A film's title for its slug, when the films list knows it; else the slug as written. */
export function useFilmTitle(): (slug?: string) => string | undefined {
  const { films } = useFilms();
  return (slug) => (slug ? films.find((f) => f.slug === slug)?.title ?? slug : undefined);
}

/** The address of a file of an experiment (`w`: a WebP thumbnail that wide, for pictures and video posters). */
export function experimentFileUrl(id: string, file: string, w?: number): string {
  const q = new URLSearchParams({ f: file });
  if (w) q.set('w', String(w));
  return `/api/experiments/${encodeURIComponent(id)}/file?${q.toString()}`;
}
