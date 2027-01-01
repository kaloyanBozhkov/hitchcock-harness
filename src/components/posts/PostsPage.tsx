'use client';
// Posts: what is ready for Instagram, all of it or one universe's (the address says which; the menu picks it). The user saves the video and the cover,
// copies the text, posts by hand, and says so; nothing is published from here. Those still to post come first, and the posted ones are folded at the
// foot. A post that is ticked stays where it is until the page is opened again, so that a wrong tap is undone at once.
import { useSearchParams } from 'next/navigation';
import { useEffect, useLayoutEffect, useState } from 'react';
import { hasPosts, IN_NONE, inOrder, postsOf, type Post, type PostList } from '@/lib/post';
import { readPosts, usePosts } from '@/components/data/posts';
import { NO_ANSWER } from '@/components/pages/postCommon';
import { Btn, Card } from '@/components/shell/atoms';
import { Header } from '@/components/shell/Header';
import { IconChevronDown } from '@/components/shell/icons';
import { Reveal } from '@/components/shell/Reveal';
import { useNav } from '@/components/shell/Shell';
import { Loading, PageBody } from '@/components/shell/StageTitle';
import { LostLine } from '@/components/workshop/common';
import { useWorkshopContext } from '@/components/workshop/useWorkshopContext';
import { cn } from '@/lib/utils';
import { postsContext } from './context';
import { PostCard } from './PostCard';

const Words = ({ children, ...rest }: { children: React.ReactNode } & Record<`data-${string}`, string>) => <Card dashed className="px-4 py-6 text-[14px] leading-normal text-sub [overflow-wrap:anywhere]" {...rest}>{children}</Card>;

/** What the address asks for: '' for all, and for a universe that is gone or can't be read. */
function pickOf(list: PostList | undefined, asked: string): { pick: string; name: string; lost: boolean } {
  const name = asked === IN_NONE ? 'In no universe' : list?.universes.find((u) => u.id === asked)?.name;
  return name ? { pick: asked, name, lost: false } : { pick: '', name: 'All posts', lost: !!list && !!asked };
}

function Posts({ list, pick, name }: { list: PostList; pick: string; name: string }) {
  const posts = postsOf(list, pick);
  // where each stood when this page first had it: a tick moves nothing until the page is opened again
  const [first, setFirst] = useState<Record<string, string>>({});
  const [open, setOpen] = useState<boolean>();
  // the app keeps a page that is left alive, and brings it back as it was: opened again, it begins anew
  // eslint-disable-next-line react-hooks/set-state-in-effect -- this runs as the page is shown, before it is drawn
  useLayoutEffect(() => { setFirst({}); setOpen(undefined); }, []);
  const fresh = posts.filter((p) => !(p.id in first));
  if (fresh.length) setFirst({ ...first, ...Object.fromEntries(fresh.map((p) => [p.id, p.posted ?? ''])) });
  const rows = inOrder(posts.map(({ id, created }) => ({ id, created, posted: first[id] || undefined }))).map((r) => ({ post: posts.find((p) => p.id === r.id)!, done: !!r.posted }));
  const [waiting, done] = [rows.filter((r) => !r.done), rows.filter((r) => r.done)];
  const shown = open ?? !waiting.length;
  const card = ({ post }: { post: Post }) => <PostCard key={post.id} post={post} universe={pick ? undefined : list.universes.find((u) => u.id === post.universe)?.name ?? 'In no universe'} />;
  if (fresh.length) return null;
  if (!posts.length) {
    // one that can't be read may be the very one that is missed here: the page names it below
    if (list.broken.length) return null;
    return (
      <Words data-empty={pick || 'all'}>
        {pick === IN_NONE ? 'Every post is in a universe.' : pick ? `No posts for ${name} yet. Tell Alma which finished video, and she sets one up.` : 'No posts yet. When a video is finished, tell Alma to set it up as a post.'}
      </Words>
    );
  }
  return (
    <>
      {waiting.map(card)}
      {posts.every((p) => p.posted) && !waiting.length && <Words data-empty="posted">Nothing waits. Everything here is posted.</Words>}
      {done.length > 0 && (
        <div data-posted-fold={done.length} className="flex flex-col">
          <button type="button" aria-expanded={shown} onClick={() => setOpen(!shown)} className="-mx-1 flex min-h-11 w-fit cursor-pointer items-center gap-1.5 rounded-md border-0 bg-transparent px-1 text-[13px] font-medium text-sub transition-colors hover:text-ink">
            <IconChevronDown size={13} className={cn('transition-transform duration-200 motion-reduce:transition-none', shown ? 'rotate-0' : '-rotate-90')} />Posted · {done.length}
          </button>
          <Reveal open={shown}><div className="flex flex-col gap-4 pt-2">{done.map(card)}</div></Reveal>
        </div>
      )}
    </>
  );
}

export function PostsPage() {
  const { data, error, since } = usePosts();
  const asked = useSearchParams()?.get('universe') ?? '';
  const { openNav } = useNav();
  // also when the app brings the page back
  useEffect(() => { void readPosts(); }, []);
  const { pick, name, lost } = pickOf(data, asked);
  useWorkshopContext(postsContext(data, pick, name), 'Ask Alma about a post…');
  const broken = data?.broken.map((b) => b.id) ?? [];
  return (
    <>
      <Header crumbs={[{ label: 'Posts' }]} meta="Finished videos, ready for Instagram" phoneSub="Finished videos, ready for Instagram" />
      <PageBody wide>
        <div className="flex flex-col gap-1.5">
          <span className="lbl">Posts</span>
          <div className="flex items-center justify-between gap-3">
            <h1 className="m-0 min-w-0 text-[20px] font-semibold tracking-[-0.02em] [overflow-wrap:anywhere]">{name}</h1>
            {!!data && hasPosts(data) && !!data.universes.length && <Btn data-universes-open="" onClick={openNav} className="h-11 flex-none px-4 text-[14px] min-[761px]:hidden">Universes</Btn>}
          </div>
          <p className="m-0 max-w-[600px] text-[13px] leading-normal text-sub">Save the video and the cover, copy the text, and post it on Instagram yourself. Then say it is posted.</p>
        </div>
        <LostLine lost={data && since ? { since, ...(error === NO_ANSWER ? {} : { said: error }) } : undefined} />
        {lost && <p role="status" data-lost-universe="" className="m-0 rounded-[9px] border border-dashed border-edge-strong px-4 py-3 text-[13px] leading-normal text-sub">That universe can’t be found right now. These are all posts.</p>}
        {!data ? <Loading error={error ?? 'Reading the posts…'} /> : data.note ? <Words data-note="">{data.note}</Words> : <Posts key={pick} list={data} pick={pick} name={name} />}
        {broken.length > 0 && (
          <Card dashed data-broken-posts={broken.join()} className="px-4 py-3.5 text-[13px] leading-normal text-sub [overflow-wrap:anywhere]">
            {broken.length === 1 ? 'One post could not be read' : `${broken.length} posts could not be read`}: {broken.join(', ')}. Nothing is lost: ask Alma to look at {broken.length === 1 ? 'it' : 'them'}.
          </Card>
        )}
      </PageBody>
    </>
  );
}
