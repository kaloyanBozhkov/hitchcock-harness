// The model in the pickers (the thread's header, the New film form): what they say of "Default" (Claude Code's own setting,
// named when it is known, or on a thread on Blender the most capable model, BLENDER_MODEL), and which of the server's
// answers the header follows.
import { ALMA_MODELS, type AlmaModel, type ThreadInfo } from '@/server/types';

/** The header's model: the choice ('' = Default), what Default is and why, and the model she was last seen running on. */
export interface HeaderModel { choice: AlmaModel; fallback?: string; why?: ThreadInfo['defaultWhy']; served?: string }

/** A model as the picker names it ("fable" → "Fable"); one it does not offer as it came ("opus[1m]"). */
const named = (id: string): string => ALMA_MODELS.find((m) => m.id === id)?.label ?? id;

/** "Default", "Default · opus[1m]", "Default · Fable (Blender)": short, the picker is narrow. */
export function defaultLabel(fallback?: string, why?: HeaderModel['why']): string {
  if (!fallback) return 'Default';
  return why ? `Default · ${named(fallback)} (Blender)` : `Default · ${fallback}`;
}

/** The same in a sentence, for the picker's tooltip. */
export function defaultWords(fallback?: string, why?: HeaderModel['why'], library = false): string {
  if (!why) return `Default is Claude Code's own setting${fallback ? ` (${fallback})` : ''}.`;
  return `${library ? 'The library thread' : 'A Blender film'} runs on the most capable model unless you pick another.`;
}

/** What the header takes from each ThreadInfo of one open thread; undefined: nothing, it stays. One from before the
 *  thread's choice and default were read (a stream's first frame, a keeper not connected yet) says nothing, and the
 *  answer to ?info=1 (`answer`) can come after a newer frame of the stream, which then holds. */
export function headerModel(): (i: ThreadInfo, from: 'answer' | 'stream') => HeaderModel | undefined {
  let streamed = false;
  return (i, from) => {
    if ((i.defaultModel === undefined && !i.model) || (from === 'answer' && streamed)) return undefined;
    if (from === 'stream') streamed = true;
    return { choice: i.model ?? '', fallback: i.defaultModel ?? undefined, why: i.defaultWhy, served: i.servedModel };
  };
}
