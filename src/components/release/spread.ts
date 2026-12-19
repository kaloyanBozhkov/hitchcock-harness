// The user's first title and first text, set on the other platforms: a choice made for one platform is made for all
// the others at once, and the user can change it on any of them afterwards.
//
// Three roles, each spread on its own: the title, the text that goes with the post ("comment", the user's word), and
// the tags (the user, "the tags are also copied because it makes no sense to do it for each one
// … A maximum of 5 tags and then if other platforms allow for more, we can put more").
// Which fields hold each role on a platform (`roleFields`):
//   title  the fields of the platform's Title box (Reddit, YouTube Shorts); on a platform without a title part whose
//          first box has two or more fields (TikTok's and Instagram's caption: a first line and the rest), that box's
//          first field. Anywhere else (X's and Threads' single post) there is no title: a title spreads nowhere there.
//   text   Reddit's First comment, YouTube's Description (its text fields, not its tags); elsewhere the first box
//          (the caption, the post) without the field the title role took. Never tags, a reply or a first comment
//          elsewhere.
//   tags   the fields of the platform's first Tags box (derive.ts boxesOf): YouTube's Tags, the tags in TikTok's and
//          Instagram's caption. A platform without a Tags box takes no tags.
// A role of several fields is written the way a box written whole is (setPartText): its first field holds the text,
// the others are emptied as the user's own empty text.
//
// The rule (`spreadRole`, run by applyOp after a pick, an own text, a kept option, an option added to the list, or a
// box of exactly the role's fields written whole):
//   - The user chose on a platform when a field of the role has `pick` or `own`.
//   - Spread: its text becomes the chosen one on every other platform (outside its shared group) that has the role, is
//     not locked and has no choice of the user's for it yet, in the same write: the option with the very same words
//     is selected, else one option is added, marked as the user's words (`edited: true`, does "your
//     title on Reddit"), and selected. The receiving field carries `spread: {from, added?}`.
//   - Follow: a receiving field still holding what was spread (the marker kept, its pick that option, nothing typed)
//     follows a later choice on the platform it came from (the typing on Reddit, saved after each pause, included).
//     Any user operation on the receiving field (a pick, an edit, a kept option, a note's button, a link or unlink)
//     drops the marker: from then it is that platform's own and nothing overwrites it.
//   - So the first choice spreads, and a later choice elsewhere spreads nothing: every other platform has a choice by
//     then (one locked at the first spread and open again without a choice is the only one that still takes one).
//   - Locked platforms (asked, scheduled, sending, posted) are never touched. Limits are not applied: an over-long
//     text is added whole and the page marks it red, as it does any text.
//   - The text goes to every platform exactly as chosen.
//   - Tags go as at most 5 (`TAGS_MAX`), the first ones in the user's order, fewer where the platform's own tag cap
//     (platforms.ts `tags.max`) is lower; more can be added there by hand. Each in the receiving platform's own form
//     (`tagsFor`): a tag list of its own (YouTube) as "a, b c" without "#"; tags inside a caption as "#a #bc" (a tag
//     made one word, as derive.ts hashtagsIn reads a hashtag). The same tag twice goes once. Tags a note's button set
//     on a platform (answered, not undone) count as that platform's own: never overwritten.
// Pure: ops.ts, the page and scripts/release-spread-test.ts import it.
import { boxesOf, type Box, platformOf, platformStatus, tagsIn } from './derive';
import type { Candidate, Field, Platform, ReleaseFile } from './file';
import { factsOf, partOf, type PlatformKind } from './platforms';

export type Role = 'title' | 'text' | 'tags';
export const ROLES: Role[] = ['title', 'text', 'tags'];
/** At most this many tags are carried to another platform (the user). */
export const TAGS_MAX = 5;

/** What one spread did: the role, the platform it came from, and each platform it set. `follow`: a later choice
 *  followed, not the first spread. */
export interface Spread {
  role: Role;
  from: string;
  follow?: true;
  to: { id: string; name: string; tags?: { n: number; of: number } }[];
}

/** The parts each kind's text goes into when it has a title part of its own; the others' text is their first box. */
const TEXT_PART: Partial<Record<PlatformKind, string>> = { reddit: 'comment', 'youtube-shorts': 'description' };

const textBoxes = (p: Platform): Box[] => boxesOf(p).filter((b) => b.kind === 'text');

/** The fields that hold a role on a platform, in order; empty when it has none. */
export function roleFields(p: Platform, role: Role): Field[] {
  if (role === 'tags') return boxesOf(p).find((b) => b.kind === 'tags')?.fields ?? [];
  const boxes = textBoxes(p);
  const titleBox = boxes.find((b) => b.part.id === 'title');
  const first = factsOf(p.kind).parts[0];
  const firstBox = boxes.find((b) => b.part.id === first.id);
  const titleInFirst = !titleBox && !!firstBox && firstBox.fields.length >= 2;
  if (role === 'title') return titleBox ? titleBox.fields : titleInFirst ? [firstBox!.fields[0]] : [];
  const want = titleBox ? TEXT_PART[p.kind] : first.id;
  const box = boxes.find((b) => b.part.id === want);
  if (!box) return [];
  return titleInFirst && box === firstBox ? box.fields.slice(1) : box.fields;
}

/** The role a field belongs to on its platform. */
export const roleOf = (p: Platform, fid: string): Role | undefined => ROLES.find((r) => roleFields(p, r).some((f) => f.id === fid));

/** The user chose this role here: a field of it is picked or the user's own. */
export const chose = (fs: Field[]): boolean => fs.some((f) => f.pick !== undefined || f.own);

/** The role's words: the one field with text as it is, else the fields with text, trimmed and joined as their part
 *  joins them. */
export function roleText(p: Platform, fs: Field[]): string {
  const full = fs.filter((f) => f.text.trim());
  if (full.length === 1) return full[0].text;
  return full.map((f) => f.text.trim()).join(fs.length ? partOf(p.kind, fs[0].part).join : '\n');
}

// ---- the tags

/** The tags of a role's fields, bare (no "#"), in order. */
const bareTags = (fs: Field[]): string[] => fs.flatMap((f) => tagsIn(f.text)).map((t) => t.replace(/^#+/, '').trim()).filter(Boolean);

/** How many tags a platform takes from a spread: 5, or its own cap when lower. */
function tagCap(q: Platform): number {
  const b = boxesOf(q).find((x) => x.kind === 'tags');
  const max = b?.part.tags?.max?.value;
  return max !== undefined && max < TAGS_MAX ? max : TAGS_MAX;
}

/** The tags in a platform's own form, the first `cap` of them (the same tag twice goes once). */
export function tagsFor(tags: string[], q: Platform, cap = tagCap(q)): { text: string; n: number; of: number } {
  const b = boxesOf(q).find((x) => x.kind === 'tags');
  const hash = !!b?.inside;
  const seen = new Set<string>();
  const out: string[] = [];
  for (const t of tags) {
    const bare = t.replace(/^#+/, '').trim();
    const x = hash ? `#${bare.replace(/[^\p{L}\p{N}_]/gu, '')}` : bare;
    if (!bare) continue;
    if (x === '#' || seen.has(x.toLowerCase())) continue;
    seen.add(x.toLowerCase());
    out.push(x);
  }
  const kept = out.slice(0, cap);
  return { text: kept.join(hash ? ' ' : ', '), n: kept.length, of: out.length };
}

// ---- the write

/** The platforms that hold a field's text together with `p` (its shared group). */
const groupOf = (file: ReleaseFile, p: Platform, f: Field | undefined): Platform[] =>
  [p, ...(f?.sharedWith ?? []).map((id) => platformOf(file, id)).filter((x): x is Platform => !!x)];

/** A field holds what was spread from `from`, untouched since. */
function holds(f: Field | undefined, from: string): boolean {
  if (!f?.spread || f.spread.from !== from || f.own || f.pick === undefined) return false;
  const c = f.candidates.find((k) => k.id === f.pick);
  return !!c && c.text === f.text;
}

/** An option id free on every one of these fields. */
function freeId(fields: Field[], base: string): string {
  const taken = new Set(fields.flatMap((f) => f.candidates.map((c) => c.id)));
  if (!taken.has(base)) return base;
  for (let i = 2; ; i++) if (!taken.has(`${base}-${i}`)) return `${base}-${i}`;
}

/** Writes the role's text on a group of platforms that receive it together. */
function put(group: Platform[], role: Role, text: string, origin: Platform, does: string): void {
  const all = group.map((q) => roleFields(q, role));
  // the option this spread added before is taken out first (it was ours, and nothing else uses it)
  for (const fs of all) {
    const f0 = fs[0];
    if (f0?.spread?.added && f0.pick) f0.candidates = f0.candidates.filter((c) => c.id !== f0.pick || c.text !== f0.text);
  }
  const id = freeId(all.map((fs) => fs[0]).filter(Boolean), `from-${origin.id}`.slice(0, 40));
  for (const fs of all) {
    const [f0, ...rest] = fs;
    if (!f0) continue;
    let c: Candidate | undefined = f0.candidates.find((k) => k.text === text);
    const added = !c;
    if (!c) { c = { id, text, does, edited: true }; f0.candidates.push(c); }
    f0.text = text;
    f0.pick = c.id;
    delete f0.own; delete f0.from; delete f0.ownWas;
    f0.spread = { from: origin.id, ...(added ? { added: true as const } : {}) };
    for (const g of rest) { g.text = ''; g.own = true; delete g.pick; delete g.from; delete g.spread; }
  }
}

/** The role's name in an added option's words: "your title on Reddit", "your first comment on Reddit". */
function doesFor(origin: Platform, role: Role, fs: Field[]): string {
  if (role === 'title') return `your title on ${origin.name}`;
  if (role === 'tags') return `your tags on ${origin.name}`;
  const box = textBoxes(origin).find((b) => b.fields.some((f) => f.id === fs[0]?.id));
  return `your ${(box?.label ?? 'text').toLowerCase()} on ${origin.name}`;
}

/** A field of `fs` on `q` was set by a note's button the user pressed (answered, not undone). */
function setByNote(file: ReleaseFile, q: Platform, fs: Field[]): boolean {
  return file.platforms.some((x) => x.fields.some((f) => (f.notes ?? []).some((n) => !!n.answered
    && (n.actions.find((a) => a.id === n.answered!.action)?.effect ?? []).some((e) => e.kind === 'set' && e.platforms.includes(q.id) && fs.some((g) => g.id === e.field)))));
}

/** After the user chose `role` on `pid` (the operation already applied to `file`, a copy it may change): the platforms
 *  with no choice take it, and those still holding an earlier spread from `pid` follow. Returns what it did, or nothing. */
export function spreadRole(file: ReleaseFile, pid: string, role: Role, now: Date): Spread | undefined {
  const origin = platformOf(file, pid);
  if (!origin) return undefined;
  const src = roleFields(origin, role);
  if (!src.length || !chose(src)) return undefined;
  const text = roleText(origin, src);
  if (!text.trim()) return undefined;
  const tags = role === 'tags' ? bareTags(src) : [];
  if (role === 'tags' && !tags.length) return undefined;
  const mine = new Set(groupOf(file, origin, src[0]).map((q) => q.id));
  const others = file.platforms.filter((q) => !mine.has(q.id) && roleFields(q, role).length);
  const open = (q: Platform) => !platformStatus(file, q.id, now).locked;
  // a platform takes it when the user has not chosen there, or still holds what came from here (it follows)
  const following = (q: Platform) => holds(roleFields(q, role)[0], origin.id);
  // tags set there by a button of Alma's note (a stopgap some films have) are that platform's own too
  const noteSet = (q: Platform) => role === 'tags' && setByNote(file, q, roleFields(q, role));
  const takers = others.filter((q) => open(q) && ((!chose(roleFields(q, role)) && !noteSet(q)) || following(q)));
  const done = new Set<string>();
  const to: Spread['to'] = [];
  let fresh = false;
  const does = doesFor(origin, role, src);
  for (const q of takers) {
    if (done.has(q.id)) continue;
    const group = groupOf(file, q, roleFields(q, role)[0]).filter((x) => !mine.has(x.id) && roleFields(x, role).length);
    group.forEach((x) => done.add(x.id));
    // a shared group moves together, or not at all
    if (!group.every((x) => takers.includes(x))) continue;
    // tags: in this platform's form, as many as the group's smallest cap takes
    const tg = role === 'tags' ? tagsFor(tags, q, Math.min(...group.map(tagCap))) : undefined;
    if (tg && !tg.n) continue;
    const t = { text: tg ? tg.text : text };
    const cut = tg && tg.n < tg.of ? { n: tg.n, of: tg.of } : undefined;
    const follows = following(q);
    if (follows && roleText(q, roleFields(q, role)) === t.text) continue;
    if (!follows) fresh = true;
    put(group, role, t.text, origin, does + (cut ? `, the first ${cut.n}` : ''));
    for (const x of group) to.push({ id: x.id, name: x.name, ...(cut ? { tags: cut } : {}) });
  }
  return to.length ? { role, from: origin.id, ...(fresh ? {} : { follow: true as const }), to } : undefined;
}

/** The fields a user operation touched on its platform and its shared partners: their spread marker goes (they are
 *  that platform's own from now on). */
export function dropMarkers(file: ReleaseFile, pid: string, fids: string[]): void {
  const p = platformOf(file, pid);
  if (!p) return;
  for (const fid of fids) {
    const f = p.fields.find((x) => x.id === fid);
    for (const q of groupOf(file, p, f)) { const g = q.fields.find((x) => x.id === fid); if (g) delete g.spread; }
  }
}

/** The role a box written whole stands for: only when its fields are exactly the role's. */
export function roleOfBox(p: Platform, fids: string[]): Role | undefined {
  return ROLES.find((r) => { const fs = roleFields(p, r).map((f) => f.id); return fs.length === fids.length && fs.every((id) => fids.includes(id)); });
}

// ---- the words

/** The quiet line under the box where the user chose: "Also set on YouTube Shorts and TikTok." */
export function spreadLine(s: Spread): string {
  const names = s.to.map((x) => x.name);
  const list = (ns: string[]) => (ns.length > 1 ? `${ns.slice(0, -1).join(', ')} and ${ns[ns.length - 1]}` : ns[0] ?? '');
  let line = `Also ${s.follow ? 'changed' : 'set'} on ${list(names)}.`;
  // tags cut to the first few: "The first 5 of your 9 tags." (named per platform when they differ)
  const cut = s.to.filter((x) => x.tags);
  for (const n of [...new Set(cut.map((x) => `${x.tags!.n}/${x.tags!.of}`))]) {
    const on = cut.filter((x) => `${x.tags!.n}/${x.tags!.of}` === n);
    const [k, of] = n.split('/');
    line += ` The first ${k} of your ${of} tags${on.length === names.length ? '' : ` on ${list(on.map((x) => x.name))}`}.`;
  }
  return line;
}

/** What Alma is told in "Alma sees" (a chip with the page's UI actions). */
export function spreadRef(file: ReleaseFile, s: Spread): string {
  const from = platformOf(file, s.from)?.name ?? s.from;
  const what = s.role === 'title' ? 'title' : s.role === 'tags' ? 'tags' : 'text (the comment, description or caption)';
  const each = s.to.map((x) => {
    const q = platformOf(file, x.id);
    const f = q && roleFields(q, s.role)[0];
    return f ? `${x.name}: field "${f.id}", option "${f.pick}"${f.spread?.added ? ' (added, edited: true)' : ' (its own option with the same words)'}${x.tags ? `, the first ${x.tags.n} of ${x.tags.of} tags` : ''}` : x.name;
  });
  return `${s.follow ? `The user changed their ${what} on ${from}; the platforms still holding it as it was spread followed` : `The user's first ${what} choice, on ${from}, was set by the app on the other platforms that had none and are not locked`}: ${each.join('; ')}. In social/release.json each is now that field's pick, with spread: {from: "${s.from}"}. These are the user's choices: do not rewrite or drop them; a later choice on ${from} reaches a platform only while it still holds this one untouched.`;
}
