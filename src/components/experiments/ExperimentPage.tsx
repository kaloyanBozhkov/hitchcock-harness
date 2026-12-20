'use client';
// One experiment (the user): the question, the facts, the verdict, then the original clip and each way of
// making the shot again side by side (stacked on a phone): its name, how it was made, its result, what was sent, the
// prompt (folded), the cost, the notes and the winner's mark. "Play all together" starts every clip at the same moment
// and keeps them in step, all muted but the one clicked to hear. Read-only: nothing here picks, saves or spends; the
// cards of its film that wait on it (a still to approve, a go for a paid way) show under the title, answered as in the
// film (ExperimentAsks.tsx).
import { useParams } from 'next/navigation';
import { useCallback, useEffect, useRef, useState } from 'react';
import type { Experiment, ExperimentView, SentItem, Variant } from '@/server/experiments';
import { Header } from '@/components/shell/Header';
import { Loading, StageTitle } from '@/components/shell/StageTitle';
import { StepIntro } from '@/components/intro/StepIntro';
import { Btn, Card } from '@/components/shell/atoms';
import { Reveal } from '@/components/shell/Reveal';
import { IconCheck, IconChevronDown, IconPlay, IconStop, IconVolume, IconVolumeOff } from '@/components/shell/icons';
import { useReleasingRef } from '@/components/media/Media';
import { zoomItems } from '@/components/media/Lightbox';
import { fmtDate } from '@/components/lib/format';
import { useJson } from '@/components/pages/postCommon';
import { cn } from '@/lib/utils';
import { variantName } from '@/lib/experiment-name';
import { useIsPhone } from '@/components/shell/useIsPhone';
import { experimentFileUrl, Status, useFilmTitle } from './common';
import { useAsksSlot, useExperimentsContext } from './ExperimentsAlma';
import { experimentContext } from './context';
import { useFilms } from '@/components/data/films';

/** The page's section: as PageBody, wider, so three or four clips fit side by side. */
function Body({ children }: { children: React.ReactNode }) {
  return <section className="box-border flex w-full max-w-[1320px] flex-col gap-5 px-6 pb-12 pt-6 max-[760px]:px-4 max-[760px]:pt-5">{children}</section>;
}

const Label = ({ children }: { children: React.ReactNode }) => <span className="lbl">{children}</span>;

/** A file the json names that is not in the folder. */
const Missing = ({ file }: { file: string }) => <span className="text-[12px] text-mute"><span className="font-mono text-[11.5px]">{file}</span> is not in the experiment’s folder</span>;

// ---- Playing together

/** Resolves once the clip has enough to play on (readyState 3), fails, or after `ms` (a clip that never loads holds no
 *  one). */
function ready(el: HTMLVideoElement, ms = 8000): Promise<void> {
  if (el.readyState >= 3 || el.error) return Promise.resolve();
  return new Promise((res) => {
    const done = () => { el.removeEventListener('canplay', done); el.removeEventListener('error', done); clearTimeout(t); res(); };
    const t = setTimeout(done, ms);
    el.addEventListener('canplay', done);
    // a file that cannot be played says so at once: no need to wait the whole time for it
    el.addEventListener('error', done);
    // a clip loaded only as far as its first frame goes on loading now that it is asked to play
    if (el.preload !== 'auto') el.preload = 'auto';
  });
}

/** Paused, at the start, and muted unless it is the one to hear. */
function toStart(el: HTMLVideoElement, muted: boolean): void {
  el.pause();
  el.muted = muted;
  el.currentTime = 0;
}

/** Back to loading only its size and length: a clip asked to play loads its whole file, and over a slow link that
 *  must stop once nobody is playing it. */
function rest(el: HTMLVideoElement): void {
  el.pause();
  el.preload = 'metadata';
}

/** Every clip on the page, registered by its column, under the name its column shows. "Play all together" mutes them,
 *  takes them all to the start, waits until each can play, then starts them in one go. A clip that has not loaded by
 *  then is left out (and named in the line beside the button); one that stops to load pauses the rest until it is ready
 *  again; one that drifts more than a quarter second is put back on the time of the first clip that is playing. */
function useTogether() {
  const clips = useRef(new Map<string, { el: HTMLVideoElement; label: string }>());
  const [together, setTogether] = useState(false);
  const [starting, setStarting] = useState(false);
  const [left, setLeft] = useState<string[]>([]);
  const [heard, setHeardState] = useState<string>();
  const heardRef = useRef<string>(undefined);
  const setHeard = useCallback((k: string | undefined) => { heardRef.current = k; setHeardState(k); }, []);
  const on = useRef(false);
  const out = useRef(new Set<HTMLVideoElement>());
  // when each clip was last put back in step: the short load that follows is not a stall
  const moved = useRef(new WeakMap<HTMLVideoElement, number>());
  const phone = useIsPhone();
  const register = useCallback((key: string, el: HTMLVideoElement | null, label = key) => { if (el) clips.current.set(key, { el, label }); else clips.current.delete(key); }, []);
  const group = () => [...clips.current.values()].map((c) => c.el).filter((el) => !out.current.has(el));
  const leadOf = (list: HTMLVideoElement[]) => list.find((el) => !el.paused && !el.ended) ?? list.find((el) => !el.ended);
  const playAll = async () => {
    await Promise.all(group().map((el) => ready(el)));
    if (!on.current) return;
    // a clip with no picture to play by now (an error, a drive that did not answer) is left out of this run
    const failed = [...clips.current.values()].filter((c) => !out.current.has(c.el) && (c.el.error || c.el.readyState < 2));
    for (const c of failed) { out.current.add(c.el); rest(c.el); }
    if (failed.length) setLeft((l) => [...l, ...failed.map((c) => c.label)]);
    const list = group();
    const lead = leadOf(list);
    for (const el of list) if (lead && el !== lead && !el.ended && el.duration > lead.currentTime) el.currentTime = lead.currentTime;
    await Promise.all(list.filter((el) => !el.ended).map((el) => el.play().catch(() => undefined)));
  };
  const finish = () => {
    on.current = false;
    for (const { el } of clips.current.values()) rest(el);
    setTogether(false);
    setStarting(false);
  };
  // keep them in step while they play
  useEffect(() => {
    if (!together) return;
    let held = false;
    const hold = (e: Event) => {
      const el = e.currentTarget as HTMLVideoElement;
      if (held || !on.current || out.current.has(el) || Date.now() - (moved.current.get(el) ?? 0) < 600) return;
      held = true;
      for (const el of group()) el.pause();
      void playAll().finally(() => { held = false; });
    };
    const list = [...clips.current.values()].map((c) => c.el);
    for (const el of list) el.addEventListener('waiting', hold);
    const id = setInterval(() => {
      if (held) return;
      const now = group();
      if (!now.some((el) => !el.ended)) { finish(); return; }
      const lead = leadOf(now);
      if (!lead || lead.paused) return;
      for (const el of now) {
        if (el === lead || el.ended || el.duration < lead.currentTime) continue;
        if (Math.abs(el.currentTime - lead.currentTime) > 0.25) { moved.current.set(el, Date.now()); el.currentTime = lead.currentTime; }
      }
    }, 250);
    return () => { clearInterval(id); for (const el of list) el.removeEventListener('waiting', hold); };
  }, [together]); // eslint-disable-line react-hooks/exhaustive-deps
  async function start() {
    on.current = true;
    out.current.clear();
    setLeft([]);
    setStarting(true);
    // silent before anything plays: the state's mute comes a render later
    for (const [key, { el }] of clips.current) toStart(el, key !== heardRef.current);
    setTogether(true);
    await playAll();
    setStarting(false);
  }
  return { together, starting, left, heard, setHeard, register, start, stop: finish, phone };
}
type Together = ReturnType<typeof useTogether>;

/** A clip: the native player alone; while playing together, no controls, and a click picks it to be heard. */
function Player({ id, file, k, label, t }: { id: string; file: string; k: string; label: string; t: Together }) {
  const own = useRef<HTMLVideoElement | null>(null);
  const release = useReleasingRef(own);
  const { register } = t;
  useEffect(() => { register(k, own.current, label); return () => register(k, null); }, [k, label, register]);
  // the box takes the clip's own shape once its size is known (a 9:16 box until then: most films are upright)
  const [ratio, setRatio] = useState<string>();
  const hearing = t.together && t.heard === k;
  return (
    <div className="relative overflow-hidden rounded-lg border border-line bg-black">
      <video
        ref={release}
        onLoadedMetadata={(ev) => { const v = ev.currentTarget; if (v.videoWidth && v.videoHeight) setRatio(`${v.videoWidth} / ${v.videoHeight}`); }}
        style={ratio ? { aspectRatio: ratio } : undefined}
        src={experimentFileUrl(id, file)} poster={experimentFileUrl(id, file, 640)} preload="metadata" playsInline
        controls={!t.together} muted={t.together && !hearing} aria-label={label}
        onClick={t.together ? (e) => { e.preventDefault(); t.setHeard(hearing ? undefined : k); } : undefined}
        className={cn('block aspect-[9/16] max-h-[72vh] w-full object-contain transition-[aspect-ratio] duration-300 ease-out motion-reduce:transition-none', t.together && 'cursor-pointer')} />
      {/* while playing together: which one is heard, on the clip itself */}
      <span aria-hidden="true"
        className={cn('pointer-events-none absolute left-2 top-2 inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium backdrop-blur transition-opacity duration-200',
          hearing ? 'border-ink/40 bg-black/70 text-ink' : 'border-line bg-black/60 text-sub', t.together ? 'opacity-100' : 'opacity-0')}>
        {hearing ? <><IconVolume size={12} />Heard</> : <><IconVolumeOff size={12} />{t.phone ? 'Tap to hear' : 'Click to hear'}</>}
      </span>
    </div>
  );
}

/** In place of a clip: as tall as a clip when another column has one to line up with, else a short box. */
const NotMade = ({ children, short }: { children: React.ReactNode; short?: boolean }) => (
  <div className={cn('flex w-full items-center justify-center rounded-lg border border-dashed border-edge-strong px-4 text-center text-[12.5px] text-mute', short ? 'h-32' : 'aspect-[9/16] max-h-[72vh]')}>{children}</div>
);

// ---- What was sent

function Sent({ id, items, present }: { id: string; items: SentItem[]; present: Record<string, boolean> }) {
  if (!items.length) return null;
  const pictures = items.filter((s) => s.kind === 'image' && s.file && present[s.file]);
  return (
    <div className="flex flex-col gap-2">
      <Label>What was sent</Label>
      <ul className="m-0 flex list-none flex-col gap-2 p-0">
        {items.map((s, i) => (
          <li key={i} className="flex flex-col gap-1.5">
            <span className="text-[12px] text-sub">{s.label ?? (s.kind === 'video' ? 'A video' : s.kind === 'image' ? 'A picture' : 'Text')}</span>
            {s.kind === 'text' || !s.file ? (
              <p className="m-0 whitespace-pre-wrap rounded-lg border border-line bg-well px-3 py-2 text-[12.5px] leading-normal text-ink-3">{s.text}</p>
            ) : !present[s.file] ? (
              <Missing file={s.file} />
            ) : s.kind === 'video' ? (
              <video src={experimentFileUrl(id, s.file)} poster={experimentFileUrl(id, s.file, 320)} preload="metadata" controls playsInline
                aria-label={s.label ?? s.file} className="block max-h-[220px] w-[140px] rounded-md border border-line bg-black object-contain" />
            ) : (
              <button type="button" aria-label={`See ${s.label ?? s.file} full size`}
                onClick={() => zoomItems(pictures.map((p) => ({ src: experimentFileUrl(id, p.file!), alt: p.label ?? p.file! })), pictures.indexOf(s))}
                className="w-fit cursor-zoom-in rounded-md border border-line bg-black p-0">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={experimentFileUrl(id, s.file, 320)} alt={s.label ?? s.file} loading="lazy" className="block max-h-[180px] max-w-[140px] rounded-md object-contain" />
              </button>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Prompt({ text }: { text: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="flex flex-col">
      <button type="button" aria-expanded={open} onClick={() => setOpen((v) => !v)}
        className="-mx-1 flex w-fit cursor-pointer items-center gap-1.5 rounded-md border-0 bg-transparent px-1 py-0.5 text-[12.5px] font-medium text-sub transition-colors hover:text-ink">
        <IconChevronDown size={13} className={cn('transition-transform duration-200', open ? 'rotate-0' : '-rotate-90')} />
        {open ? 'Hide the prompt' : 'Show the prompt'}
      </button>
      <Reveal open={open}>
        <p className="m-0 mt-2 whitespace-pre-wrap rounded-lg border border-line bg-well px-3 py-2 font-mono text-[11.5px] leading-relaxed text-ink-3">{text}</p>
      </Reveal>
    </div>
  );
}

// ---- The columns

function Column({ children, winner, label }: { children: React.ReactNode; winner?: boolean; label: string }) {
  return (
    // three rows of the page's grid (name, clip, the rest), so the clips of a row of columns start at one height
    <Card as="article" aria-label={label} className={cn('row-span-3 grid grid-rows-subgrid gap-4 p-4', winner && 'border-ink/60')}>{children}</Card>
  );
}

function Original({ e, view, t, short }: { e: Experiment; view: ExperimentView; t: Together; short: boolean }) {
  if (!e.original) return null;
  return (
    <Column label="The original">
      <div className="flex flex-col gap-1">
        <span className="text-[14px] font-semibold tracking-[-0.01em]">The original</span>
        <span className="text-[12.5px] leading-normal text-sub">The shot as it was made first.</span>
      </div>
      {view.present[e.original] ? <Player id={e.id} file={e.original} k="original" label="The original" t={t} /> : <NotMade short={short}><Missing file={e.original} /></NotMade>}
      <div />
    </Column>
  );
}

function VariantColumn({ e, v, view, t, short }: { e: Experiment; v: Variant; view: ExperimentView; t: Together; short: boolean }) {
  const winner = !!e.winner && e.winner === v.key;
  const name = variantName(v);
  return (
    <Column label={name} winner={winner}>
      <div className="flex flex-col gap-1">
        <div className="flex items-start justify-between gap-2">
          <span className="text-[14px] font-semibold tracking-[-0.01em]">{name}</span>
          {winner && <span className="inline-flex h-5 flex-none items-center gap-1 rounded-[10px] bg-ink px-[7px] text-[11px] font-medium text-bg"><IconCheck size={11} />Winner</span>}
        </div>
        {v.how && <span className="text-[12.5px] leading-normal text-sub">{v.how}</span>}
      </div>
      {!v.result ? <NotMade short={short}>Not made yet</NotMade>
        : view.present[v.result] ? <Player id={e.id} file={v.result} k={`v-${v.key}`} label={`${name}, the result`} t={t} />
          : <NotMade short={short}><Missing file={v.result} /></NotMade>}
      <div className="flex flex-col gap-4">
        <Sent id={e.id} items={v.sent} present={view.present} />
        {v.prompt && <Prompt text={v.prompt} />}
        {(v.cost || v.notes) && (
          <div className="flex flex-col gap-2 border-t border-line pt-3 text-[12.5px] leading-normal">
            {v.cost && <div className="flex items-baseline justify-between gap-3"><span className="text-sub">Cost</span><span className="tabular-nums">{v.cost}</span></div>}
            {v.notes && <p className="m-0 text-ink-3">{v.notes}</p>}
          </div>
        )}
      </div>
    </Column>
  );
}

function Fact({ k, children }: { k: string; children: React.ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <span className="text-[12px] text-sub">{k}</span>
      <span className="min-w-0 truncate text-[13px]">{children}</span>
    </div>
  );
}

export function ExperimentPage() {
  const id = useParams<{ id: string }>()?.id ?? '';
  const { data, error } = useJson<ExperimentView>(id ? `/api/experiments/${encodeURIComponent(id)}` : undefined);
  const filmTitle = useFilmTitle();
  const t = useTogether();
  const slot = useAsksSlot();
  const { films } = useFilms();
  // what Alma is told about this page with every message: the experiment, and what is playing (ExperimentsAlma.tsx)
  useExperimentsContext(experimentContext(data, decodeURIComponent(id), (s) => films.some((f) => f.slug === s), { together: t.together, heard: t.heard }));
  const e = data?.experiment;
  const crumbs = [{ label: 'Experiments', href: '/experiments' }, { label: e?.title ?? decodeURIComponent(id) }];
  const back = { label: 'Back to Experiments', href: '/experiments', soft: true };
  if (!data) return <><Header crumbs={crumbs} back={back} /><Loading error={error ?? 'Reading the experiment…'} /></>;
  if (!e) {
    return (
      <>
        <Header crumbs={crumbs} back={back} />
        <Body>
          <Card dashed className="px-4 py-6 text-[13px] leading-normal text-sub duration-200 animate-in fade-in motion-reduce:animate-none">
            This experiment could not be read: {data.broken ?? 'its file is not there'}. Its folder is <span className="break-all font-mono text-[12px] text-ink-3">{data.root}/{data.id}</span>.
            {data.detail && <span className="mt-1.5 block font-mono text-[11.5px] text-mute">{data.detail}</span>}
          </Card>
        </Body>
      </>
    );
  }
  const film = filmTitle(e.film);
  const where = [film, e.shot].filter(Boolean).join(' · ');
  const playable = (e.original && data.present[e.original] ? 1 : 0) + e.variants.filter((v) => v.result && data.present[v.result]).length;
  const cols = (e.original ? 1 : 0) + e.variants.length;
  const made = e.variants.some((v) => v.result);
  const hint = `${t.phone ? 'Tap' : 'Click'} a clip to hear it; the others stay silent.`;
  const leftOut = t.left.length ? `${t.left.join(', ')} could not load and ${t.left.length > 1 ? 'are' : 'is'} left out. ` : '';
  const line = playable < 1 ? 'No clip is made yet.'
    : t.starting ? 'Waiting until every clip has loaded enough to play…'
      : t.together ? `${leftOut}${hint}`
        : `${leftOut}Starts every clip at the same moment, silent; ${t.phone ? 'tap' : 'click'} one to hear it.`;
  return (
    <>
      <Header crumbs={crumbs} back={back} meta={fmtDate(e.date) || undefined} phoneSub={fmtDate(e.date) || undefined} />
      <Body>
        <div className="flex flex-col gap-5 duration-200 animate-in fade-in motion-reduce:animate-none">
          <StageTitle kicker="Experiment" title={e.title} sub={e.question} right={<Status status={e.status} />} />
          <StepIntro step="experiment" />

          {/* the cards of its film that wait for the user on this experiment (ExperimentAsks.tsx, put here by Alma's
              column); a box-less place, so nothing takes room while none waits */}
          <div ref={slot} className="contents" />

          <Card className="grid grid-cols-[repeat(auto-fit,minmax(160px,1fr))] gap-4 px-4 py-3.5">
            <Fact k="Film and shot">{where || '—'}</Fact>
            <Fact k={made ? 'Total cost' : 'Expected cost'}>{data.total ?? '—'}{data.expected && <span className="text-sub"> · {data.expected} more expected</span>}</Fact>
            <Fact k={made ? 'Ways tried' : 'Ways to try'}>{e.variants.length || '—'}</Fact>
            <Fact k="Winner">{e.winner ? (() => { const w = e.variants.find((v) => v.key === e.winner); return w ? variantName(w) : e.winner; })() : 'Not chosen yet'}</Fact>
          </Card>

          {e.verdict && (
            <Card className="flex flex-col gap-1.5 px-4 py-3.5">
              <Label>Verdict</Label>
              <p className="m-0 text-[13.5px] leading-normal">{e.verdict}</p>
            </Card>
          )}

          {cols > 0 && (
            // stays in sight under the header while the clips scroll, so Stop is always at hand
            <div className="sticky top-14 z-10 -my-2 flex flex-wrap items-center gap-x-3 gap-y-2 bg-bg/90 py-2 backdrop-blur max-[760px]:top-0">
              {/* the button and the line fade in on each change (keyed on what they say) */}
              {t.together ? (
                <Btn key="stop" onClick={t.stop} className="duration-200 animate-in fade-in motion-reduce:animate-none"><IconStop size={11} />Stop playing</Btn>
              ) : (
                <Btn key="play" onClick={() => void t.start()} disabled={playable < 1} className="duration-200 animate-in fade-in motion-reduce:animate-none"><IconPlay size={11} />Play all together</Btn>
              )}
              <span key={line} className="text-[12.5px] text-sub duration-200 animate-in fade-in motion-reduce:animate-none">{line}</span>
            </div>
          )}

          {cols > 0 ? (
            <div className="grid grid-cols-[repeat(auto-fill,minmax(250px,1fr))] items-start gap-4 max-[760px]:grid-cols-1">
              <Original e={e} view={data} t={t} short={playable < 1} />
              {e.variants.map((v) => <VariantColumn key={v.key} e={e} v={v} view={data} t={t} short={playable < 1} />)}
            </div>
          ) : (
            <Card dashed className="px-4 py-6 text-[13px] text-sub">No ways of making the shot are written down yet.</Card>
          )}
        </div>
      </Body>
    </>
  );
}
