import type { RecordScene } from '@/server/record/state';

/** "S2.1" as it is said: "Scene 2.1". A pick-up keeps its name. */
export const sceneWords = (s: Pick<RecordScene, 'label'>): string => s.label.replace(/^S(?=\d)/, 'Scene ');
