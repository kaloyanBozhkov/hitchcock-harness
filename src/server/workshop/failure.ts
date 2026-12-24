// A failed button of the Workshop as its routes answer it: the status and the words.
import { ModelRefused } from '../library/models';
import { LibraryUnavailable } from '../library/store';
import { WorkshopError } from './actions';

export function failure(e: unknown): Response {
  const status = e instanceof WorkshopError || e instanceof ModelRefused ? e.status : e instanceof LibraryUnavailable ? 503 : 500;
  return Response.json({ error: e instanceof Error ? e.message : String(e) }, { status, headers: { 'cache-control': 'no-store' } });
}
