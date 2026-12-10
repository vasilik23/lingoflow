const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const test = require('node:test');

const source = readFileSync(join(__dirname, 'learning/static/polskiflow/pwa-audio-worker.js'), 'utf8');
const clip = 'https://audio.example/polskiflow/audio/es/demo.mp3?shell=build-1';

function worker() {
  const handlers = {};
  const data = new Map();
  const network = [];
  const cache = {
    match: key => data.get(key)?.clone(),
    put: (key, value) => data.set(key, value),
    keys: () => [...data.keys()],
    delete: key => data.delete(key),
  };
  vm.runInNewContext(source, {
    PUBLIC_AUDIO_PREFIXES: ['https://app.example/static/polskiflow/audio/', 'https://audio.example/polskiflow/audio/'],
    self: {location: {origin: 'https://app.example'}, addEventListener: (kind, fn) => { handlers[kind] = fn; }},
    caches: {open: () => cache},
    fetch: async (target, options) => {
      network.push({target, options});
      if (target.url) throw new Error('offline');
      const sensitive = target.endsWith('private.mp3');
      return new Response('123456', {headers: {
        'Content-Type': 'audio/mpeg', 'Content-Length': '6',
        'Cache-Control': sensitive ? 'private, no-store' : 'public, immutable',
      }});
    },
    Response, Headers, URL,
  });
  return {
    network,
    prefetch(urls) {
      let pending;
      handlers.message({
        data: {type: 'lingoflow-prefetch-audio', urls}, waitUntil: promise => { pending = promise; },
      });
      return pending;
    },
    audio(url, range, destination = 'audio') {
      let pending;
      handlers.fetch({
        request: {method: 'GET', destination, url, headers: new Headers(range ? {Range: range} : {})},
        respondWith: promise => { pending = promise; },
      });
      return pending;
    },
  };
}

test('prefetches public audio without credentials and serves offline byte ranges', async () => {
  const cache = worker();
  await cache.prefetch([clip, clip]);
  assert.equal(cache.network.length, 1);
  assert.equal(cache.network[0].options.credentials, 'omit');
  assert.equal(cache.network[0].options.mode, 'cors');
  const range = await cache.audio(clip, 'bytes=1-3');
  assert.equal(range.status, 206);
  assert.equal(range.headers.get('Content-Range'), 'bytes 1-3/6');
  assert.equal(await range.text(), '234');
  assert.equal(await (await cache.audio(clip, 'bytes=-2')).text(), '56');
  assert.equal((await cache.audio(clip, 'bytes=6-')).status, 416);
  assert.equal(await (await cache.audio(clip)).text(), '123456');
  assert.equal(cache.network.length, 1);
});

test('rejects private, signed, unrelated and non-audio requests', async () => {
  const cache = worker();
  const privateClip = 'https://audio.example/polskiflow/audio/private.mp3';
  await cache.prefetch([clip + '&token=private', 'https://elsewhere.example/polskiflow/audio/track.mp3',
    'https://app.example/api/recording.mp3', privateClip]);
  assert.equal(cache.network.length, 1);
  assert.equal(cache.network[0].target, privateClip);
  assert.equal(cache.audio(clip, null, 'document'), undefined);
  assert.equal(cache.audio('https://app.example/api/recording.mp3'), undefined);
  await assert.rejects(cache.audio(privateClip), /offline/);
});
