/* Public audio only. The shell's authenticated navigations remain network-only. */
const AUDIO_CACHE = 'polskiflow-audio-v1';
const AUDIO_LIMIT = 24;
const AUDIO_MAX_BYTES = 3 * 1024 * 1024;
const audioWrites = new Map();

function publicAudioUrl(value) {
  if (typeof value !== 'string') return null;
  let url;
  try {
    url = new URL(value, self.location.origin);
  } catch {
    return null;
  }
  if (url.username || url.password || url.hash) return null;
  for (const [name, value] of url.searchParams) {
    if (!["v", "shell"].includes(name) || !/^[a-z0-9-]{1,48}$/i.test(value)) return null;
  }
  const prefix = PUBLIC_AUDIO_PREFIXES.find(item => url.href.startsWith(item));
  if (!prefix) return null;
  const file = url.href.slice(prefix.length).split('?', 1)[0];
  return /^(?:[a-z0-9_-]+\/)*[a-z0-9_.-]+\.(?:mp3|m4a|ogg|wav)$/i.test(file) ? url.href : null;
}

function cachePublicAudio(url) {
  const running = audioWrites.get(url);
  if (running) return running;
  if (audioWrites.size >= 4) return Promise.resolve();
  const work = (async () => {
    const cache = await caches.open(AUDIO_CACHE);
    if (await cache.match(url)) return;
    const response = await fetch(url, { credentials: 'omit', mode: 'cors', redirect: 'error' });
    if (response.status !== 200 || !/^audio\//i.test(response.headers.get('Content-Type') || '')) return;
    const size = Number(response.headers.get('Content-Length'));
    if (!Number.isSafeInteger(size) || size <= 0 || size > AUDIO_MAX_BYTES) return;
    if (/\b(?:private|no-store)\b/i.test(response.headers.get('Cache-Control') || '')) return;
    const audio = await response.arrayBuffer();
    if (audio.byteLength !== size) return;
    await cache.put(url, new Response(audio, { headers: {
      'Content-Type': response.headers.get('Content-Type'), 'Content-Length': String(size),
      'Accept-Ranges': 'bytes',
    } }));
    const keys = await cache.keys();
    for (const key of keys.slice(0, Math.max(0, keys.length - AUDIO_LIMIT))) await cache.delete(key);
  })().catch(() => {}).finally(() => audioWrites.delete(url));
  audioWrites.set(url, work);
  return work;
}

async function cachedPublicAudio(request, url) {
  let cached;
  try {
    cached = await (await caches.open(AUDIO_CACHE)).match(url);
  } catch {
    return fetch(request);
  }
  if (!cached) return fetch(request);
  const range = request.headers.get('Range');
  if (!range) return cached;
  const parsed = /^bytes=(\d*)-(\d*)$/i.exec(range);
  if (!parsed || (!parsed[1] && !parsed[2])) return fetch(request);

  const buffer = await cached.arrayBuffer();
  const size = buffer.byteLength;
  const start = parsed[1] ? Number(parsed[1]) : Math.max(0, size - Number(parsed[2]));
  const end = parsed[1] && parsed[2] ? Math.min(Number(parsed[2]), size - 1) : size - 1;
  if (start >= size || start > end) {
    return new Response(null, { status: 416, headers: { 'Content-Range': `bytes */${size}` } });
  }
  const headers = new Headers(cached.headers);
  headers.set('Content-Range', `bytes ${start}-${end}/${size}`);
  headers.set('Content-Length', String(end - start + 1));
  return new Response(buffer.slice(start, end + 1), { status: 206, headers });
}

self.addEventListener('message', event => {
  if (event.data?.type !== 'lingoflow-prefetch-audio' || !Array.isArray(event.data.urls)) return;
  const urls = new Set(event.data.urls.slice(0, 4).map(publicAudioUrl).filter(Boolean));
  event.waitUntil(Promise.all([...urls].map(cachePublicAudio)));
});

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET' || request.destination !== 'audio') return;
  const url = publicAudioUrl(request.url);
  if (url) event.respondWith(cachedPublicAudio(request, url));
});
