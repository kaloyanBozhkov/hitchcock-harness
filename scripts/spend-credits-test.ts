// npx tsx scripts/spend-credits-test.ts
// spend.md's cost cell names Higgsfield credits as "N cr", "N credit" or "N credits": every form is counted ("2 credits"
// was once read as unpriced, and another film showed 0 cr over 392 rows). A fal.ai row (#33) is fal.ai dollars.
import { addCosts, parseCost } from '../src/server/films/read/spend';

let bad = 0, n = 0;
const ok = (name: string, cond: boolean, got?: unknown): void => { n++; if (!cond) { bad++; console.error(`✗ ${name}${got === undefined ? '' : `: ${JSON.stringify(got)}`}`); } };
const cr = (cost: string, svc = 'Higgsfield', count?: number) => parseCost(cost, svc, count);

ok('"2 cr"', cr('2 cr').cost.credits === 2 && !cr('2 cr').unpriced, cr('2 cr'));
ok('"2 credits"', cr('2 credits').cost.credits === 2 && !cr('2 credits').unpriced, cr('2 credits'));
ok('"1 credit"', cr('1 credit').cost.credits === 1, cr('1 credit'));
ok('"0.5 Credits"', cr('0.5 Credits').cost.credits === 0.5, cr('0.5 Credits'));
ok('"12 × 0.12 = 1.44 credits": the result', cr('12 × 0.12 = 1.44 credits').cost.credits === 1.44, cr('12 × 0.12 = 1.44 credits'));
ok('"3 credits each" × 4', cr('3 credits each', 'Higgsfield', 4).cost.credits === 12, cr('3 credits each', 'Higgsfield', 4));
ok('"about 6 credits" is an estimate', cr('about 6 credits').estimate && cr('about 6 credits').cost.credits === 6);
ok('"+2 credits" is a refund', cr('+2 credits').refund && cr('+2 credits').cost.credits === -2, cr('+2 credits'));
ok('"$0.18" stays dollars', cr('$0.18', 'another service').cost.usd?.[0].amount === 0.18 && cr('$0.18', 'another service').cost.credits === undefined);
ok('"credited back" is not a number of credits', cr('credited back').unpriced, cr('credited back'));
// fal.ai rows (a Blender film's models, rigs and voices): dollars charged by fal.ai, the bracketed € not read
const FAL = 'fal.ai · Tripo v2.5 image-to-3D';
ok('"about $0.30 (€0.28)" on fal.ai: $0.30 fal.ai, an estimate', cr('about $0.30 (€0.28)', FAL).estimate && JSON.stringify(cr('about $0.30 (€0.28)', FAL).cost) === '{"usd":[{"amount":0.3,"service":"fal.ai"}]}', cr('about $0.30 (€0.28)', FAL));
ok('"$0.28 (€0.26)" on fal.ai: $0.28 fal.ai, settled', !cr('$0.28 (€0.26)', FAL).estimate && cr('$0.28 (€0.26)', FAL).cost.usd?.[0].amount === 0.28 && cr('$0.28 (€0.26)', FAL).cost.usd?.[0].service === 'fal.ai', cr('$0.28 (€0.26)', FAL));
ok('"$0 (failed: …)" on fal.ai: $0, out of the sum', JSON.stringify(addCosts([cr('$0 (failed: image_load_error)', FAL).cost, cr('$0.28 (€0.26)', FAL).cost])) === '{"usd":[{"service":"fal.ai","amount":0.28}]}', addCosts([cr('$0 (failed: image_load_error)', FAL).cost]));
ok('a Higgsfield dollar row stays Higgsfield', cr('$0.18', 'Higgsfield · nano_banana').cost.usd?.[0].service === 'Higgsfield', cr('$0.18', 'Higgsfield · nano_banana'));
console.log(`${n - bad} of ${n} checks passed`);
if (bad) process.exit(1);
