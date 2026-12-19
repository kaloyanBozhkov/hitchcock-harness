// A way of an experiment as the pages name it: its own name, or "Way A" (server/experiments.ts and the pages).
import type { Variant } from '@/server/experiments';

export const variantName = (v: Pick<Variant, 'key' | 'name'>): string => v.name ?? `Way ${v.key.toUpperCase()}`;
