'use client';
// The panel of a finished Blender take's check: the grade first, in a word, then what Alma proposes, the faults with the frames
// that show them, and everything the judge looked for, folded. When the newest take hasn't been looked at, it says that first and
// offers to ask for a look; an older take's grade then stands below under its own number. Every action only puts its words in
// Alma's box. What each line says is worked out in lib/judge.ts.
import { useEffect, useRef, useState } from 'react';
import { usePathname } from 'next/navigation';
import { useFilm } from '@/components/data/film';
import { useThread } from '@/components/data/thread';
import { useUI } from '@/components/data/ui';
import { repoPath } from '@/components/lib/format';
import { answersLine, faultCount, judging, lookAsk, lookedAt, lookFirst, lookFooter, lookNext, lookOf, lookRequest, runningWords, type TakeLook } from '@/components/lib/judge';
import { openOf, recipePath, type QCSpec } from '@/components/lib/qc';
import { refData } from '@/components/lib/refPick';
import { Reveal } from '@/components/shell/Reveal';
import { IconChevronRight } from '@/components/shell/icons';
import { cn } from '@/lib/utils';
import { QC_CATEGORIES, type QCAnswer, type QCCategory, type QCReport } from '@/server/types';
import { Arrow, FilterBtn, findingRefOf, Footer, MissRow, QC_HUE, qcRefOf, Shield, targetStatus, type QCTarget } from './QCPanel';

const PRESS = 'inline-flex h-[34px] cursor-pointer items-center whitespace-nowrap rounded-lg px-3.5 text-[13px] max-[760px]:h-11';
const GRADE = { 'really bad': 'text-bad', 'small things': 'text-ink', fine: 'text-ok' } as const;

interface JudgePanelProps { spec: QCSpec; t: QCTarget; look: TakeLook; onClose?: () => void; className?: string }

export function JudgePanel(props: JudgePanelProps) {
  const { tasks } = useThread();
  return <JudgeView {...props} running={judging(tasks, props.look.scene)} />;
}

/** The panel, with the take a judge is looking at right now. */
export function JudgeView({ spec, t, look, running, onClose, className }: JudgePanelProps & { running?: number }) {
  const ui = useUI();
  const { state } = useFilm();
  const [recipe, setRecipe] = useState('recipes/qc-critic.md');
  useEffect(() => { let live = true; void recipePath().then((p) => { if (live) setRecipe(p); }); return () => { live = false; }; }, []);
  const page = usePathname()?.replace(/^\/films\/[^/]+\/?/, '') ?? '';
  const fileOf = (p: string) => (state ? repoPath(state.film.folder, state.film.repo, p) : p);
  const nine = (state?.film.aspect ?? '9:16') === '9:16';

  const r = look.report;
  const chip = { id: `qc:${spec.stage}:${t.target}`, label: `QC · ${t.label}` };
  const first = lookFirst(look);
  const ask = lookAsk(look, running);
  const open = r ? openOf(r) : [];
  const status = targetStatus(t);

  return (
    <section aria-label={`QC · ${t.label} · ${status}`} {...(r ? refData(qcRefOf(r, r.label ?? t.label, page, fileOf)) : {})}
      className={cn('flex max-h-[min(78vh,760px)] min-w-0 flex-col overflow-y-auto overflow-x-clip rounded-[10px] border border-edge bg-[#0C0C0E] shadow-[0_16px_48px_rgba(0,0,0,0.6)]', className)}>
      <div className="flex items-start justify-between gap-4 border-b border-line px-4 pb-3 pt-3.5">
        <div className="flex min-w-0 items-start gap-3">
          <span className="flex size-8 flex-none items-center justify-center rounded-lg border border-edge bg-panel text-ink"><Shield /></span>
          <div className="flex min-w-0 flex-col gap-1">
            <span className="text-[15px] font-semibold tracking-[-0.01em] tabular-nums">QC · {t.label} · {status}</span>
            <span className="text-[12.5px] leading-normal text-sub">Alma’s judge (Opus) looks at a finished take for the faults on the studio’s list.</span>
          </div>
        </div>
        {onClose && (
          <button type="button" onClick={onClose} aria-label="Close QC" className="flex size-8 flex-none cursor-pointer items-center justify-center rounded-lg border border-edge text-sub hover:bg-raised hover:text-ink max-[760px]:size-11">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
          </button>
        )}
      </div>

      {running !== undefined && (
        <div data-qc-running className="flex items-center gap-2 border-b border-line bg-panel px-4 py-2.5 text-[13px] text-ink-2"><span aria-hidden="true" className="dot-run size-2 flex-none rounded-full bg-sub" />{runningWords(running)}</div>
      )}
      {first && <p data-qc-first className="m-0 border-b border-line bg-panel px-4 py-3 text-[13.5px] leading-normal text-ink-2 [overflow-wrap:anywhere]">{first}</p>}

      {r && <Report r={r} looks={t.entry?.history.filter((h) => h.grade) ?? []} now={lookedAt(look)} file={t.target} fileOf={fileOf} nine={nine} page={page} />}

      <Footer compact phoneNote note={lookFooter(look)}>
        {ask && (
          <button type="button" onClick={() => ui.command({ ...chip, label: `${ask} · ${t.label}` }, lookRequest(recipe, look))} className={cn(PRESS, 'bg-ink font-semibold text-bg hover:bg-ink-3')}>{ask}</button>
        )}
        {lookedAt(look) && open.length > 0 && (
          <button type="button" onClick={() => ui.about(chip, `the ${open.length} ${open.length === 1 ? 'fault' : 'faults'} the judge found on ${t.label} (${open.map((m) => m.id).join(', ')}): what to do with them`, `What should Alma do with ${open.length === 1 ? 'it' : 'them'}…`)}
            className={cn(PRESS, 'border border-edge-strong bg-transparent font-medium text-ink hover:bg-raised')}>Tell Alma what to do</button>
        )}
      </Footer>
    </section>
  );
}

/** One look: the grade, what comes next, the faults, what is mended, and every answer. now: it is about the scene's newest take. */
function Report({ r, looks, now, file, fileOf, nine, page }: { r: QCReport; looks: QCReport[]; now: boolean; file: string; fileOf: (p: string) => string; nine: boolean; page: string }) {
  const ui = useUI();
  const [filter, setFilter] = useState<QCCategory | 'all'>('all');
  const [row, setRow] = useState<string>();
  const open = openOf(r);
  const mended = r.misses.filter((m) => !m.open);
  const groups = QC_CATEGORIES.map((c) => ({ c, n: open.filter((m) => m.category === c).length })).filter((g) => g.n);
  const shown = filter === 'all' || !groups.some((g) => g.c === filter) ? open : open.filter((m) => m.category === filter);
  const label = r.label ?? file;
  const list = (misses: QCReport['misses']) => misses.map((m) => (
    <MissRow key={m.id} m={m} judged compact mark={findingRefOf(r, label, m, page, fileOf)} openRow={row === m.id} fileOf={fileOf} nine={nine}
      onClick={() => { setRow(row === m.id ? undefined : m.id); if (m.open) ui.addChip({ id: `qcmiss:${file}:${m.id}`, label: `QC · ${m.where ?? label} · ${m.sub || m.category}` }); }} />
  ));
  return (
    <>
      <div data-qc-grade className="flex flex-col gap-1.5 border-b border-line px-4 py-4">
        <span className={cn('text-[26px] font-semibold leading-none tracking-[-0.02em] first-letter:uppercase', now ? GRADE[r.grade!] : 'text-sub')}>{r.grade}</span>
        <span className="text-[12.5px] tabular-nums text-sub">{label} · {lookOf(r)} · {faultCount(r)}</span>
        {looks.length > 1 && (
          <span className="text-[12px] leading-normal tabular-nums text-mute">
            {looks.slice(-4).map((h, i) => <span key={h.round}>{i > 0 && ' → '}<span className="whitespace-nowrap">take {h.take}: {h.grade}</span></span>)}
          </span>
        )}
      </div>
      <Next words={lookNext(r)} />
      {groups.length > 1 && (
        <div role="group" aria-label="Filter by category" className="flex flex-none flex-nowrap items-center gap-1.5 overflow-x-auto border-b border-line bg-hdr px-4 py-2.5">
          <FilterBtn tall on={shown === open} onClick={() => setFilter('all')}>All <span className="text-mute">{open.length}</span></FilterBtn>
          {groups.map(({ c, n }) => (
            <FilterBtn key={c} tall on={filter === c} onClick={() => setFilter(filter === c ? 'all' : c)}><span className="size-1.5 flex-none rounded-full" style={{ background: QC_HUE[c] }} />{c.replace('+', ' + ')} <span className="text-mute">{n}</span></FilterBtn>
          ))}
        </div>
      )}
      {list(shown)}
      {mended.length > 0 && <Fold title="Fixed since an earlier take" more={` (${mended.length})`}>{list(mended)}</Fold>}
      {!!r.answers?.length && <Answers list={r.answers} />}
    </>
  );
}

/** What Alma proposes: three lines, and the rest on a press. */
function Next({ words }: { words: string }) {
  const [all, setAll] = useState(false);
  const [long, setLong] = useState(false);
  const box = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const el = box.current;
    if (!el || all) return;
    const look = new ResizeObserver(() => setLong(el.scrollHeight > el.clientHeight + 1));
    look.observe(el);
    return () => look.disconnect();
  }, [words, all]);
  return (
    <div className="flex items-start gap-2.5 border-b border-line bg-panel px-4 py-2.5">
      <Arrow className="mt-1 flex-none text-ink" />
      <div className="flex min-w-0 flex-col items-start">
        <span ref={box} className={cn('text-[13.5px] leading-normal [overflow-wrap:anywhere]', !all && 'line-clamp-3')}><span className="font-semibold">Next:</span> {words}</span>
        {long && <button type="button" aria-expanded={all} onClick={() => setAll(!all)} className="cursor-pointer border-0 bg-transparent p-0 text-[12.5px] font-medium text-ink-3 hover:text-ink max-[760px]:min-h-11">{all ? 'less' : 'more'}</button>}
      </div>
    </div>
  );
}

function Fold({ title, more, children }: { title: string; more: string; children: React.ReactNode }) {
  const [shown, setShown] = useState(false);
  return (
    <div className="border-b border-line [&_li:last-child]:border-b-0">
      <button type="button" aria-expanded={shown} onClick={() => setShown(!shown)} className="flex min-h-10 w-full cursor-pointer items-center gap-2 border-0 bg-transparent px-4 py-2 text-left text-[12.5px] font-medium text-ink-3 hover:bg-tile max-[760px]:min-h-11">
        <IconChevronRight size={13} className={cn('flex-none text-sub transition-transform', shown && 'rotate-90')} />
        <span>{title}<span className="font-normal text-sub">{more}</span></span>
      </button>
      <Reveal open={shown}>{children}</Reveal>
    </div>
  );
}

const ANSWERED: Record<QCAnswer['grade'], string> = { 'really bad': 'text-bad', small: 'text-ink', 'not checked': 'text-sub', fine: 'text-sub' };
/** Every fault of the list with its answer, so a new entry can be seen to count. */
function Answers({ list }: { list: QCAnswer[] }) {
  const { looked, skipped } = answersLine(list);
  return (
    <div data-qc-answers>
      <Fold title={looked} more={skipped}>
        <ul className="m-0 flex list-none flex-col gap-1.5 px-4 pb-3">
          {list.map((a) => (
            <li key={a.fault} className="flex flex-wrap items-baseline justify-between gap-x-3 text-[12.5px] leading-normal">
              <span className="min-w-0 text-ink-3">{a.name}</span>
              <span className={cn('flex-none', ANSWERED[a.grade])}>{a.grade}</span>
              {a.note && <span className="w-full text-[12px] text-sub [overflow-wrap:anywhere]">{a.note}</span>}
            </li>
          ))}
        </ul>
      </Fold>
    </div>
  );
}
