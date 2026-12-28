'use client';
// The record page (/record/<film>): a Blender film's lines, scene by scene, for the owner to speak on their phone. It stands
// alone: no films list and no Alma (Shell.tsx). One column, at most 480 px, also on a computer. The list is the studio's
// (studio/tools/voices/record_page.py make); what was recorded and sent is useRecord.ts's, the microphone useRecorder.ts's.
import { useParams } from 'next/navigation';
import { useCallback, useEffect, useMemo, useRef } from 'react';
import type { RecordCharacter, RecordLine, RecordScene, RecordSheet } from '@/server/record/state';
import { Media } from '@/components/media/Media';
import { PlayButton } from '@/components/media/Sound';
import { Card } from '@/components/shell/atoms';
import { Loading } from '@/components/shell/StageTitle';
import { personOf } from '@/lib/person';
import { cn } from '@/lib/utils';
import { soundOfLine } from './heard';
import { OwnLine } from './OwnLine';
import { CharacterSound, WhoseVoice } from './HowItSounds';
import { Choice, isMic, LIT, MicNote, Note, plural, Tap, Words } from './parts';
import type { Recorder, RecorderState, Take } from './recorder';
import { sceneWords } from './scene';
import { SendBar } from './SendBar';
import { Clip, PlayScene, StopBar, useThrough, type Through } from './Through';
import { useRecord, type RecordStore } from './useRecord';
import { useMicBefore, useRecorder } from './useRecorder';

type People = Map<string, RecordCharacter>;
interface Tools { store: RecordStore; recorder: Recorder; mic: RecorderState }

/** A character's picture, or the first letter of their name. The name always stands beside it. */
function Face({ who, className }: { who: RecordCharacter; className?: string }) {
  const box = cn('size-7 flex-none rounded-full border border-edge', className);
  return who.picture
    ? <Media path={who.picture} w={160} alt="" missingLabel="" className={box} />
    : <span aria-hidden="true" className={cn(box, 'flex items-center justify-center bg-raised text-[13px] font-medium text-sub')}>{Array.from(who.name)[0]?.toUpperCase()}</span>;
}

const VOICES = [['own', 'My voice'], ['ai', 'AI voice']] as const;

/** Who speaks, in whose voice and how it sounds: a choice for the whole character, since one with two voices sounds like two people. */
function Characters({ speakers, sheet: { voices, boxless, unread }, store, off }: { speakers: RecordCharacter[]; sheet: RecordSheet; store: RecordStore; off: boolean }) {
  return (
    <Card aria-label="Characters">
      <ul role="list" className="m-0 list-none p-0">
        {speakers.map((c) => (
          <li key={c.id} className="flex flex-col gap-2 border-b border-line px-4 py-3 last:border-b-0">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
              <Face who={c} className="size-10" />
              <span className="min-w-0 flex-[1_1_100px] text-[15px] font-medium leading-snug [overflow-wrap:anywhere]">{c.name}</span>
              <Choice name={`Who speaks ${c.name}`} options={VOICES} value={c.own ? 'own' : 'ai'} off={off} onPick={(voice) => void store.choose(c.id, voice)} className="flex-none" />
            </div>
            {c.own && <CharacterSound who={c} store={store} off={off || !!unread} />}
            {/* without the voice box there is nothing to choose for one who sounds like the owner */}
            {c.own && voices && (c.as || !boxless) && <WhoseVoice who={c} voices={voices} boxless={boxless} store={store} off={off || !!unread} />}
            {c.untold && <p className="m-0 text-[13px] leading-normal text-sub">Alma will ask before it costs anything. What you recorded is kept.</p>}
          </li>
        ))}
      </ul>
    </Card>
  );
}

/** A line somebody else speaks, quiet; with a button to hear it when it has a sound, as the cue for the owner's. */
function Line({ line, n, who, off, lit }: { line: RecordLine; n: number; who: RecordCharacter; off: boolean; lit: boolean }) {
  const sound = soundOfLine(line, false, undefined);
  return (
    <li data-line={line.id} aria-current={lit || undefined} className={cn('flex items-center gap-3 border-l-2 border-transparent px-4 py-2', lit && LIT)}>
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="text-[13px] leading-snug text-sub [overflow-wrap:anywhere]"><span className="tabular-nums">{n}</span> · {who.name}{line.feeling && ` · ${line.feeling}`}</span>
        <p lang={who.language} dir="auto" className="m-0 text-[15px] leading-normal text-sub [overflow-wrap:anywhere]"><Words line={line} /></p>
      </div>
      {sound && <PlayButton path={sound.path} label={`line ${n}, ${who.name}`} disabled={off} className="size-11 disabled:cursor-not-allowed disabled:opacity-50" />}
    </li>
  );
}

/** The place's picture, else the characters side by side; with neither the card starts at its title. */
function ScenePicture({ scene, people }: { scene: RecordScene; people: RecordCharacter[] }) {
  if (scene.picture) return <Media path={scene.picture} w={960} alt="" missingLabel="" className="block aspect-video w-full rounded-t-[8px]" />;
  const faces = people.filter((c) => c.picture).slice(0, 4);
  if (!faces.length) return null;
  return <div className="flex aspect-video overflow-hidden rounded-t-[8px]">{faces.map((c) => <Media key={c.id} path={c.picture} w={640} alt="" missingLabel="" className="h-full min-w-0 flex-1" />)}</div>;
}

function Scene({ scene, all, old, tools, through }: { scene: RecordScene; all: People; old: boolean; tools: Tools; through: Through }) {
  const off = tools.mic.phase !== 'idle';
  const people = scene.people.map((id) => all.get(id)!);
  const title = `scene-${scene.id}`;
  return (
    <Card aria-labelledby={title}>
      {scene.clip ? <Clip path={scene.clip} off={off} /> : <ScenePicture scene={scene} people={people} />}
      <div className="flex flex-col gap-2 px-4 pb-3 pt-3">
        <h2 id={title} className="m-0 text-[17px] font-semibold leading-snug tracking-[-0.01em] [overflow-wrap:anywhere]">{sceneWords(scene)}{scene.title && ` · ${scene.title}`}</h2>
        {scene.happens && <p className="m-0 text-[15px] leading-normal text-sub [overflow-wrap:anywhere]">{scene.happens}</p>}
        {people.length > 0 && (
          <ul role="list" aria-label="In this scene" className="m-0 flex list-none flex-wrap gap-x-4 gap-y-2 p-0">
            {people.map((c) => <li key={c.id} className="flex min-w-0 items-center gap-2 text-[13px] text-ink-3"><Face who={c} /><span className="min-w-0 [overflow-wrap:anywhere]">{c.name}</span></li>)}
          </ul>
        )}
        <PlayScene scene={scene} off={off} through={through} />
      </div>
      {scene.lines.length > 0 && (
        <ol role="list" className="m-0 flex list-none flex-col gap-1 border-t border-line px-0 py-2">
          {scene.lines.map((l, i) => {
            const who = all.get(l.character)!;
            const lit = through.playing?.line === l.id;
            return who.own ? <OwnLine key={l.id} line={l} n={i + 1} who={who} cast={[...all.values()].map((c) => c.name)} old={old} lit={lit} {...tools} /> : <Line key={l.id} line={l} n={i + 1} who={who} off={off} lit={lit} />;
          })}
        </ol>
      )}
    </Card>
  );
}

/** "3 of 7 lines recorded". */
function count(sheet: RecordSheet, all: People): string {
  const mine = sheet.scenes.flatMap((s) => s.lines).filter((l) => all.get(l.character)?.own && l.words);
  const done = mine.filter((l) => l.step !== 'todo' && l.step !== 'nothing').length;
  return mine.length ? `${done} of ${plural(mine.length, 'line')} recorded` : 'No lines for you yet';
}

/** Asked for once, before anything is recorded. */
function MicFirst({ recorder, asking }: { recorder: Recorder; asking: boolean }) {
  return (
    <Note>
      <span>This page needs your microphone. Recordings go to your Mac and nowhere else.</span>
      <Tap primary className="px-4" disabled={asking} onClick={() => void recorder.allow()}>Turn on the microphone</Tap>
      <span className="text-[13px] text-sub">Safari may ask again after a while without recording. To allow it for good: the page menu in the address bar, Website Settings, Microphone, Allow.</span>
    </Note>
  );
}

function Sheet({ sheet, all, tools, through }: { sheet: RecordSheet; all: People; tools: Tools; through: Through }) {
  const { store, recorder, mic } = tools;
  const before = useMicBefore();
  const spoken = new Set(sheet.scenes.flatMap((s) => s.lines.map((l) => l.character)));
  // one row a person: a look of theirs (C01b) has the same voice
  const speakers = sheet.characters.filter((c) => spoken.has(c.id)).filter((c, i, L) => L.findIndex((x) => personOf(x.id) === personOf(c.id)) === i);
  const mine = speakers.some((c) => c.own);
  // the microphone's own trouble is said at the line that asked for it, else here
  const trouble = before === 'none' ? before : mic.line === undefined && isMic(mic.problem) ? mic.problem : undefined;
  return (
    <>
      {sheet.changed && <Note alert>The script changed since this list was made. Some of these lines may be old.</Note>}
      {sheet.unheard && <Note alert>Your lines are in, but Alma did not hear of it. Tell her in the chat.</Note>}
      {sheet.unread && <Note alert>How your lines are to sound can’t be read: the file with the choices is broken. Tell Alma, or whoever gave you the link, before you send.</Note>}
      {!mine && <Note>Choose “My voice” for the character you want to speak.</Note>}
      {mine && (trouble ? <MicNote problem={trouble} onTry={() => void recorder.allow()} /> : before === 'ask' && !mic.used && <MicFirst recorder={recorder} asking={mic.phase === 'asking'} />)}
      <Characters speakers={speakers} sheet={sheet} store={store} off={mic.phase !== 'idle'} />
      {sheet.scenes.map((s) => <Scene key={s.id} scene={s} all={all} old={!!sheet.changed} tools={tools} through={through} />)}
    </>
  );
}

export function RecordPage() {
  const store = useRecord(useParams<{ slug: string }>().slug);
  const { view, error, keep } = store;
  const { recorder, state: mic } = useRecorder(useCallback((t: Take) => keep(t), [keep]));
  // a recording that runs, or is not with the Mac yet, is lost with the page
  const open = mic.phase !== 'idle' || [...store.pending.values()].some((p) => p.state !== 'refused');
  const warn = useRef(open);
  useEffect(() => { warn.current = open; }, [open]);
  useEffect(() => {
    const h = (e: BeforeUnloadEvent) => { if (warn.current) e.preventDefault(); };
    window.addEventListener('beforeunload', h);
    return () => window.removeEventListener('beforeunload', h);
  }, []);
  const through = useThrough(view?.sheet, store.pending);
  const tools = useMemo(() => ({ store, recorder, mic }), [store, recorder, mic]);
  if (!view) return <main className="mx-auto flex min-h-dvh w-full max-w-[480px] flex-col justify-center p-4">{error ? <Note alert>{error}</Note> : <Loading error="Reading your lines…" />}</main>;
  const { film, sheet } = view;
  const all: People = new Map(sheet?.characters.map((c) => [c.id, c]));
  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-[480px] flex-col">
      <header className="sticky top-0 z-10 flex flex-col gap-0.5 border-b border-line bg-bg px-4 py-3">
        <h1 className="m-0 line-clamp-2 text-[17px] font-semibold leading-snug tracking-[-0.01em] [overflow-wrap:anywhere]">{film.title}</h1>
        {sheet && <p className="m-0 text-[13px] text-sub">{count(sheet, all)}</p>}
        {error && <p role="alert" className="m-0 mt-1.5 text-[13px] leading-normal text-warn">{error} What you see here may be old.</p>}
      </header>
      <div className="flex flex-1 flex-col gap-4 px-4 pb-8 pt-4">
        {sheet ? <Sheet sheet={sheet} all={all} tools={tools} through={through} /> : <Note>There is nothing to record yet. The link works: come back when you are told the scenes are ready.</Note>}
      </div>
      {sheet && (
        <div className="sticky bottom-0 z-10">
          <StopBar sheet={sheet} through={through} />
          <SendBar sheet={sheet} own={(id) => !!all.get(id)?.own} store={store} busy={open} />
        </div>
      )}
    </main>
  );
}
