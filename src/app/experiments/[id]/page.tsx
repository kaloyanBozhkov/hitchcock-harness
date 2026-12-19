import { Suspense } from 'react';
import { ExperimentPage } from '@/components/experiments/ExperimentPage';
import { Loading } from '@/components/shell/StageTitle';

// ExperimentPage reads the experiment's id from the address, under a Suspense boundary as the other pages do.
export default function Page() {
  return (
    <Suspense fallback={<Loading error="Reading the experiment…" />}>
      <ExperimentPage />
    </Suspense>
  );
}
