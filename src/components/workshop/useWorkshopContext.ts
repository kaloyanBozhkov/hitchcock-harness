'use client';
// Puts what a Workshop page says into the library thread's "Alma sees" (the pinned line and the page's chip).
import { useEffect } from 'react';
import { usePage, useUIActions } from '@/components/data/ui';
import type { WorkshopContext } from './context';

export function useWorkshopContext(c: WorkshopContext, placeholder: string): void {
  usePage(c.pinned, placeholder);
  const { addChip, removeChip } = useUIActions();
  const chip = c.chip ? JSON.stringify(c.chip) : '';
  // the chip is the page's: it goes when the page does, and comes back on the next change of what the page shows
  useEffect(() => {
    if (!chip) return;
    const x = JSON.parse(chip) as NonNullable<WorkshopContext['chip']>;
    addChip(x);
    return () => removeChip(x.id);
  }, [chip, addChip, removeChip]);
}
