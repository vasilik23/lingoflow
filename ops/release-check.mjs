import {spawn} from 'node:child_process';
import {closeSync, mkdtempSync, openSync, readFileSync, readdirSync, writeSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const backend = join(root, 'backend');
const [interpreter, ...options] = process.argv.slice(2);
if (!interpreter || interpreter.startsWith('-') || options.some(option => option !== '--ops')) {
  console.error('Usage: node ops/release-check.mjs <path-to-python> [--ops]');
  process.exit(2);
}

const python = resolve(interpreter);
const log = join(mkdtempSync(join(tmpdir(), 'lingoflow-release-')), 'checks.log');
const fd = openSync(log, 'wx', 0o600);

function run(command, args, cwd) {
  return new Promise(done => {
    const child = spawn(command, args, {cwd, stdio: ['ignore', fd, fd]});
    child.once('error', error => {
      writeSync(fd, error.message + '\n');
      done(false);
    });
    child.once('close', code => done(code === 0));
  });
}

const checks = [
  ['djangoTests', python, ['manage.py', 'test'], backend],
  ['djangoCheck', python, ['manage.py', 'check'], backend],
  ['migrationDrift', python, ['manage.py', 'makemigrations', '--check', '--dry-run'], backend],
  ['gitDiff', 'git', ['diff', '--check', 'HEAD', '--'], root],
];
if (options.includes('--ops')) {
  const tests = readdirSync(join(root, 'ops')).filter(name => name.endsWith('.test.mjs'));
  if (tests.length) checks.push(['opsTests', process.execPath, ['--test', ...tests.map(name => join('ops', name))], root]);
}

const results = {};
try {
  for (const [name, command, args, cwd] of checks) {
    writeSync(fd, '\n--- ' + name + ' ---\n');
    const success = await run(command, args, cwd);
    results[name] = {status: success ? 'pass' : 'fail'};
    if (name === 'djangoTests') {
      const count = Number(readFileSync(log, 'utf8').match(/^Ran (\d+) tests?\b/m)?.[1] ?? 0);
      results[name] = {status: success && count > 0 ? 'pass' : 'fail', count};
    }
  }
  if (options.includes('--ops') && !results.opsTests) results.opsTests = {status: 'fail', reason: 'No ops tests found'};
} finally {
  closeSync(fd);
}

const ok = Object.values(results).every(result => result.status === 'pass');
console.log(JSON.stringify({ok, checks: results, log}));
process.exitCode = ok ? 0 : 1;
