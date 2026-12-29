import type { Metadata, Viewport } from 'next';
import { TalkStart } from '@/components/talk/TalkStart';

export const metadata: Metadata = { title: 'Talk first' };
// up to the edges of an iPhone, so that the page itself keeps clear of the home bar (env(safe-area-inset-…)); no other page of the app does
export const viewport: Viewport = { viewportFit: 'cover' };

// Shell.tsx draws it alone, as it does the record page.
export default function Page() {
  return <TalkStart />;
}
