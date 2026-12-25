'use client';
// Main: the flow board (two chains in parallel, the gate, then the stages in order) and the open node's page
// below it: the gate page while anything waits, else the node in progress. ?open=<node> keeps the choice in the URL.
// design/boards/Main.dc.html. Since ASKS 46 (14 Nov 2026) a row under the flow names what shows below ("Waiting for
// you", and the pressed step beside it); a pressed step shows its content there at once, and a place inside Locations
// or Views opens deeper with ?at=<id>. The change between them fades in; the flow above never moves.
// A step that is its own page (Story, Scenes, Finish, Sound, Release; lib/flow.ts PAGE_STEPS) opens that page at once,
// with nothing in between; an old ?open= address of one goes on to the page.
// ?open=cast is the Cast tab, in place of the Characters page; &group= scrolls it
// to the group pressed on the board.
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { usePage } from '@/components/data/ui';
import type { FlowKey } from '@/components/lib/derive';
import { defaultOpen, flowOf, ORDER, PAGE_STEPS, stepHref, withFilmWaits, type Flow } from '@/components/lib/flow';
import { goBack } from '@/components/shell/BackLink';
import type { FilmState, Stage } from '@/server/types';
import { Header } from '@/components/shell/Header';
import { PageBody, Loading } from '@/components/shell/StageTitle';
import { ReadingNotes } from '@/components/shell/atoms';
import { FlowBoard, glyphOf, type BoardLines, type Glyph } from '@/components/flow/FlowBoard';
import { GatePage } from '@/components/flow/GatePage';
import { NodePage, NodeRight } from '@/components/flow/NodePage';
import { StepBar } from '@/components/flow/StepBar';
import { StepMenu } from '@/components/flow/StepMenu';
import { placeName, placesLine, viewsLine } from '@/components/flow/Places';
import { useShots } from '@/components/edit/ShotViews';
import { useSeenTakes } from '@/components/edit/seenTakes';
import { countWords, cutSrcs } from '@/components/takes/inbox';
import { useFilmCut } from '@/components/shots/useShotPlaces';
import { useDecided } from '@/components/takes/useDecided';
import type { TakeShots } from '@/components/edit/shots';
import { WhatsNextReader, type WhatsNext } from '@/components/flow/useWhatsNext';
import { waitWords } from '@/components/edit/left';
import { waitItemsOf } from '@/components/flow/waitList';
import { castBoxLines, castLine, type CastPart } from '@/components/characters/Cards';
import { castByKind, KINDS, type CastByKind, type CastKind } from '@/components/lib/castKinds';
import { CastTab, castTabLine } from '@/components/cast/CastTab';
import { repoPath } from '@/components/lib/format';
import { useFilmPage, filmMeta, filmMetaText } from './common';
import { CAST_BLENDER, locSay } from '@/components/intro/intros';
import { StepIntro } from '@/components/intro/StepIntro';
import { filmVideo } from '@/lib/video';

/** The flow board's node for each stage number. */
const STAGE_NODE: Record<Stage, FlowKey> = {
  1: 'story', 2: 'faces', 3: 'voices', 4: 'loc', 5: 'previz', 6: 'scenes', 7: 'scenes', 8: 'scenes',
  9: 'edit', 10: 'finish', 11: 'sound', 12: 'release',
};

/** The pinned chip's part on Main: "stage 9 · 1 cut", from the stage's node on the flow board, and the picks waiting
 *  (the film's one count, never the step's own beside it:). */
function stagePinned(stage: Stage | undefined, flow: Flow): string {
  const n = flow.nodes[stage ? STAGE_NODE[stage] : 'story'];
  return [stage ? `stage ${stage}` : n.chip, ...withFilmWaits(n.status || n.name, flow.waiting ? flow.waitWords : '')].join(' · ');
}

/** The line beside the chips: what the open step shows, in a few words. */
function stepLine(s: FilmState, flow: Flow, k: FlowKey, wn: WhatsNext, cast?: CastByKind): string {
  if (k === 'gate') return 'Press a step on the flow to see its content here.';
  if (k === 'loc') return placesLine(s);
  if (k === 'views') return viewsLine(s);
  // what waits for the user first, then the steps left, as What's next's tab says it
  // while pick-ups or retakes are being made it says what they are and where each stands instead
  if (k === 'edit') { const n = waitItemsOf(flow).length; return (flow.work ? [flow.work.line, n && !flow.work.go.length ? waitWords(n) : ''] : ["What's next", n ? waitWords(n) : '', wn.view?.count]).filter(Boolean).join(' · '); }
  if (k === 'release' && wn.posted) return [flow.nodes.release.status, `${wn.posted.n} of ${wn.posted.of} posted`].filter(Boolean).join(' · ');
  if (k === 'faces' || k === 'clothing' || k === 'sheet' || k === 'voices' || k === 'elements') return cast ? castLine(cast, k as CastPart) : flow.nodes[k].status;
  return flow.nodes[k].status;
}

export function MainPage() {
  const { film, state, error, tasks, ui, base } = useFilmPage();
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const flow = useMemo(() => (state ? flowOf(state, tasks) : undefined), [state, tasks]);
  const asked = params.get('open') as FlowKey | null;
  const toPage = asked && PAGE_STEPS.includes(asked) ? stepHref(base, asked) : undefined;
  useEffect(() => { if (toPage) router.replace(toPage); }, [toPage, router]);
  const castOpen = params.get('open') === 'cast';
  const group = params.get('group') as CastKind | null;
  const castOn: CastKind | undefined = group && KINDS.includes(group) ? group : undefined;
  const cast = useMemo(() => (state && flow ? castByKind(state, flow) : undefined), [state, flow]);
  const open: FlowKey = asked && ORDER.includes(asked) && !toPage ? asked : castOpen ? 'gate' : flow ? defaultOpen(flow) : 'gate';
  const at = (open === 'loc' || open === 'views') ? params.get('at') ?? undefined : undefined;

  const firstReady = flow?.gate.find((i) => i.state === 'ready' && i.prediction);
  const go = flow?.gate.find((i) => i.kind === 'go');
  const running = flow?.gate.find((i) => i.kind === 'master' && i.state === 'running');
  usePage(state && flow ? stagePinned(state.film.stage, flow) : undefined, undefined, [
    ...(go ? ['Go for the video'] : []),
    ...(firstReady ? [`Pick ${firstReady.prediction} for ${firstReady.id}`] : []),
    ...(running ? [`Show ${running.id} so far`] : []),
  ].slice(0, 2), ['What did this film cost?', 'What was redone, and why?']);
  const [wn, setWn] = useState<WhatsNext>({});
  const onRead = useCallback((w: WhatsNext) => setWn(w), []);
  // the Shots box counts the shots made, as the Shots page does
  const shots = useShots(film);
  // the takes that came back and wait to be looked at: one quiet box beside Edit, a link to New takes
  const { looked } = useSeenTakes(film);
  const { decided, ready: decidedReady } = useDecided(film);
  const filmCut = useFilmCut(film, state?.updatedAt);
  const inCut = useMemo(() => cutSrcs(filmCut.tl), [filmCut.tl]);
  const newTakes = shots.loaded && decidedReady && filmCut.read ? countWords(shots.takes, looked, decided, inCut) : '';
  const lines = useMemo(() => {
    if (!state || !flow) return undefined;
    const l = boardLines(state, flow, wn, shots.loaded ? shots.takes : undefined, cast);
    return newTakes ? { ...l, takes: { words: newTakes, href: `${base}/takes` } } : l;
  }, [state, flow, wn, shots.loaded, shots.takes, newTakes, base, cast]);
  if (!state || !flow || !cast || toPage) return <Loading error={error} />;

  const onCast = (k?: CastKind) => {
    ui.addChip({ id: 'node', label: k ? `Cast · ${k === 'speaking' ? 'Speaking' : k === 'silent' ? 'Non-speaking' : 'Objects'}` : 'Cast' });
    router.replace(`${pathname}?open=cast${k ? `&group=${k}` : ''}`, { scroll: false });
  };
  const toRepo = (rel?: string) => (rel ? repoPath(state.film.folder, state.film.repo, rel) : undefined);
  const onOpen = (k: FlowKey) => {
    ui.addChip({ id: 'node', label: flow.nodes[k].chip });
    // a step that is its own page opens it, as a link does (Back returns to the flow)
    if (PAGE_STEPS.includes(k)) { router.push(stepHref(base, k)); return; }
    router.replace(`${pathname}?open=${k}`, { scroll: false });
  };
  // one place is its own page (as a character is): opening it adds to the browser's history, so Back returns to the
  // step it was opened from (QC round two); pressing steps replaces the address, as tabs do
  const onAt = (id: string) => router.push(`${pathname}?open=${open}&at=${encodeURIComponent(id)}`, { scroll: false });
  const place = at ? state.locations.find((l) => l.id === at) : undefined;
  const chip = (id: string, label: string, ref?: string) => ui.addChip({ id, label, ref });
  const prefill = (t: string, id: string, label: string) => ui.command({ id, label }, t);
  const n = flow.nodes[open];

  return (
    <>
      {/* What's next for the Edit box, from the script on (15 Nov: before the takes it names the early step to do) */}
      <WhatsNextReader s={state} onRead={onRead} />
      {/* one place, deeper, is its own page as drawn (FlowLocation): the way back and the trail in the header, no board */}
      {place ? (
        <Header crumbs={[{ label: state.film.title, href: base }, { label: n.name, node: <StepMenu flow={flow} base={base} label={n.name} g={glyphOf(n.state)} /> }, { label: placeName(place.name) }]}
          back={{ label: `Back to ${n.name}`, href: `${pathname}?open=${open}` }} phoneSub={n.name} />
      ) : (
        <Header crumbs={[{ label: 'Films' }, { label: state.film.title }]} meta={filmMeta(state)} phoneSub={filmMetaText(state).split(' · ').slice(2).join(' · ')} />
      )}
      {!place && <div className="duration-200 animate-in fade-in-0"><FlowBoard flow={flow} open={castOpen ? 'cast' : open} onOpen={onOpen} lines={lines} cast={{ data: cast, on: castOpen ? castOn : undefined, toRepo, onCast }} /></div>}
      <PageBody>
        <StepBar waiting={flow.waiting} step={castOpen ? 'Cast' : open === 'gate' ? undefined : n.name} line={place ? undefined : castOpen ? `${castTabLine(cast)} · a box on the board scrolls here to its group` : stepLine(state, flow, open, wn, cast)} deep={!!place}
          right={place || open === 'gate' || castOpen ? undefined : <NodeRight s={state} n={n} base={base} />}
          back={place ? `Back to ${n.name}` : undefined} backPhoneOnly onBack={() => goBack(router, `${pathname}?open=${open}`)} onWaiting={() => onOpen('gate')} />
        {castOpen && <StepIntro key="cast" step="cast" say={filmVideo(state).backend === 'blender' ? CAST_BLENDER : undefined} className="duration-200 animate-in fade-in-0 motion-reduce:animate-none" />}
        {open !== 'gate' && <StepIntro key={open} step={open} say={open === 'loc' ? locSay(state) : undefined} className="duration-200 animate-in fade-in-0 motion-reduce:animate-none" />}
        {/* a new step or place fades in; the flow above stays where it is */}
        <div key={`${castOpen ? 'cast' : open}:${place?.id ?? ''}`} data-step-view={castOpen ? 'cast' : open} aria-label={castOpen ? 'Cast' : open === 'gate' ? 'Your picks' : n.name} role="region"
          className="flex flex-col gap-5 duration-200 ease-out animate-in fade-in-0 motion-reduce:animate-none">
          {castOpen
            ? <CastTab s={state} cast={cast} base={base} toRepo={toRepo} focus={castOn} onChip={(id, label) => chip(id, label)} />
            : open === 'gate'
            ? <GatePage s={state} flow={flow} base={base} onChip={chip} onPrefill={prefill} />
            : <NodePage s={state} n={n} base={base} onChip={chip} at={place?.id} onAt={onAt} cast={cast} />}
        </div>
        <ReadingNotes notes={state.warnings} />
      </PageBody>
    </>
  );
}

/** The board's own words where the drawn board says more than a node's short line: the people boxes from the same
 *  Characters cards, Edit's two lines and Release's posts from What's next. */
function boardLines(s: FilmState, flow: Flow, wn: WhatsNext, takes?: TakeShots[], cast?: CastByKind): BoardLines {
  const N = flow.nodes;
  // Shots: "10 scenes planned · 103 made", every shot of every take of the film's scenes (the Shots page's count)
  const ids = new Set(s.scenes.map((x) => x.id));
  const made = takes?.filter((t) => t.state === 'ready' && !t.group && t.seconds && ids.has(t.scene)).reduce((n, t) => n + (t.cuts?.length ?? 0) + 1, 0);
  const shotsBox = s.scenes.length && N.shots.state === 'done' ? `${N.shots.short}${made === undefined ? '' : ` · ${made ? `${made} made` : 'none made yet'}`}` : undefined;
  const withTakes = s.scenes.filter((sc) => sc.takes.some((t) => t.kind === 'take' && t.path)).length;
  const editG: Glyph = !s.scenes.length || !withTakes ? glyphOf(N.edit.state) === 'run' ? 'run' : 'todo' : withTakes === s.scenes.length ? 'done' : 'run';
  const edit0: { line: string; g: Glyph } = s.scenes.length && withTakes ? { line: `${withTakes} of ${s.scenes.length} scenes have takes`, g: editG } : { line: N.edit.short || 'not yet', g: editG };
  // a card that asks about the edit, the scenes, the finish or the sound waits in Edit's box (they are inside it now)
  const asking = flow.asks.filter((c) => c.place === 'edit' || c.place === 'scenes' || c.place === 'finish' || c.place === 'sound').length;
  const running = [N.scenes, N.finish, N.sound].some((x) => x.state === 'running');
  const edit = asking ? { line: `${asking === 1 ? '1 waits' : `${asking} wait`} for you · ${edit0.line}`, g: 'now' as const } : running && edit0.g !== 'now' ? { ...edit0, g: 'run' as const } : edit0;
  // pick-ups or retakes being made: what they are and where each stands, in place of What's next's step
  const work = flow.work;
  const editW = work ? { line: asking && !work.go.length ? `${asking === 1 ? '1 waits' : `${asking} wait`} for you · ${work.headline}` : work.headline, g: (work.go.length || asking ? 'now' : 'run') as Glyph } : edit;
  const delivered = s.film.status === 'delivered';
  // texts written before the final: the step's own words ("texts, no final"), not "0 of 6 posted"
  const p = !delivered && s.post?.release && !s.post.release.final ? undefined : wn.posted;
  const release: BoardLines['release'] = p
    ? { line: `${p.n} of ${p.of} posted`, g: p.n >= p.of ? 'done' : wn.view?.current === 'posted' ? 'now' : 'todo' }
    : { line: N.release.short || 'not yet', g: delivered ? 'done' : 'todo' };
  return { box: { ...(cast ? castBoxLines(cast, flow) : {}), ...(shotsBox ? { shots: shotsBox } : {}) }, edit: editW, next: work ? work.detail : wn.next, nextG: work ? (work.go.length ? 'now' : 'run') : undefined, release };
}
