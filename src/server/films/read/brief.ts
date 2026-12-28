// brief.md (or story.md for the audio-first films): the title line, the working title, the start date, the aspect ratio,
// the video route (Video: line), the project (Project: line).
import { abs, firstDate, readText, type FilmCtx } from '../util';
import { briefAspect, type Aspect } from '@/lib/frame';
import { briefProject } from '@/lib/project';
import { briefVideo, briefVoices, type FilmVideo, type VoicesRoute } from '@/lib/video';

export interface BriefInfo {
  path: string;
  markdown: string;
  title?: string;
  workingTitle?: string;
  started?: string;
  aspect?: Aspect;
  video?: FilmVideo;              // only when the brief has a Video line (lib/video.ts)
  voices?: VoicesRoute;           // only when the brief has a Voices line ("- Voices: fal", lib/video.ts)
  project?: string;               // only when the brief has a Project line (lib/project.ts)
}

/** "# <Title> (named by the user …; working title was …)" → title and working title. */
export function parseTitleLine(line: string): { title: string; workingTitle?: string } {
  const h = line.replace(/^#+\s*/, '').trim();
  const paren = h.indexOf(' (');
  const title = (paren > 0 ? h.slice(0, paren) : h).replace(/[:\s—-]+(script|story)$/i, '').trim();
  const inside = paren > 0 ? h.slice(paren + 2, h.lastIndexOf(')') > paren ? h.lastIndexOf(')') : undefined) : '';
  const wt = /working title (?:was|is)\s+([^;,()]+)/i.exec(inside);
  if (wt) return { title, workingTitle: wt[1].trim() };
  if (/^working title$/i.test(inside.trim())) return { title, workingTitle: title };
  return { title };
}

export async function readBrief(ctx: FilmCtx): Promise<BriefInfo | undefined> {
  for (const rel of ['brief.md', 'story.md', 'README.md']) {
    const markdown = await readText(abs(ctx, rel));
    if (markdown === undefined) continue;
    const head = markdown.split('\n').find((l) => /^#\s/.test(l));
    if (!head) {
      ctx.warn.add(rel, 'no "# Title" heading');
      continue;
    }
    if (rel === 'README.md' && /^#\s*New film: start here/i.test(head)) continue; // the scaffold's README, not a title
    const { title, workingTitle } = parseTitleLine(head);
    const top = markdown.split('\n').slice(0, 12).join('\n');
    const started = firstDate(/Started ([^.]+)\./.exec(top)?.[1]) ?? firstDate(top);
    const video = briefVideo(markdown, (m) => ctx.warn.add(rel, m));
    const voices = briefVoices(markdown);
    const project = briefProject(markdown, (m) => ctx.warn.add(rel, m));
    return { path: rel, markdown, title, workingTitle, started, aspect: briefAspect(markdown), ...(video ? { video } : {}), ...(voices ? { voices } : {}), ...(project ? { project } : {}) };
  }
  return undefined;
}
