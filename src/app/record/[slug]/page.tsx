import type { Metadata } from 'next';
import { Suspense } from 'react';
import { RecordPage } from '@/components/record/RecordPage';
import { Loading } from '@/components/shell/StageTitle';

export const metadata: Metadata = { title: 'Your lines' };

// RecordPage reads the film from the address, under a Suspense boundary as the other pages do. Shell.tsx draws it alone.
export default function Page() {
  return (
    <Suspense fallback={<Loading error="Reading your lines…" />}>
      <RecordPage />
    </Suspense>
  );
}
