// A post: a finished video with its cover, a caption and 3 tags, ready for Instagram (<library>/posts/<id>/post.json, which
// studio/tools/blender/post.py alone writes). It names its universe, or none. The user posts it by hand and says when; nothing is published from
// here. What the tool answers too is in studio/tools/blender/fixtures/post-cases.json. Client-safe: no node imports.
import { projectName } from './project';

/** For the media route; `v` changes with the file. */
export interface PostFile { path: string; v: number; bytes: number }
export interface Post {
  id: string;
  title: string;
  /** Its universe's id, which may be gone; none without. */
  universe?: string;
  /** Left out when the file is gone, as the cover is. */
  video?: PostFile;
  cover?: PostFile;
  caption: string;
  /** Exactly 3, without the #. */
  tags: string[];
  created: string;
  /** The day it was posted; still to post without. */
  posted?: string;
  /** Changes with the file: a text is saved only over the one it was written on. */
  rev: string;
}
export interface BrokenPost { id: string; why: string }
export interface PostList { posts: Post[]; broken: BrokenPost[]; universes: { id: string; name: string }[]; /** Why there is nothing to read. */ note?: string }

export const TITLE_MAX = 80;
export const CAPTION_MAX = 2000;
export const TAG_MAX = 60;
export const TAGS = 3;

/** How long a text is, as the tool counts: an emoji is one. */
export const lengthOf = (s: string): number => [...s].length;

export const titleOf = (raw: string): string => projectName(raw).normalize('NFC');
/** A caption as it is kept: its line breaks, no other invisible controls, nothing empty round it. */
export const captionOf = (raw: string): string => raw.replace(/\r\n?/g, '\n').replace(/\t/g, ' ').replace(/(?!\n)\p{Cc}|\ufeff/gu, '').normalize('NFC').trim();
/** The first hashtag in a caption, which has none: the tags stand apart. "#1" is none, and neither is a # after a letter, a digit or _. */
export const hashtagIn = (caption: string): string | undefined => /(?:^|[^\p{L}\p{N}_])(#[\p{L}\p{N}_]*[\p{L}\p{Nl}\p{No}][\p{L}\p{N}_]*)/u.exec(caption)?.[1];
/** Letters of any alphabet, digits and _, with a letter in it. */
export const isTag = (t: string): boolean => lengthOf(t) <= TAG_MAX && t.normalize('NFC') === t && /^[\p{L}\p{M}\p{N}_]+$/u.test(t) && /\p{L}/u.test(t);

export const tagLine = (tags: readonly string[]): string => tags.map((t) => `#${t}`).join(' ');
/** The text that is pasted into Instagram. */
export const postText = (p: Pick<Post, 'caption' | 'tags'>): string => `${p.caption}\n\n${tagLine(p.tags)}`;

/** Still to post first, the newest first; then the posted ones, the latest day first. */
export function inOrder<T extends Pick<Post, 'id' | 'created' | 'posted'>>(posts: readonly T[]): T[] {
  const words = (a: string, b: string): number => (a < b ? -1 : a > b ? 1 : 0);
  return [...posts].sort((a, b) => Number(!!a.posted) - Number(!!b.posted) || words(b.posted ?? '', a.posted ?? '') || Date.parse(b.created) - Date.parse(a.created) || words(a.id, b.id));
}

/** What the address says for the posts of no universe. */
export const IN_NONE = 'none';
/** The posts of a universe, of none (`IN_NONE`; one whose universe is gone is in none), or all (''). */
export function postsOf(list: Pick<PostList, 'posts' | 'universes'>, pick: string): Post[] {
  if (!pick) return list.posts;
  const there = (p: Post): boolean => list.universes.some((u) => u.id === p.universe);
  return list.posts.filter((p) => (pick === IN_NONE ? !there(p) : p.universe === pick));
}
/** Whether the menu has its part for them: also when the only one can't be read, which the page then says. */
export const hasPosts = (list: Pick<PostList, 'posts' | 'broken'>): boolean => list.posts.length + list.broken.length > 0;
export const toPost = (posts: readonly Post[]): number => posts.filter((p) => !p.posted).length;
