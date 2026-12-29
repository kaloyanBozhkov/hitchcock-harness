// Runs once when the server starts (Next.js instrumentation): one Alma per film across a restart, or, with
// HARNESS_KEEPER=1, the connection to Alma's keeper (docs/keeper.md); and the fix that lets JSON answers go compressed.
// Not awaited: ending an earlier Alma can take up to ~10 s and must not hold up the server.
export async function register(): Promise<void> {
  if (process.env.NEXT_RUNTIME !== 'nodejs') return;
  // compressed JSON answers: Next's own gzip on every route answer, the state and thread's own brotli (server/encoding.ts)
  (await import('./server/encoding')).fixResponses();
  const { startAlmaLayer } = await import('./server/claude/almas');
  // then lines filed on a record page while the app was away: whoever goes on with the film hears of them
  void startAlmaLayer().catch(() => undefined).then(async () => (await import('./server/record/send')).tellAll()).catch(() => undefined);
  // a talk's recording that nobody ended becomes a part, also with no page open
  const { lookAfterTalks } = await import('./server/talks/pieces');
  void lookAfterTalks().catch(() => undefined);
  setInterval(() => { void lookAfterTalks().catch(() => undefined); }, 60_000).unref();
}
