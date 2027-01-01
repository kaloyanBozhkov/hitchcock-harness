// The two presses of the Posts page that write (PUT /api/posts/<id>): the caption and the tags, saved only over the text they were written on, and
// the day a post was posted, which needs no rev since a tick undoes nobody's words. The studio's post.py writes both, and its refusals are the page's.
import path from 'node:path';
import type { Post } from '@/lib/post';
import { Writer } from '../actions/writes';
import { libraryPy, toolWords, WorkshopError } from '../workshop/actions';
import { isDay, postsRoot, readPosts } from './posts';
import { libraryReachable, LibraryUnavailable, mediaPath } from './store';

/** What was sent, as post.py's own arguments. */
function argsOf({ caption, tags, posted, rev }: Record<string, unknown>): string[] {
  const words = caption !== undefined || tags !== undefined;
  if (posted !== undefined) {
    if (words) throw new WorkshopError('the text and the day are two presses');
    if (posted !== null && !isDay(posted)) throw new WorkshopError('say the day it was posted as 2027-01-02, or null');
    return [`--posted=${posted ?? 'none'}`];
  }
  if (!words) throw new WorkshopError('Nothing to change was sent');
  if (typeof rev !== 'string' || !/^[0-9a-f]{12}$/.test(rev)) throw new WorkshopError('say which rev the text was written on');
  if (caption !== undefined && (typeof caption !== 'string' || caption.length > 20_000)) throw new WorkshopError('the caption is a text');
  if (tags !== undefined && !(Array.isArray(tags) && tags.length <= 30 && tags.every((t): t is string => typeof t === 'string' && t.length <= 1000))) throw new WorkshopError('the tags are a list of words');
  const own = (tags as string[] | undefined)?.map((t) => t.trim());
  // the tool splits its one argument at spaces: two words in one field are said to be that here
  const two = own?.find((t) => /[\s,]/.test(t));
  if (two) throw new WorkshopError(`“${two}” is more than one word, and a tag is one`, 422);
  const plain = (s: string): string => s.replace(/\0/g, '');   // no argument can hold it
  return [`--rev=${rev}`, ...(caption !== undefined ? [`--caption=${plain(caption as string)}`] : []), ...(own ? [`--tags=${plain(own.join(' '))}`] : [])];
}

export async function changePost(id: string, body: Record<string, unknown>): Promise<{ post: Post }> {
  const args = argsOf(body);
  if (!(await libraryReachable())) throw new LibraryUnavailable();
  const gone = new WorkshopError('This post is not there any more', 404);
  const before = await readPosts();
  if (![...before.posts, ...before.broken].some((p) => p.id === id)) throw gone;
  await libraryPy('post.py', new Writer(`change post ${id}`, mediaPath), path.join(postsRoot(), id), ['set', id, ...args], toolWords('posts'));
  const post = (await readPosts()).posts.find((p) => p.id === id);
  if (!post) throw gone;
  return { post };
}
