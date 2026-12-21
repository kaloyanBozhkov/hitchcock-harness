// The environment of every program the server runs itself (the studio's Python helpers, ffmpeg and ffprobe, the local
// word models, the caption cards, ps, git, the claude CLI's status checks, the release reads): each spawn passes it.
// Next fills process.env from .env.local, so the server holds the reserve API key, the remote-access key and the fal.ai
// key; none goes to a program it starts. Alma's own environment is almaEnv (claude/reserve.ts), which drops them as
// well. The studio's fal tools read FAL_KEY from .env.local themselves (studio/tools/fal/fallib.py), so it is never in
// a shell where `env` or a crash dump would show it.

/** The server's secrets: the reserve API key (RESERVE_KEY_NAME in claude/reserve.ts), the remote-access key and the fal.ai
 *  key (every paid generation of a Blender film). */
export const SERVER_SECRETS: readonly string[] = ['HARNESS_RESERVE_API_KEY', 'HARNESS_TUNNEL_TOKEN', 'FAL_KEY'];

/** A copy of `base` (process.env by default) without the server's secrets, with `extra` laid over it. */
export function childEnv(extra: Record<string, string | undefined> = {}, base: NodeJS.ProcessEnv = process.env): NodeJS.ProcessEnv {
  const env: NodeJS.ProcessEnv = { ...base };
  for (const k of SERVER_SECRETS) delete env[k];
  return { ...env, ...extra };
}

/** childEnv() for the claude CLI's status checks (`auth status`, `mcp get`): without an API key, an auth token or the
 *  marks of a terminal inside Claude Code, which would change what it reports. */
export function claudeStatusEnv(): NodeJS.ProcessEnv {
  const env = childEnv();
  for (const k of Object.keys(env)) if (k === 'ANTHROPIC_API_KEY' || k === 'ANTHROPIC_AUTH_TOKEN' || k === 'CLAUDECODE' || k.startsWith('CLAUDE_CODE_')) delete env[k];
  return env;
}
