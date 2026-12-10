const assert = require('node:assert/strict');
const { join } = require('node:path');
const { test } = require('node:test');
const { harness } = require('./component-harness.cjs');

function fixture() {
  const players = [];
  const speech = [];
  const api = harness(join(__dirname, '../src/lib/audio.ts'), {
    'expo-audio': {
      createAudioPlayer({ uri }) {
        const player = {
          uri,
          addListener(event, callback) {
            assert.equal(event, 'playbackStatusUpdate');
            this.status = callback;
            return { remove: () => { this.unsubscribed = true; } };
          },
          setPlaybackRate(rate) { this.rate = rate; },
          play() { this.playing = true; },
          remove() { this.released = true; },
        };
        players.push(player);
        return player;
      },
    },
    'expo-speech': {
      stop() {},
      speak(text, options) { speech.push({ text, options }); },
    },
    './config': { config: { apiBaseUrl: 'https://app.example/' } },
  }).exports;
  return { api, players, speech };
}

const options = { mediaPath: '/static/dialogue.mp3', fallbackText: 'Hola', language: 'es-ES' };

test('native audio resolves relative media and releases playback on completion', () => {
  const { api, players, speech } = fixture();
  let done = 0;
  assert.equal(api.playAudioOrSpeech({ ...options, onDone: () => { done++; } }), 'piper');
  assert.equal(players[0].uri, 'https://app.example/static/dialogue.mp3');
  assert.equal(players[0].rate, 1);
  assert.equal(players[0].playing, true);
  players[0].status({ didJustFinish: true });
  assert.equal(done, 1);
  assert.equal(players[0].released, true);
  assert.equal(players[0].unsubscribed, true);
  assert.equal(speech.length, 0);
});

test('native network failure falls back once and a stale callback cannot interrupt the next clip', () => {
  const { api, players, speech } = fixture();
  let done = 0;
  api.playAudioOrSpeech({ ...options, speechRate: 0.8, onDone: () => { done++; } });
  players[0].status({ error: 'network' });
  players[0].status({ error: 'network' });
  assert.equal(players[0].released, true);
  assert.equal(speech.length, 1);
  assert.equal(speech[0].options.rate, 0.8);
  assert.equal(players[0].rate, 1);
  api.playAudioOrSpeech({ ...options, mediaPath: 'https://cdn.example/next.mp3' });
  speech[0].options.onStopped();
  assert.equal(done, 0);
  assert.equal(players[1].uri, 'https://cdn.example/next.mp3');
  assert.equal(Boolean(players[1].released), false);
  api.stopPlayback();
  assert.equal(players[1].released, true);
});
