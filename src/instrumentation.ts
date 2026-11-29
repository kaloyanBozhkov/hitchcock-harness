// Runs once when the server starts (Next.js instrumentation): one Alma per film across a restart, or, with
// HARNESS_KEEPER=1, the connection to Alma's keeper (docs/keeper.md); and the fix that lets JSON answers go compressed.
// Not awaited: ending an earlier Alma can take up to ~10 s and must not hold up the server.
export async function register(): Promise<void> {
  if (process.env.NEXT_RUNTIME !== 'nodejs') return;
  // compressed JSON answers: Next's own gzip on every route answer, the state and thread's own brotli (server/encoding.ts)
  (await import('./server/encoding')).fixResponses();
  const { startAlmaLayer } = await import('./server/claude/almas');
  void startAlmaLayer().catch(() => undefined);
}
