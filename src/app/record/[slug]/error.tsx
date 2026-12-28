'use client';
// The record page when it can't be drawn at all: what to do, in place of the browser's own words.
import { useEffect } from 'react';
import { Note, Tap } from '@/components/record/parts';
import { BROKE } from '@/lib/broke';

export default function RecordError({ error }: { error: unknown }) {
  useEffect(() => { console.error(error); }, [error]);
  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-[480px] flex-col justify-center p-4">
      <Note alert><span>{BROKE}</span><Tap className="px-4" onClick={() => window.location.reload()}>Reload</Tap></Note>
    </main>
  );
}
