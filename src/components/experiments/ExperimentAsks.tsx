'use client';
// The cards waiting for the user on one experiment, approved in the harness like any other: a still to approve before a video is made from
// it, a go for a paid way. Alma writes them in her film's review/cards.json with `"experiment": "<id>"`
// (lib/experiment-asks.ts); they wait in the film's "Waiting for you" as any card does, and here at the top of the
// experiment's page, drawn by the same AskCard and answered the same way: a tap sets the answer aside, and that film's
// "Done picking" bar, at the foot of this page, sends it to Alma as from any page of the film.
// Drawn inside Alma's column's film providers (ExperimentsAlma.tsx) and put into the page with a portal, so the page
// reads no second copy of the film's state. A card that leaves (answered, sent, in progress) slides away.
import { useEffect, useMemo, useState } from 'react';
import type { ExperimentView } from '@/server/experiments';
import type { FeedCard } from '@/server/types';
import { useFilm } from '@/components/data/film';
import { AskCard } from '@/components/feed/Feed';
import { Reveal } from '@/components/shell/Reveal';
import { useJson } from '@/components/pages/postCommon';
import { repoPath } from '@/components/lib/format';
import { asksOfExperiment } from '@/lib/experiment-asks';
import { variantName } from '@/lib/experiment-name';

/** The cards as they are now, and for a moment after they go the ones that went (closed, so they slide away). */
function useKept(cards: FeedCard[]): { card: FeedCard; open: boolean }[] {
  const [gone, setGone] = useState<{ card: FeedCard; at: number }[]>([]);
  const [last, setLast] = useState(cards);
  if (last !== cards) {
    // a card that was here and is not now stays drawn, closed, at the place it had
    const now = new Set(cards.map((c) => c.key));
    const left = last.filter((c) => !now.has(c.key)).map((card) => ({ card, at: last.indexOf(card) }));
    setGone((g) => [...g.filter((x) => !now.has(x.card.key)), ...left.filter((x) => !g.some((y) => y.card.key === x.card.key))]);
    setLast(cards);
  }
  useEffect(() => {
    if (!gone.length) return;
    const t = setTimeout(() => setGone([]), 400);
    return () => clearTimeout(t);
  }, [gone]);
  const rows = cards.map((card) => ({ card, open: true }));
  for (const g of gone) rows.splice(Math.min(g.at, rows.length), 0, { card: g.card, open: false });
  return rows;
}

export function ExperimentAsks({ id }: { id: string }) {
  const { state } = useFilm();
  const film = state?.film;
  const asks = state?.feed?.asks;
  const cards = useMemo(() => asksOfExperiment(asks ?? [], id), [asks, id]);
  const rows = useKept(cards);
  // the same address the page and the column read: one request
  const { data } = useJson<ExperimentView>(`/api/experiments/${encodeURIComponent(id)}`);
  const ways = data?.experiment?.variants ?? [];
  const title = data?.experiment?.title;
  if (!film) return null;
  const toRepo = (rel: string) => repoPath(film.folder, film.repo, rel);
  const from = `the experiment page “${title ?? id}”`;
  const whereOf = (c: FeedCard) => {
    if (!c.way) return undefined;
    const v = ways.find((x) => x.key === c.way);
    return <span className="text-sub">{v ? variantName(v) : `Way ${c.way.toUpperCase()}`}</span>;
  };
  return (
    <Reveal open={cards.length > 0}>
      <section aria-label="Waiting for you on this experiment" data-exp-asks={cards.length} className="flex flex-col gap-2.5">
        <span className="lbl">Waiting for you · {cards.length || rows.length}</span>
        {rows.map(({ card, open }) => (
          <Reveal key={card.key} open={open}>
            <AskCard film={film.slug} card={card} toRepo={toRepo} from={from} where={whereOf(card)} />
          </Reveal>
        ))}
      </section>
    </Reveal>
  );
}
