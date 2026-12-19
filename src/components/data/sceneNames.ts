'use client';
// The film's shown scene names on a page: `name(id)` for a scene id, `text(s)` for a shown text that names
// scenes ("S7 · take 1 · shot 2" → "S2.1 · take 1 · shot 2"). From FilmState.sceneNames; the ids themselves never change.
import { useMemo } from 'react';
import { sceneLabel, sceneText, type SceneNames } from '@/lib/scene-id';
import type { FeedCard } from '@/server/types';
import { useFilm } from './film';

export interface SceneNamer {
  names?: SceneNames;
  name: (id: string) => string;
  text: <T extends string | undefined>(s: T) => T;
}

export const namerOf = (names: SceneNames | undefined): SceneNamer => ({
  names,
  name: (id) => sceneLabel(names, id),
  text: <T extends string | undefined>(s: T) => sceneText(names, s) as T,
});

export function useSceneNames(): SceneNamer {
  const names = useFilm().state?.sceneNames;
  return useMemo(() => namerOf(names), [names]);
}

/** A card as it is shown: its title, line, words and option labels with the scenes' shown names; its key, ids,
 *  files and answers stay the card's own. The same card when the film has no names. */
export function namedCard(sn: SceneNamer, card: FeedCard): FeedCard {
  if (!sn.names || !Object.keys(sn.names).length) return card;
  return {
    ...card,
    title: sn.text(card.title),
    ...(card.sub !== undefined ? { sub: sn.text(card.sub) } : {}),
    ...(card.text ? { text: card.text.map((t) => sn.text(t)) } : {}),
    ...(card.ask ? { ask: { ...card.ask, ...(card.ask.options ? { options: card.ask.options.map((o) => ({ ...o, label: sn.text(o.label) })) } : {}) } } : {}),
  };
}

/** namedCard on a page, kept while the card and the names are the same. */
export function useNamedCard(card: FeedCard): FeedCard {
  const sn = useSceneNames();
  return useMemo(() => namedCard(sn, card), [sn, card]);
}
