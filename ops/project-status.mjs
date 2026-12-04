import {execFileSync} from 'node:child_process';
import {readFileSync} from 'node:fs';

const root = new URL('../', import.meta.url);
const git = (...args) => execFileSync('git', args, {cwd: root, encoding: 'utf8'}).trimEnd();

try {
  const readme = readFileSync(new URL('README.md', root), 'utf8');
  const section = readme.split(/^### Дальше[^\n]*\r?$/mu)[1] ?? '';
  const row = section.split(/^#{1,3} /mu)[0].split(/\r?\n/u)
    .find(line => /^\|\s*P1\s*·\s*следующий шаг\s*\|/u.test(line));
  const [, , topic, action, evidence] = row?.split('|').map(cell => cell.trim()) ?? [];

  const status = {
    branch: git('branch', '--show-current') || null,
    head: git('rev-parse', '--short', 'HEAD'),
    localOriginMain: git('for-each-ref', '--format=%(objectname:short)', 'refs/remotes/origin/main') || null,
    dirty: Boolean(git('status', '--porcelain')),
    next: row ? {
      topic,
      action,
      reports: [...evidence.matchAll(/\]\((docs\/[^)]+)\)/gu)].map(match => match[1]),
    } : null,
  };
  console.log(JSON.stringify(status));
} catch (error) {
  console.error('Unable to summarize project status:', error.message);
  process.exitCode = 1;
}
