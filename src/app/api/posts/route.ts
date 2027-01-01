// GET /api/posts → {posts, broken, universes: [{id, name}], note?} (src/server/library/posts.ts): the finished videos that are ready for Instagram,
// in the page's order, those whose file cannot be read, and what the universes are called. No POST: a post is made by the studio's post.py.
import { connection } from 'next/server';
import { postList } from '@/server/library/posts';

export async function GET(): Promise<Response> {
  await connection();
  return Response.json(await postList(), { headers: { 'cache-control': 'no-store' } });
}
