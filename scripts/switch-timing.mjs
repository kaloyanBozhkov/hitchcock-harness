// Times moving between films on a running server, GET requests only (nothing is sent, picked or written):
//   node scripts/switch-timing.mjs <base> <filmA,filmB,filmC,filmD> <threadFilm> <warmFilm>
//   (base: the harness's address, $HARNESS_URL when left out; the films: slugs of four films of yours, a fifth with a
//   long Alma thread, and a small one not in the list that warms the routes first)
// 1. film A cold: time to its first state frame (the state stream a page opens: a `changed` event), and how many it
//    pushes in the 8 s after (a page switching in should get one; a second is waste)
// 2. A again after 10 s away, and after 60 s away
// 3. the longest stall while switching between four films twice (a tiny request, /api/keeper, timed in a loop)
// 4. the first and second read of an Alma thread
// The server should be fresh (no page open) so that "cold" is cold.
const base = process.argv[2] || process.env.HARNESS_URL;
const films = (process.argv[3] || '').split(',').filter(Boolean);
const threadFilm = process.argv[4];
const warmFilm = process.argv[5];
if (!base || films.length !== 4 || !threadFilm || !warmFilm) {
  console.log('usage: node scripts/switch-timing.mjs <base> <filmA,filmB,filmC,filmD> <threadFilm> <warmFilm>');
  process.exit(2);
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const now = () => performance.now();

/** Opens a film's state stream as a page does; `first` resolves with ms to the first data frame. */
function openState(film) {
  const ac = new AbortController();
  const t0 = now();
  let frames = 0;
  let resolveFirst;
  const first = new Promise((r) => (resolveFirst = r));
  (async () => {
    const res = await fetch(`${base}/api/films/${film}/state?stream=1&short=0`, { signal: ac.signal });
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf('\n\n')) >= 0) {
        const frame = buf.slice(0, i);
        buf = buf.slice(i + 2);
        // a whole state (an older server), or the event that a new state is there (the page reads it)
        if (/^data: \{/m.test(frame) || /^event: (changed|stamp)$/m.test(frame)) {
          frames++;
          if (frames === 1) resolveFirst(now() - t0);
        }
      }
    }
  })().catch(() => undefined);
  return { first, frames: () => frames, close: () => ac.abort() };
}

async function timed(url) {
  const t0 = now();
  const res = await fetch(url);
  await res.arrayBuffer();
  return now() - t0;
}

const ms = (x) => `${Math.round(x)} ms`;

// warm the routes (dev compiles each on first use) on a small film not in the list
await timed(`${base}/api/keeper`);
{
  const s = openState(warmFilm);
  await s.first; s.close();
  await timed(`${base}/api/films/${warmFilm}/thread`);
  await sleep(1500);
}

const [A] = films;
const a1 = openState(A);
const cold = await a1.first;
await sleep(8000);
const pushes = a1.frames();
a1.close();
console.log(`A cold: first state ${ms(cold)}; frames in the 8 s after opening: ${pushes}`);

await sleep(10_000);
const a2 = openState(A);
console.log(`A after 10 s away: ${ms(await a2.first)}`);
await sleep(1000); a2.close();

await sleep(60_000);
const a3 = openState(A);
console.log(`A after 60 s away: ${ms(await a3.first)}`);
await sleep(1000); a3.close();

// stall: a tiny request in a loop while switching
let stop = false;
let worst = 0;
const pings = (async () => {
  while (!stop) {
    const t = await timed(`${base}/api/keeper`);
    worst = Math.max(worst, t);
    await sleep(20);
  }
})();
const firsts = [];
const t0 = now();
for (let round = 0; round < 2; round++) {
  for (const f of films) {
    const s = openState(f);
    firsts.push(`${f.split('-')[0]} ${Math.round(await s.first)}`);
    await sleep(1500);
    s.close();
  }
}
await sleep(3000);
stop = true;
await pings;
console.log(`switching 4 films x2 (${ms(now() - t0)}): longest /api/keeper ${ms(worst)}; first state per switch (ms): ${firsts.join(', ')}`);

const th1 = await timed(`${base}/api/films/${threadFilm}/thread`);
const th2 = await timed(`${base}/api/films/${threadFilm}/thread`);
console.log(`thread ${threadFilm}: first read ${ms(th1)}, second ${ms(th2)}`);
