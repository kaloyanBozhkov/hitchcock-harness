// Runs once when the server starts (Next.js instrumentation): one Alma per film across a restart, or, with
// HARNESS_KEEPER=1, the connection to Alma's keeper (docs/keeper.md).
// Not awaited: ending an earlier Alma can take up to ~10 s and must not hold up the server.
export async function register(): Promise<void> {
  if (process.env.NEXT_RUNTIME !== 'nodejs') return;
  const { startAlmaLayer } = await import('./server/claude/almas');
  void startAlmaLayer().catch(() => undefined);
}
