// The owner's posts (<library>/posts/<id>/post.json with its video and cover, src/lib/post.ts). Read here only: studio/tools/blender/post.py is the
// one that writes them, and the app runs it (postActions.ts). Its README section has the rules of the file; the two answer alike by
// studio/tools/blender/fixtures/post-cases.json. A file that can't be read is left out, and named. A video or a cover that is gone is left out of its post.
import { createHash } from 'node:crypto';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { CAPTION_MAX, captionOf, hashtagIn, inOrder, isTag, lengthOf, TAGS, TITLE_MAX, titleOf, type BrokenPost, type Post, type PostFile, type PostList } from '../../lib/post';
import { sameKey } from '../../lib/project';
import { STUDIO_MISSING } from '../config';
import { LIBRARY_ID, libraryReachable, libraryRoot, mediaPath } from './store';
import { oddKey, ownFile, ownFolders, readUniverses, type Rule } from './universes';

export const postsRoot = (): string => path.join(libraryRoot(), 'posts');

const like = (re: RegExp): Rule => (v) => typeof v === 'string' && re.test(v);
const text = (rule: (v: string) => boolean): Rule => (v) => typeof v === 'string' && rule(v);
/** A day there is, as 2027-01-02. */
export const isDay = (v: unknown): v is string => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v) && v > '0001' && new Date(`${v}T00:00:00Z`).toJSON()?.slice(0, 10) === v;
const AT = /^(\d{4}-\d{2}-\d{2})T([01]\d|2[0-3]):[0-5]\d:[0-5]\d(Z|[+-]([01]\d|2[0-3]):[0-5]\d)$/;

const KEYS: Record<string, Rule> = {
  format: (v) => v === 1,
  id: like(LIBRARY_ID),
  title: text((v) => !!v && lengthOf(v) <= TITLE_MAX && titleOf(v) === v),
  universe: like(LIBRARY_ID),
  video: like(/^[a-z0-9][a-z0-9-]*\.mp4$/),
  cover: like(/^[a-z0-9][a-z0-9-]*\.(png|jpg)$/),
  caption: text((v) => !!v && lengthOf(v) <= CAPTION_MAX && captionOf(v) === v && !hashtagIn(v) && !/\p{Cs}/u.test(v)),
  tags: (v) => Array.isArray(v) && v.length === TAGS && v.every((t) => typeof t === 'string' && isTag(t)) && new Set(v.map(sameKey)).size === TAGS,
  created: text((v) => isDay(AT.exec(v)?.[1])),
  posted: isDay,
};
type Raw = Omit<Post, 'video' | 'cover' | 'rev'> & { format: 1; video: string; cover: string };

async function fileOf(folder: string, name: string): Promise<PostFile | undefined> {
  const file = path.join(/*turbopackIgnore: true*/ postsRoot(), folder, name);
  const st = await fs.stat(file).catch(() => undefined);
  return st?.isFile() ? { path: mediaPath(file), v: Math.round(st.mtimeMs), bytes: st.size } : undefined;
}

/** In the page's order. */
export async function readPosts(): Promise<{ posts: Post[]; broken: BrokenPost[] }> {
  const root = postsRoot();
  const read = await Promise.all((await ownFolders(root)).map(async (d): Promise<Post | BrokenPost> => {
    const file = await ownFile(root, d, 'post.json');
    if (typeof file === 'string') return { id: d.name, why: file };
    const why = !file.data ? 'it is no post' : oddKey(file.data, KEYS, ['format', 'id', 'title', 'video', 'cover', 'caption', 'tags', 'created']) ?? (file.data.id !== d.name ? 'its id is not the name of its folder' : undefined);
    if (why) return { id: d.name, why };
    const { id, title, universe, caption, tags, created, posted, ...names } = file.data as unknown as Raw;
    const [video, cover] = await Promise.all([fileOf(id, names.video), fileOf(id, names.cover)]);
    return { id, title, ...(universe ? { universe } : {}), ...(video ? { video } : {}), ...(cover ? { cover } : {}), caption, tags, created, ...(posted ? { posted } : {}), rev: createHash('sha256').update(file.bytes).digest('hex').slice(0, 12) };
  }));
  return { posts: inOrder(read.filter((p): p is Post => !('why' in p))), broken: read.filter((p): p is BrokenPost => 'why' in p) };
}

/** All the page and the menu show. */
export async function postList(): Promise<PostList> {
  const [read, { universes }, up] = await Promise.all([readPosts(), readUniverses(), libraryReachable()]);
  return { ...read, universes: universes.map(({ id, name }) => ({ id, name })), ...(up ? {} : { note: STUDIO_MISSING }) };
}
