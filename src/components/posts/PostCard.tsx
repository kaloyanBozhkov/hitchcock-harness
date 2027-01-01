'use client';
// One post: its video and cover, which open in the app's viewer and are saved from here (SaveFile.tsx); its caption and tags, copied with one tap or
// changed; and "I posted it" with its day. Each press goes to PUT /api/posts/<id>, which runs the studio's post.py.
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { CAPTION_MAX, captionOf, lengthOf, postText, tagLine, TAGS, type Post, type PostFile } from '@/lib/post';
import { putPost } from '@/components/data/posts';
import { zoomItems, zoomVideo } from '@/components/media/Lightbox';
import { Btn, Card, Dot } from '@/components/shell/atoms';
import { IconPlay } from '@/components/shell/icons';
import { bringIntoView, FIELD, press } from '@/components/workshop/common';
import { cn } from '@/lib/utils';
import { fileUrl, SaveFile } from './SaveFile';

const BUTTON = 'h-11 justify-center px-4 text-[14px]';
/** Why a press did nothing, under its button: brought into view, since on the phone the message box lies over the foot of the page. */
function Refused({ children }: { children: string }) {
  const p = useRef<HTMLParagraphElement>(null);
  useEffect(() => bringIntoView(p.current), [children]);
  return <p ref={p} role="alert" className="m-0 text-[13px] leading-normal text-bad [overflow-wrap:anywhere]">{children}</p>;
}

/** Today where the user is, not where the Mac is. */
export const dayHere = (d: Date = new Date()): string => [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((x) => String(x).padStart(2, '0')).join('-');
/** "2 January 2027" */
export const longDay = (day: string): string => new Date(`${day}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

/** The video or the cover as a picture, 9:16; nothing of the file itself is loaded before a tap. */
function Tile({ post, file, what }: { post: Post; file?: PostFile; what: 'video' | 'cover' }) {
  const [broken, setBroken] = useState<string>();
  const box = 'relative flex aspect-[9/16] w-full items-center justify-center overflow-hidden rounded-[9px] border bg-tile';
  if (!file) return <div className="min-w-0"><div data-missing={what} className={cn(box, 'border-dashed border-edge-strong px-3 text-center text-[13px] leading-normal text-sub')}>The {what} is missing</div></div>;
  const src = fileUrl(file, 640);
  const open = () => { if (what === 'video') zoomVideo(fileUrl(file), post.title); else zoomItems([{ src: fileUrl(file), alt: post.title }], 0); };
  return (
    <div className="flex min-w-0 flex-col gap-2">
      <button type="button" data-tile={what} onClick={open} aria-label={what === 'video' ? `Play the video of ${post.title}` : `Show the cover of ${post.title}`} className={cn(box, 'cursor-pointer border-line p-0 hover:border-edge-strong')}>
        {/* eslint-disable-next-line @next/next/no-img-element -- the media route's own small picture */}
        {broken === src ? <span className="px-3 text-center text-[13px] text-sub">No picture of it</span> : <img src={src} alt="" loading="lazy" onError={() => setBroken(src)} className="absolute inset-0 size-full object-cover" />}
        {what === 'video' && <span aria-hidden="true" className="relative flex size-12 items-center justify-center rounded-full bg-black/60 text-white"><IconPlay size={20} /></span>}
        <span aria-hidden="true" className="absolute left-2 top-2 rounded-[4px] bg-black/60 px-1.5 py-0.5 text-[11.5px] font-medium text-white">{what === 'video' ? 'Video' : 'Cover'}</span>
      </button>
      <SaveFile key={file.v} file={file} what={what} />
    </div>
  );
}

/** The caption as it was written, folded when it is long, and the tags. Folded by height: in a line-clamp the iPhone selects badly. */
function Text({ post }: { post: Post }) {
  const p = useRef<HTMLParagraphElement>(null);
  const [all, setAll] = useState(false);
  const [long, setLong] = useState(false);
  useLayoutEffect(() => {
    const el = p.current;
    if (!el || all) return;
    const look = () => setLong(el.scrollHeight > el.clientHeight + 1);
    look();
    const o = new ResizeObserver(look);
    o.observe(el);
    return () => o.disconnect();
  }, [all, post.caption]);
  return (
    <div className="flex flex-col items-start gap-2 text-[14px] leading-relaxed">
      <p ref={p} dir="auto" data-caption="" className={cn('m-0 w-full select-text whitespace-pre-wrap text-ink-2 [overflow-wrap:anywhere]', !all && 'max-h-[8lh] overflow-hidden')}>{post.caption}</p>
      {(long || all) && <Btn ghost aria-expanded={all} onClick={() => setAll(!all)} className="-mx-2.5 h-11 text-[14px]">{all ? 'Show less' : 'Show all'}</Btn>}
      <p data-tags="" className="m-0 w-full select-text text-sub [overflow-wrap:anywhere]">{tagLine(post.tags)}</p>
    </div>
  );
}

/** Copies by way of a text field that is there for a moment: where the page has no clipboard (opened over http, or inside another app). */
function copyByField(text: string): boolean {
  const field = document.createElement('textarea');
  field.value = text;
  // not for the keyboard; 16px, or the phone zooms in
  field.readOnly = true;
  field.style.cssText = 'position:fixed;top:0;left:0;width:1px;height:1px;padding:0;border:0;opacity:0;font-size:16px';
  const back = document.activeElement;
  document.body.append(field);
  try {
    field.focus({ preventScroll: true });
    field.setSelectionRange(0, text.length);
    return document.execCommand('copy');
  } catch { return false; } finally {
    field.remove();
    if (back instanceof HTMLElement) back.focus({ preventScroll: true });
  }
}
async function copyText(text: string): Promise<boolean> {
  try { if (navigator.clipboard) { await navigator.clipboard.writeText(text); return true; } } catch { /* refused: the other way */ }
  return copyByField(text);
}

/** The whole text in a field of its own, chosen already: one tap on the phone's own Copy. */
function ByHand({ text }: { text: string }) {
  const field = useRef<HTMLTextAreaElement>(null);
  const choose = () => field.current?.setSelectionRange(0, text.length);
  useEffect(() => { field.current?.focus(); field.current?.setSelectionRange(0, text.length); bringIntoView(field.current); }, [text]);
  return (
    <label className="flex flex-col gap-1.5">
      <span role="alert" className="text-[13px] leading-normal text-sub">The browser did not allow the copy. Tap the text, then Copy.</span>
      <textarea ref={field} data-by-hand="" readOnly value={text} dir="auto" rows={6} onClick={choose} className={cn(FIELD, 'block resize-none border-edge px-3 py-2.5 text-[16px] leading-normal')} />
    </label>
  );
}

function Copy({ post }: { post: Post }) {
  const [state, setState] = useState<{ done: boolean }>();
  useEffect(() => { if (!state?.done) return; const t = setTimeout(() => setState(undefined), 3000); return () => clearTimeout(t); }, [state]);
  return (
    <>
      <Btn primary data-copy="" onClick={() => void copyText(postText(post)).then((done) => setState({ done }))} className={cn(BUTTON, 'w-full')}>{state?.done ? 'Copied' : 'Copy caption and tags'}</Btn>
      <span role="status" className="sr-only">{state?.done && 'Copied'}</span>
      {state?.done === false && <ByHand text={postText(post)} />}
    </>
  );
}

const CHANGED = 'It was changed in the meantime';
/** What is typed here stays until Save or Cancel, whatever is read meanwhile. */
function Edit({ post, onDone }: { post: Post; onDone: () => void }) {
  const [was] = useState(post);
  const [caption, setCaption] = useState(was.caption);
  const [tags, setTags] = useState(was.tags);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const box = useRef<HTMLTextAreaElement>(null);
  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${el.scrollHeight + 2}px`;
  }, [caption]);
  const length = lengthOf(captionOf(caption));
  async function save() {
    if (caption === was.caption && tags.join() === was.tags.join()) { onDone(); return; }
    setBusy(true);
    setError(undefined);
    const r = await press<{ post?: Post }>(`/api/posts/${encodeURIComponent(was.id)}`, { caption, tags, rev: was.rev }, false, 'PUT');
    setBusy(false);
    if (!r.post) { setError(r.error ?? 'It was not saved'); return; }
    putPost(r.post);
    onDone();
  }
  return (
    <form data-edit={was.id} onSubmit={(e) => { e.preventDefault(); if (!busy) void save(); }} className="flex flex-col gap-4">
      <label className="flex flex-col gap-1.5">
        <span className="lbl">Caption</span>
        <textarea ref={box} autoFocus readOnly={busy} value={caption} dir="auto" rows={6} onChange={(e) => { setCaption(e.target.value); setError(undefined); }} className={cn(FIELD, 'block resize-none overflow-hidden border-edge px-3 py-2.5 text-[16px] leading-normal')} />
        {length >= 1800 && <span data-count="" className={cn('text-[12.5px] tabular-nums', length > CAPTION_MAX ? 'text-bad' : 'text-sub')}>{length.toLocaleString('en-GB')} of {CAPTION_MAX.toLocaleString('en-GB')}</span>}
      </label>
      <div role="group" aria-label={`The ${TAGS} tags`} className="flex flex-col gap-2">
        <span className="lbl">Tags</span>
        {tags.map((t, i) => (
          <span key={i} className="relative block">
            <span aria-hidden="true" className="absolute left-3 top-0 flex h-11 items-center text-[16px] text-sub">#</span>
            <input readOnly={busy} value={t} aria-label={`Tag ${i + 1}`} autoCapitalize="none" autoCorrect="off" autoComplete="off" spellCheck={false} enterKeyHint="done"
              onChange={(e) => { const v = e.target.value.replaceAll('#', ''); setTags(tags.map((x, k) => (k === i ? v : x))); setError(undefined); }} className={cn(FIELD, 'h-11 border-edge pl-7 pr-3 text-[16px]')} />
          </span>
        ))}
      </div>
      <div className="flex gap-2">
        <Btn type="submit" primary disabled={busy} className={cn(BUTTON, 'flex-1')}>{busy && <Dot state="running" />}{busy ? 'Saving…' : 'Save'}</Btn>
        <Btn disabled={busy} onClick={onDone} className={cn(BUTTON, 'flex-1')}>Cancel</Btn>
      </div>
      {error && <Refused>{error.startsWith(CHANGED) ? `${CHANGED}. Copy what you typed, then press Cancel to see what is there now.` : error}</Refused>}
    </form>
  );
}

/** `universe`: its name, where the page does not say it already. */
export function PostCard({ post, universe }: { post: Post; universe?: string }) {
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  // the keyboard goes back to the button that opened the form
  const edit = useRef<HTMLButtonElement>(null);
  const was = useRef(false);
  useEffect(() => { if (was.current && !editing) bringIntoView(edit.current, true); was.current = editing; }, [editing]);
  async function mark(posted: string | null) {
    setBusy(true);
    setError(undefined);
    const r = await press<{ post?: Post }>(`/api/posts/${encodeURIComponent(post.id)}`, { posted }, false, 'PUT');
    setBusy(false);
    if (r.post) putPost(r.post);
    else setError(r.error ?? 'It was not saved');
  }
  return (
    <Card as="article" data-post={post.id} aria-label={post.title} className="@container p-4 max-[760px]:p-3.5">
      <div className="grid gap-5 @min-[540px]:grid-cols-[minmax(260px,400px)_minmax(240px,1fr)] @min-[540px]:grid-rows-[auto_1fr]">
        <div className="flex flex-col gap-0.5 @min-[540px]:col-start-2">
          <h2 className="m-0 text-[17px] font-semibold leading-snug tracking-[-0.01em] [overflow-wrap:anywhere]">{post.title}</h2>
          {universe && <p data-in="" className="m-0 text-[13px] leading-normal text-sub [overflow-wrap:anywhere]">{universe}</p>}
        </div>
        <div className="grid grid-cols-2 items-start gap-3 @min-[540px]:col-start-1 @min-[540px]:row-span-2 @min-[540px]:row-start-1">
          <Tile post={post} file={post.video} what="video" />
          <Tile post={post} file={post.cover} what="cover" />
        </div>
        {editing ? <Edit post={post} onDone={() => setEditing(false)} /> : (
          <div className="flex min-w-0 flex-col gap-4">
            <Text post={post} />
            <div className="flex flex-col gap-2">
              <Copy key={post.rev} post={post} />
              {post.posted && <p role="status" data-posted={post.posted} className="m-0 pt-1 text-[14px] leading-normal">Posted on {longDay(post.posted)}</p>}
              <div className="flex gap-2">
                <Btn data-mark="" disabled={busy} onClick={() => void mark(post.posted ? null : dayHere())} className={cn(BUTTON, 'flex-1')}>{post.posted ? 'Undo' : 'I posted it'}</Btn>
                <Btn ref={edit} data-edit-open="" disabled={busy} onClick={() => { setError(undefined); setEditing(true); }} className={cn(BUTTON, 'flex-1')}>Edit</Btn>
              </div>
              {error && <Refused>{error}</Refused>}
            </div>
          </div>
        )}
      </div>
    </Card>
  );
}
