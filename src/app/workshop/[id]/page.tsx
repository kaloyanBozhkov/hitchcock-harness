import { Suspense } from 'react';
import { Loading } from '@/components/shell/StageTitle';
import { ModelPage } from '@/components/workshop/ModelPage';

// ModelPage reads the model's id from the address, under a Suspense boundary as the other pages do.
export default function Page() {
  return (
    <Suspense fallback={<Loading error="Reading the model…" />}>
      <ModelPage />
    </Suspense>
  );
}
