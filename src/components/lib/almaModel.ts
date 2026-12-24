// What the model pickers (the thread's header, the New film form) say of "Default": Claude Code's own setting, named when
// it is known, or on a thread on Blender the most capable model (BLENDER_MODEL). `blender`: a Blender film, or the
// library thread, which is on Blender and no film.
import { ALMA_MODELS } from '@/server/types';

export type BlenderThread = 'film' | 'library';

/** A model as the picker names it ("fable" → "Fable"); one it does not offer as it came ("opus[1m]"). */
const named = (id: string): string => ALMA_MODELS.find((m) => m.id === id)?.label ?? id;

/** "Default", "Default · opus[1m]", "Default · Fable (Blender film)". */
export function defaultLabel(fallback?: string, blender?: BlenderThread): string {
  if (!fallback) return 'Default';
  if (!blender) return `Default · ${fallback}`;
  return `Default · ${named(fallback)} (${blender === 'film' ? 'Blender film' : 'Blender'})`;
}

/** The same in a sentence, for the picker's tooltip. */
export function defaultWords(fallback?: string, blender?: BlenderThread): string {
  if (!blender) return `Default is Claude Code's own setting${fallback ? ` (${fallback})` : ''}.`;
  return `${blender === 'film' ? 'A Blender film' : 'Blender work in the library'} runs on the most capable model unless you pick another.`;
}
