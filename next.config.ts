import { existsSync } from "node:fs";
import path from "node:path";
import type { NextConfig } from "next";
import packageJson from "./package.json";

// A plain `next build` (no HARNESS_DIST) empties .next before it builds, .next/builds/ included: in a folder that runs
// the built app that deletes the build its server reads. Refuse it there (docs/built-app.md); worktrees have no builds.
if (!process.env.HARNESS_DIST && process.argv.includes("build") && existsSync(path.join(process.cwd(), ".next", "builds", "current"))) {
  throw new Error("This folder runs the built app (.next/builds/current): a plain `next build` would delete its builds. Use scripts/build-live.sh (or set HARNESS_DIST).");
}

const nextConfig: NextConfig = {
  // The built app (docs/built-app.md): each build goes into its own folder under .next/builds/, named by
  // HARNESS_DIST at build and at start, so a new build never overwrites the files a running `next start` reads.
  // Unset (next dev, a plain next build): .next as before.
  distDir: process.env.HARNESS_DIST || '.next',
  // A build names a new distDir, and Next then adds that folder's types to the tsconfig it checks with. build-live.sh
  // points it at a copy (tsconfig.build-live.json, ignored by git), so tsconfig.json never changes under `next dev`.
  typescript: { tsconfigPath: process.env.HARNESS_TSCONFIG || 'tsconfig.json' },
  // The build traces the files each route might read (*.nft.json, used only by `output: standalone`, which the app does
  // not use; `next start` never reads them). Code that reads harness/ at run time made it list every file there (about
  // a million thumbnail paths, 128 MB of traces per build). The data and tool folders are read from the working folder
  // at run time, never from the build: left out of the traces. This reaches the routes only: the instrumentation trace
  // is kept small by /*turbopackIgnore: true*/ on the calls it followed (src/server/recipes.ts, the harness/ paths).
  outputFileTracingExcludes: {
    '*': ['harness/**', 'studio/**', 'design/**', 'brand/**', 'docs/**', 'tests/**', 'scripts/**', 'recipes/**', 'assets/**', '.next/**', '*.md'],
  },
  cacheComponents: true,
  // the version the sidebar shows under the name (package.json's)
  env: { HARNESS_VERSION: packageJson.version },
  devIndicators: false,
  allowedDevOrigins: ['*.*.ts.net', '*.trycloudflare.com', 'localhost'],
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
