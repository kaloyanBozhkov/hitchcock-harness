// node scripts/with-parent.mjs <command> [args…]
// Runs a command for exactly as long as the program that started this one lives (scripts/dev-remote.mjs starts
// `tailscale serve` through it). That program holds the other end of this one's stdin, and the system closes it however
// the program ends, `kill -9` included. Only the command started here is ever stopped.
import { spawn } from 'node:child_process';

const KILL_MS = 3000;                         // how long the command may take to end before it is killed
const [command, ...args] = process.argv.slice(2);
const child = spawn(command, args, { stdio: ['ignore', 'inherit', 'inherit'] });
child.once('error', (e) => { console.error(e.message); process.exit(1); });
child.once('exit', (code) => process.exit(code ?? 1));

const end = () => {
  child.kill('SIGTERM');
  setTimeout(() => child.kill('SIGKILL'), KILL_MS);
};
process.stdin.once('end', end).once('error', end).resume();
for (const signal of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.once(signal, end);
