'use client';
// Attaching files, shared by Alma's message box (Composer) and the New film form's idea box (IdeaPage):
// the same three ways in (paste, drop, the paper-clip button), the same "Attaching … %" line and the same errors.
// `useAttach` sends each file to the harness (src/components/lib/uploads.ts), which keeps it and answers with its
// path; the caller turns the kept file into a chip.
import { useRef, useState } from 'react';
import type { Chip } from '@/server/types';
import { sendUpload, UPLOAD_PART, type Attached, type UploadTo } from '@/components/lib/uploads';
import { Removable } from './Chips';
import { cn } from '@/lib/utils';

export interface AttachState {
  /** Sends the files one after another; each kept one goes to `onKept`. */
  attach: (files: File[]) => Promise<void>;
  /** How many files are still being sent. */
  uploading: number;
  /** Why the last file was not attached. */
  error?: string;
  setError: (e: string | undefined) => void;
  /** The file being sent and how much of it is in, for a file that goes in parts. */
  progress?: { name: string; done: number };
}

export function useAttach(to: UploadTo, onKept: (f: Attached) => void): AttachState {
  const [uploading, setUploading] = useState(0);
  const [error, setError] = useState<string>();
  const [progress, setProgress] = useState<{ name: string; done: number }>();
  async function attach(files: File[]) {
    if (!files.length) return;
    setError(undefined);
    setUploading((n) => n + files.length);
    for (const f of files) {
      const big = f.size > UPLOAD_PART;
      if (big) setProgress({ name: f.name || 'the file', done: 0 });
      try {
        const r = await sendUpload(to, f, big ? (done) => setProgress({ name: f.name || 'the file', done }) : undefined);
        if (r.ok) onKept(r.file);
        else setError(r.error);
      } finally {
        setProgress(undefined);
        setUploading((n) => n - 1);
      }
    }
  }
  return { attach, uploading, error, setError, progress };
}

/** Drag and drop of files onto a box: `over` while files are held over it (its border lights). */
export function useFileDrop(attach: (files: File[]) => unknown) {
  const [over, setOver] = useState(false);
  return {
    over,
    props: {
      onDragOver: (e: React.DragEvent) => { if (e.dataTransfer.types.includes('Files')) { e.preventDefault(); setOver(true); } },
      onDragLeave: () => setOver(false),
      onDrop: (e: React.DragEvent) => { if (!e.dataTransfer.files.length) return; e.preventDefault(); setOver(false); void attach(Array.from(e.dataTransfer.files)); },
    },
  };
}

/** The files of a paste, attached; true when there were any (the paste is then the files', not words'). */
export function pasteFiles(e: React.ClipboardEvent, attach: (files: File[]) => unknown): boolean {
  const files = Array.from(e.clipboardData.files);
  if (!files.length) return false;
  e.preventDefault();
  void attach(files);
  return true;
}

/** "Attaching tree.html… 40%" with its bar, or why a file was not attached. */
export function AttachStatus({ s, className }: { s: AttachState; className?: string }) {
  if (!(s.uploading > 0 || s.error)) return null;
  return (
    <div role="status" className={cn('line-in flex flex-col gap-1 px-0.5 text-[11.5px] text-sub', className)}>
      <span>{s.uploading > 0
        ? (s.progress ? `Attaching ${s.progress.name}… ${Math.floor(s.progress.done * 100)}%` : `Attaching ${s.uploading === 1 ? 'the file' : `${s.uploading} files`}…`)
        : s.error}</span>
      {s.uploading > 0 && s.progress && (
        <span aria-hidden="true" className="line-in h-px w-full overflow-hidden rounded-full bg-edge">
          <span className="block h-full bg-ink transition-[width] duration-300 ease-out motion-reduce:transition-none" style={{ width: `${Math.round(s.progress.done * 100)}%` }} />
        </span>
      )}
    </div>
  );
}

/** The paper-clip button, with the file picker it opens. */
export function AttachButton({ onFiles, title = 'Attach a picture or a file. You can also paste one or drop it here.' }: { onFiles: (files: File[]) => unknown; title?: string }) {
  const picker = useRef<HTMLInputElement>(null);
  return (
    <>
      <input ref={picker} type="file" multiple hidden aria-hidden="true" tabIndex={-1} onChange={(e) => { void onFiles(Array.from(e.target.files ?? [])); e.target.value = ''; }} />
      <button type="button" onClick={() => picker.current?.click()} aria-label="Attach a file" title={title}
        className="flex size-8 flex-none cursor-pointer items-center justify-center rounded-lg text-sub hover:bg-raised hover:text-ink">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M21 11.5l-8.6 8.6a5.5 5.5 0 01-7.8-7.8l8.9-8.9a3.7 3.7 0 015.2 5.2l-8.9 8.9a1.8 1.8 0 01-2.6-2.6l8.2-8.2" /></svg>
      </button>
    </>
  );
}

/** Attached files as the chat box's chips, each with its ✕; a removed one fades out where it stood. */
export function AttachedChips({ chips, onRemove, className }: { chips: Chip[]; onRemove: (c: Chip) => void; className?: string }) {
  const [leaving, setLeaving] = useState<Set<string>>(new Set());
  if (!chips.length) return null;
  return (
    <div className={cn('flex min-w-0 flex-wrap items-center gap-1', className)}>
      {chips.map((c) => (
        <Removable key={c.id} c={c} leaving={leaving.has(c.id)} onRemove={() => {
          setLeaving((l) => new Set(l).add(c.id));
          setTimeout(() => { onRemove(c); setLeaving((l) => { const n = new Set(l); n.delete(c.id); return n; }); }, 200);
        }} />
      ))}
    </div>
  );
}
