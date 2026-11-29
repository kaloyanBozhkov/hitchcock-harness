'use client';
// The Characters page is gone: the Cast tab under the board
// replaces it. An old link to /character (from a card, a message of Alma's, a bookmark) lands on the Cast tab; an old
// ?part=<step> lands on that step's tab instead, which shows the same cards it did. The step pages stay.
import { useRouter, useSearchParams } from 'next/navigation';
import { useEffect } from 'react';
import { Loading } from '@/components/shell/StageTitle';
import { CAST_PARTS, type CastPart } from '@/components/characters/Cards';
import { useFilmPage } from './common';

export function CharactersPage() {
  const { base, error } = useFilmPage();
  const router = useRouter();
  const part = useSearchParams().get('part') as CastPart | null;
  const to = part && CAST_PARTS.includes(part) ? `${base}?open=${part}` : `${base}?open=cast`;
  useEffect(() => { router.replace(to); }, [router, to]);
  return <Loading error={error} />;
}
