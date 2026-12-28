'use client';
// The record page (/record/<film>): a Blender film's lines, scene by scene, for the owner to speak on their phone. It stands
// alone: no films list and no Alma (Shell.tsx). One column, at most 480 px, also on a computer. The list is the studio's
// (studio/tools/voices/record_page.py make), read again whenever the page comes back into view.
import { useParams } from 'next/navigation';
import { useEffect, useState } from 'react';
import type { RecordCharacter, RecordLine, RecordScene, RecordSheet, RecordView } from '@/server/record/sheet';
import { Media } from '@/components/media/Media';
import { NO_ANSWER, useJson } from '@/components/pages/postCommon';
import { Badge, Card } from '@/components/shell/atoms';
import { Loading } from '@/components/shell/StageTitle';
import { personOf } from '@/lib/person';
import { cn } from '@/lib/utils';

type People = Map<string, RecordCharacter>;

const plural = (n: number, one: string): string => `${n} ${one}${n === 1 ? '' : 's'}`;
/** "S2.1" as it is said: "Scene 2.1". A pick-up keeps its name. */
const sceneWords = (s: RecordScene): string => s.label.replace(/^S(?=\d)/, 'Scene ');
const list = (words: string[]): string => (words.length > 1 ? `${words.slice(0, -1).join(', ')} and ${words.at(-1)}` : words.join(''));

const ASK_AGAIN_MS = 4000;
/** The film's lines, read again each time the page comes back into view, and every few seconds while the Mac does not answer. */
function useRecord(slug: string): { data?: RecordView; error?: string } {
  const [n, setN] = useState(0);
  const { data, error } = useJson<RecordView>(`/api/record/${encodeURIComponent(slug)}`, String(n));
  const away = error === NO_ANSWER;
  useEffect(() => {
    if (!away) return;
    const t = setInterval(() => { if (document.visibilityState === 'visible') setN((x) => x + 1); }, ASK_AGAIN_MS);
    return () => clearInterval(t);
  }, [away]);
  useEffect(() => {
    const look = () => { if (document.visibilityState === 'visible') setN((x) => x + 1); };
    document.addEventListener('visibilitychange', look);
    return () => document.removeEventListener('visibilitychange', look);
  }, []);
  return { data, error: away ? 'Your Mac did not answer. It may be asleep, or the app is not running there.' : error };
}

function Note({ children, alert }: { children: React.ReactNode; alert?: boolean }) {
  return <p role={alert ? 'alert' : 'status'} className={cn('m-0 rounded-[9px] border bg-panel px-4 py-3 text-[15px] leading-normal', alert ? 'border-warn/60' : 'border-edge')}>{children}</p>;
}

/** A character's picture, or the first letter of their name. The name always stands beside it. */
function Face({ who, className }: { who: RecordCharacter; className?: string }) {
  const box = cn('size-7 flex-none rounded-full border border-edge', className);
  return who.picture
    ? <Media path={who.picture} w={160} alt="" missingLabel="" className={box} />
    : <span aria-hidden="true" className={cn(box, 'flex items-center justify-center bg-raised text-[13px] font-medium text-sub')}>{Array.from(who.name)[0]?.toUpperCase()}</span>;
}

/** Who speaks, and in whose voice. */
function Characters({ speakers }: { speakers: RecordCharacter[] }) {
  return (
    <Card aria-label="Characters">
      <ul role="list" className="m-0 list-none p-0">
        {speakers.map((c) => (
          <li key={c.id} className="flex min-h-14 items-center gap-3 border-b border-line px-4 py-2 last:border-b-0">
            <Face who={c} className="size-10" />
            <span className="min-w-0 flex-1 text-[15px] font-medium leading-snug [overflow-wrap:anywhere]">{c.name}</span>
            <Badge dim={!c.own} className="h-auto min-h-5 py-0.5">{c.own ? 'My voice' : 'AI voice'}</Badge>
          </li>
        ))}
      </ul>
    </Card>
  );
}

/** The words, with a written pause and a change of feeling set apart: neither is said. */
function Words({ line }: { line: RecordLine }) {
  return line.read.split(/(\(beat\)|\[[^\]]*\])/).map((part, i) => (i % 2
    ? <i key={i} className="text-[0.75em] text-sub">{part === '(beat)' ? '(pause)' : `(${part.slice(1, -1)})`}</i>
    : part));
}

function Line({ line, who }: { line: RecordLine; who: RecordCharacter }) {
  return (
    <li data-line={line.id} data-own={who.own ? '' : undefined} className={cn('flex flex-col px-4', who.own ? 'gap-1 border-l-2 border-ink py-3' : 'gap-0.5 border-l-2 border-transparent py-2')}>
      <span className="text-[13px] leading-snug text-sub [overflow-wrap:anywhere]">{who.own && <span className="sr-only">Your line. </span>}<span className={cn(who.own && 'font-medium text-ink-2')}>{who.name}</span>{line.feeling && ` · ${line.feeling}`}</span>
      <p lang={who.language} dir="auto" className={cn('m-0 [overflow-wrap:anywhere]', who.own ? 'text-[20px] leading-[1.4] text-ink' : 'text-[15px] leading-normal text-sub')}><Words line={line} /></p>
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

function Scene({ scene, all }: { scene: RecordScene; all: People }) {
  const people = scene.people.map((id) => all.get(id)!);
  const title = `scene-${scene.id}`;
  return (
    <Card aria-labelledby={title}>
      <ScenePicture scene={scene} people={people} />
      <div className="flex flex-col gap-2 px-4 pb-3 pt-3">
        <h2 id={title} className="m-0 text-[17px] font-semibold leading-snug tracking-[-0.01em] [overflow-wrap:anywhere]">{sceneWords(scene)}{scene.title && ` · ${scene.title}`}</h2>
        {scene.happens && <p className="m-0 text-[15px] leading-normal text-sub [overflow-wrap:anywhere]">{scene.happens}</p>}
        {people.length > 0 && (
          <ul role="list" aria-label="In this scene" className="m-0 flex list-none flex-wrap gap-x-4 gap-y-2 p-0">
            {people.map((c) => <li key={c.id} className="flex min-w-0 items-center gap-2 text-[13px] text-ink-3"><Face who={c} /><span className="min-w-0 [overflow-wrap:anywhere]">{c.name}</span></li>)}
          </ul>
        )}
      </div>
      {scene.lines.length > 0 && <ol role="list" className="m-0 flex list-none flex-col gap-1 border-t border-line px-0 py-2">{scene.lines.map((l) => <Line key={l.id} line={l} who={all.get(l.character)!} />)}</ol>}
    </Card>
  );
}

/** "7 lines for you, in 2 scenes". */
function yours(sheet: RecordSheet, all: People): string {
  const mine = sheet.scenes.map((s) => s.lines.filter((l) => all.get(l.character)?.own).length).filter(Boolean);
  const n = mine.reduce((a, b) => a + b, 0);
  return n ? `${plural(n, 'line')} for you, in ${plural(mine.length, 'scene')}` : 'No lines for you yet';
}

function Sheet({ sheet, all }: { sheet: RecordSheet; all: People }) {
  const spoken = new Set(sheet.scenes.flatMap((s) => s.lines.map((l) => l.character)));
  // one row a person: a look of theirs (C01b) has the same voice
  const speakers = sheet.characters.filter((c) => spoken.has(c.id)).filter((c, i, L) => L.findIndex((x) => personOf(x.id) === personOf(c.id)) === i);
  return (
    <>
      {sheet.changed && <Note alert>The script changed since this list was made. Some of these lines may be old.</Note>}
      {!speakers.some((c) => c.own) && <Note>Nobody here speaks with your voice yet. Say which character you want to speak: {list(speakers.map((c) => c.name))}.</Note>}
      <Characters speakers={speakers} />
      {sheet.scenes.map((s) => <Scene key={s.id} scene={s} all={all} />)}
    </>
  );
}

export function RecordPage() {
  const slug = useParams<{ slug: string }>().slug;
  const { data, error } = useRecord(slug);
  if (!data) return <main className="mx-auto flex min-h-dvh w-full max-w-[480px] flex-col justify-center p-4">{error ? <Note alert>{error}</Note> : <Loading error="Reading your lines…" />}</main>;
  const { film, sheet } = data;
  const all: People = new Map(sheet?.characters.map((c) => [c.id, c]));
  return (
    <main className="mx-auto min-h-dvh w-full max-w-[480px]">
      <header className="sticky top-0 z-10 flex flex-col gap-0.5 border-b border-line bg-bg px-4 py-3">
        <h1 className="m-0 line-clamp-2 text-[17px] font-semibold leading-snug tracking-[-0.01em] [overflow-wrap:anywhere]">{film.title}</h1>
        {sheet && <p className="m-0 text-[13px] text-sub">{yours(sheet, all)}</p>}
      </header>
      <div className="flex flex-col gap-4 px-4 pb-12 pt-4">
        {error && <Note alert>{error} What you see here may be old.</Note>}
        {sheet ? <Sheet sheet={sheet} all={all} /> : <Note>There is nothing to record yet. The link works: come back when you are told the scenes are ready.</Note>}
      </div>
    </main>
  );
}
