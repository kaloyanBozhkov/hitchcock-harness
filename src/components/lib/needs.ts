// What a character of a film has to have at all, whatever is made of it. Pure; apart from derive.ts, which
// components/edit/takesReady.ts is read by.
import type { CharacterRef } from '@/server/types';

/** Needs a voice and a video element: not an extra, and has lines. A silent character is done with the image element. */
export const speaks = (c: CharacterRef) => !c.extra && !c.silent;

export type CharacterNeed = 'face' | 'clothing' | 'sheet' | 'voice' | 'element';
/** Whether a part is asked for of this character at all, made or not: the one answer for every page, so that none asks for
 *  what another calls done. A character shown with a 3D model has its face and clothing on it and stands in the scenes
 *  itself: only a speaking one's voice is left. A group has no face; who has no lines, no voice and no video element. */
export const needs = (c: CharacterRef, part: CharacterNeed): boolean => (part === 'voice' ? speaks(c) : !c.model && (part === 'element' ? speaks(c) : part === 'face' ? !c.extra : true));
