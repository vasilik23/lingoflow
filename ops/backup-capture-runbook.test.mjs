import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, readFileSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';

const guide = readFileSync(new URL('../docs/backup-restore-drill.md', import.meta.url), 'utf8');
const capture = guide.match(/<!-- capture-shell-start -->\n```sh\n([\s\S]+?)\n```\n<!-- capture-shell-end -->/)?.[1];
assert.ok(capture, 'documented capture block must be available to test');

// These functions stand in for every service-capable command. No real credentials or database.
const stubs = `
supabase() {
  test "$#" -ge 5 || return 99
  test "$1 $2 $3 $4" = "db dump --linked --file" || return 99
  target="\${5##*/}"
  printf 'dump %s\n' "$target"
  if test "$target" = "$FAIL_ON"; then return 42; fi
  printf 'synthetic fixture only\n' > "$5"
}
node() {
  test "$1" = ops/backup-drill.mjs && test "$3" = "$LINGOFLOW_CAPTURE_DIR" || return 98
  printf 'node %s\n' "$2"
}
`;

function fixture(run) {
  const temp = mkdtempSync(join(tmpdir(), 'lf-capture-doc-'));
  const checkout = join(temp, 'repo');
  const volume = join(temp, 'volume');
  mkdirSync(checkout);
  mkdirSync(volume);
  try {
    run({ checkout, volume, shell: (directory, failOn = '') => spawnSync(
      'sh', ['-c', stubs + capture], {
        cwd: checkout, encoding: 'utf8',
        env: { PATH: process.env.PATH, FAIL_ON: failOn, LINGOFLOW_CAPTURE_DIR: directory },
      },
    ) });
  } finally {
    rmSync(temp, { recursive: true, force: true });
  }
}

test('documented capture stops before later dumps and sealing after a failed dump', () => fixture(({ volume, shell }) => {
  const result = shell(join(volume, 'failed'), 'schema.sql');
  assert.equal(result.status, 42, result.stderr);
  assert.equal(result.stdout, 'dump roles.sql\ndump schema.sql\n');
}));

test('documented capture rejects missing, relative, in-repo or reused paths before any dump', () => fixture(({ checkout, volume, shell }) => {
  for (const dir of ['', 'relative', join(checkout, 'bad'), volume]) {
    const result = shell(dir);
    assert.notEqual(result.status, 0, dir);
    assert.equal(result.stdout, '', dir);
  }
}));

test('documented capture attempts all dumps and checksum steps in order at private modes', () => fixture(({ volume, shell }) => {
  const directory = join(volume, 'new capture');
  const result = shell(directory);
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stdout, 'dump roles.sql\ndump schema.sql\ndump data.sql\nnode seal\nnode verify\n');
  assert.equal(statSync(directory).mode & 0o777, 0o700);
  for (const name of ['roles.sql', 'schema.sql', 'data.sql']) {
    assert.equal(statSync(join(directory, name)).mode & 0o777, 0o600);
  }
}));
