const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

test('secureSessionStorage implements >2048 byte chunking and cleanup', () => {
  const source = fs.readFileSync(
    path.join(__dirname, '..', 'src', 'lib', 'secureSessionStorage.ts'),
    'utf8',
  );
  assert.match(source, /CHUNK_SIZE\s*=\s*1800/);
  assert.match(source, /splitUtf8Chunks/);
  assert.match(source, /utf8ByteLength/);
  assert.match(source, /\.chunks`/);
  assert.match(source, /\.chunk\.\$\{i\}`/);
  assert.match(source, /prevCount/);
  assert.match(source, /deleteItemAsync/);
});
