// MOCK=boards: a Blender take in the New takes page's sample (fixtures/takesinbox.ts), so its chip can be seen: S1's
// "sample take B", one of the takes that came back (takesinbox-takes.ts), rendered on the Mac, as #23's land.py and record_sent.py leave one (its spend row "Blender (local) ·
// EEVEE 480p", 0 cr; its card's line "Blender · 12.0 s · 270x480 · 0 credits"). What is known of it is read through
// the readers' own rules (modelOf, creditsOf), so the chip is the one a real Blender take gets: "Blender · 480p".
import { creditsOf, modelOf, type LandedMap } from '@/components/takes/landed';
import { INBOX_SAMPLE } from './takesinbox-takes';

const F = `assets/films/${INBOX_SAMPLE}`;
const ROW = 'Blender (local) · EEVEE 480p';
const COST = '0 cr';

export const BLENDER_LANDED: LandedMap = {
  [`${F}/blocks/S1/takes/S1-sample-takeB-480p.mp4`]: {
    folder: `${F}/blocks/S1/takes/S1-sample-takeB-480p.mp4`, gen: 'S1', take: 'S1-sample-takeB-480p.mp4', job: '3f2a9c1e-5b7d-4e8f-9a0b-1c2d3e4f5a6b',
    card: { title: 'S1 take B (Blender)', sub: 'Blender · 12.0 s · 270x480 · 0 credits', text: ['Rendered on the Mac from previz take 4, style blocky.'] },
    spend: { ...modelOf(ROW), seconds: 12, credits: creditsOf(COST), costText: COST, from: 'spend.md' },
  },
};
