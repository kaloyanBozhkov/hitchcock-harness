// What Alma is told about the Posts page with every message, as on the Workshop's pages: one short pinned line and one chip the page keeps in "Alma
// sees". Pure, so it can be read without a browser.
import { postsOf, toPost, type PostList } from '@/lib/post';
import { one, type WorkshopContext } from '@/components/workshop/context';

export const POSTS_CHIP = 'keep:posts';
/** The posts told to Alma at most; the rest are counted. */
const LIST_MAX = 12;
const COMMAND = 'Only post.py makes or changes a post, and only the user posts it: .venv/bin/python tools/blender/post.py --help';

/** `pick`: what the page shows ('' for all), and its `name`. */
export function postsContext(list: PostList | undefined, pick: string, name: string): WorkshopContext {
  if (!list) return { pinned: 'Posts' };
  const posts = postsOf(list, pick);
  const rows = posts.slice(0, LIST_MAX).map((p) => `- ${p.id}: ${one(p.title)} · ${p.posted ? `posted ${p.posted}` : 'to post'}`);
  if (posts.length > LIST_MAX) rows.push(`- and ${posts.length - LIST_MAX} more`);
  const universe = list.universes.find((u) => u.id === pick);
  return {
    pinned: `Posts · ${one(name, 40)} · ${toPost(posts)} to post`,
    chip: { id: POSTS_CHIP, label: `Posts · ${posts.length}`, ref: [`The Posts page: finished videos for Instagram. ${universe ? `The user looks at the universe ${one(universe.name)} (${universe.id})` : pick ? 'The user looks at those in no universe' : 'The user looks at all of them'}.`, COMMAND, ...(rows.length ? rows : ['No posts here yet.']), ...(list.broken.length ? [`Cannot be read: ${list.broken.map((b) => `${b.id} (${one(b.why)})`).join(', ')}`] : [])].join('\n') },
  };
}
