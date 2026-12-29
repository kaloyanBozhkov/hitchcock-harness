import type { Metadata } from 'next';
import { Suspense } from 'react';
import { Loading } from '@/components/shell/StageTitle';
import { TalkPage } from '@/components/talk/TalkPage';

export const metadata: Metadata = { title: 'Your talk' };

// TalkPage reads the talk from the address, under a Suspense boundary as the other pages do. Shell.tsx draws it alone.
export default function Page() {
  return (
    <Suspense fallback={<Loading error="Opening your talk…" />}>
      <TalkPage />
    </Suspense>
  );
}
