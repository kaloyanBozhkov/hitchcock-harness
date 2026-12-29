import type { Metadata } from 'next';
import { TalkStart } from '@/components/talk/TalkStart';

export const metadata: Metadata = { title: 'Talk first' };

// Shell.tsx draws it alone, as it does the record page.
export default function Page() {
  return <TalkStart />;
}
