// GET /api/talks → TalkList (src/lib/talk.ts): the talks there are. POST /api/talks {title?, language?} → 201 TalkView: a new one.
import { connection } from 'next/server';
import { answer, bodyOf, change } from '@/server/talks/answer';
import { viewOf } from '@/server/talks/pieces';
import { listTalks, newTalk } from '@/server/talks/store';

export async function GET(): Promise<Response> {
  await connection();
  return answer('the list', listTalks);
}

export async function POST(req: Request): Promise<Response> {
  await connection();
  return change(req, 'a new one', async () => viewOf(await newTalk(await bodyOf(req))), 201);
}
