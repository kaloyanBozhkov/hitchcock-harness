'use client';
// "Save video" and "Save cover" under a post's pictures, and the line that says how it goes on (save.ts).
import { useEffect, useMemo, useState } from 'react';
import type { PostFile } from '@/lib/post';
import { mediaUrl } from '@/components/media/Media';
import { Btn } from '@/components/shell/atoms';
import { useIsTouch } from '@/components/shell/useIsPhone';
import { cn } from '@/lib/utils';
import { megabytes, saver, saveWay, typeOf, type SaveBrowser, type SaveState } from './save';

/** The address of a post's file, or of its picture `w` wide, a video's at its first second; with the file's own time, so that a new one is never the
 *  old one from the browser's memory. */
export const fileUrl = (f: PostFile, w?: number): string => `${mediaUrl(f.path, w ? { w, t: 1 } : {})}&v=${f.v}`;

const browser: SaveBrowser = {
  fetch: (url, init) => fetch(url, init),
  ...(typeof navigator !== 'undefined' && 'canShare' in navigator && 'share' in navigator ? { canShare: (d) => navigator.canShare(d), share: (d) => navigator.share(d) } : {}),
};

const BUTTON = 'h-11 w-full justify-center px-2 text-[14px]';
const Line = ({ children }: { children: React.ReactNode }) => <p role="status" className="m-0 text-center text-[12.5px] leading-snug text-sub">{children}</p>;

function Share({ url, name, bytes, label, option }: { url: string; name: string; bytes: number; label: string; option: string }) {
  const [s, show] = useState<SaveState>({ step: 'idle' });
  const mine = useMemo(() => saver({ url, name, type: typeOf(name), bytes }, browser, show), [url, name, bytes]);
  useEffect(() => mine.drop, [mine]);
  if (s.step === 'link') return <Download url={url} bytes={bytes} label={label} option={option} files />;
  return (
    <>
      <Btn data-save={s.step} primary={s.step === 'ready'} onClick={mine.tap} className={BUTTON}>{s.step === 'fetching' ? 'Stop' : s.step === 'ready' ? 'Save to phone' : label}</Btn>
      {s.step === 'fetching' ? <p className="m-0 text-center text-[12.5px] leading-snug tabular-nums text-sub">{megabytes(s.got, bytes)} of {megabytes(bytes)} MB</p>
        : <Line>{s.step === 'ready' ? `Ready. Tap, then choose ${option}.` : s.step === 'broken' ? 'It broke off. Tap to try again.' : `${megabytes(bytes)} MB`}</Line>}
    </>
  );
}

/** `files`: on a phone that takes no file from a page, where a download goes and how it gets to Photos from there. */
function Download({ url, bytes, label, option, files }: { url: string; bytes: number; label: string; option: string; files?: boolean }) {
  return (
    <>
      <a data-save="link" href={`${url}&download=1`} download className={cn(BUTTON, 'inline-flex items-center rounded-lg border border-edge-strong font-medium text-ink no-underline hover:bg-raised')}>{label}</a>
      <Line>{megabytes(bytes)} MB{files && <>. It goes to Files, under Downloads. Open it there, tap Share, then {option}.</>}</Line>
    </>
  );
}

export function SaveFile({ file, what }: { file: PostFile; what: 'video' | 'cover' }) {
  const touch = useIsTouch();
  const name = file.path.split('/').at(-1)!;
  const way = useMemo(() => saveWay(touch, typeOf(name), browser), [touch, name]);
  const words = { url: fileUrl(file), bytes: file.bytes, label: `Save ${what}`, option: what === 'video' ? 'Save Video' : 'Save Image' };
  return <div className="flex min-w-0 flex-col gap-1.5">{way === 'share' ? <Share {...words} name={name} /> : <Download {...words} files={way === 'files'} />}</div>;
}
