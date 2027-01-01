'use client';
// The menu's own part for the posts (Sidebar.tsx), once there is one: all of them, each universe, and those in none, with how many are still to post.
// The pick is the page's address, so that Back works and a link can name it.
import Link from 'next/link';
import { usePathname, useSearchParams } from 'next/navigation';
import { hasPosts, IN_NONE, postsOf, toPost } from '@/lib/post';
import { usePosts } from '@/components/data/posts';
import { cn } from '@/lib/utils';

export const postsHref = (pick: string): string => (pick ? `/posts?universe=${pick}` : '/posts');

export function PostsMenu({ onNavigate }: { onNavigate?: () => void }) {
  const { data } = usePosts();
  const here = usePathname() === '/posts';
  const asked = useSearchParams()?.get('universe') ?? '';
  if (!data || !hasPosts(data)) return null;
  const rows = [{ id: '', name: 'All' }, ...data.universes, ...(postsOf(data, IN_NONE).length ? [{ id: IN_NONE, name: 'In no universe' }] : [])];
  const at = rows.some((r) => r.id === asked) ? asked : '';
  return (
    <div data-posts-menu="" role="group" aria-label="Posts" className="flex flex-col pb-5 duration-200 animate-in fade-in motion-reduce:animate-none">
      <div className="lbl px-2.5 pb-1.5">Posts</div>
      <div className="flex flex-col gap-0.5">
        {rows.map((r) => {
          const n = toPost(postsOf(data, r.id));
          const on = here && at === r.id;
          return (
            <Link key={r.id} href={postsHref(r.id)} onClick={onNavigate} aria-current={on ? 'page' : undefined} aria-label={`Posts, ${r.name}${n ? `, ${n} to post` : ''}`}
              className={cn('flex h-9 cursor-pointer items-center justify-between gap-2 rounded-lg px-2.5 text-left no-underline max-[760px]:h-11', on ? 'bg-raised text-ink' : 'text-[#D4D4D8] hover:bg-panel')}>
              <span className="truncate text-[13.5px]">{r.name}</span>
              {n > 0 && <span className="flex-none text-[12px] tabular-nums text-sub">{n}</span>}
            </Link>
          );
        })}
      </div>
    </div>
  );
}
