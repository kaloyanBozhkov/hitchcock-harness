'use client';
// A full-size file that lands while the Edit page is open in its 1080p view (the owner: "I needed
// to refresh the page for it to land for some reason. It'd be cool if the system didn't have that."). The page reads the
// full-size pictures again on each new film state (EditPage, GET …/full), and the player takes the new pieces:
//   - paused: at once (the Viewer fades the sharper frame in over the one shown);
//   - playing: at once when the clip under the playhead keeps its picture; else at the next pause, or as soon as the
//     playhead leaves that clip (fullsize.ts takeFullNow), so playback never stalls on a file loading under it.
// Nothing is loaded ahead for it: the player loads a file only for the stretch it shows or the one after it.
import { useEffect, useMemo, useState } from 'react';
import type { Timeline } from '@/server/types';
import { changedClips, picturePieces, takeFullNow, type FullBase, type FullInfo, type Piece } from './fullsize';

type Full = { info: FullInfo; base?: { b: FullBase; tl: Timeline } };

/** The full-size sources the player shows, and their pieces of `tl` (undefined in the 480p view). */
export function useLandedFull(full: Full | undefined, tl: Timeline, playing: boolean, frame: number): { pieces: Piece[] | undefined } {
  const [shown, setShown] = useState(full);
  // the view switched on or off takes effect at once (the Viewer is mounted again for it anyway)
  const now = !full || !shown ? full : shown;
  const pieces = useMemo(() => (now ? picturePieces(tl, now.info, now.base) : undefined), [tl, now]);
  const changed = useMemo(() => (full && now && full !== now && pieces ? changedClips(pieces, picturePieces(tl, full.info, full.base)) : undefined), [full, now, pieces, tl]);
  const here = changed && playing ? pieces?.find((p) => p.from <= frame && p.to > frame)?.clip.id : undefined;
  const take = full !== shown && (!changed || takeFullNow(playing, here, changed));
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the new sources are taken once it is safe to (above)
    if (take) setShown(full);
  }, [take, full]);
  return { pieces };
}
