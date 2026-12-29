import type { Metadata, Viewport } from 'next';
import { Suspense } from 'react';
import { Loading } from '@/components/shell/StageTitle';
import { TalkPage } from '@/components/talk/TalkPage';

export const metadata: Metadata = { title: 'Your talk' };
// up to the edges of an iPhone, so that the page itself keeps clear of the home bar (env(safe-area-inset-…)); no other page of the app does
export const viewport: Viewport = { viewportFit: 'cover' };

// TalkPage reads the talk from the address, under a Suspense boundary as the other pages do. Shell.tsx draws it alone.
export default function Page() {
  return (
    <Suspense fallback={<Loading error="Opening your talk…" />}>
      <TalkPage />
    </Suspense>
  );
}
