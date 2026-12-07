import * as Speech from 'expo-speech';
import { config } from './config';

type AudioPlayerLike = {
  play: () => void;
  pause?: () => void;
  remove?: () => void;
  playbackRate?: number;
};

type ExpoAudioModule = {
  createAudioPlayer?: (source: { uri: string } | string) => AudioPlayerLike;
};

let activePlayer: AudioPlayerLike | null = null;

function resolveMediaUri(path: string): string {
  if (/^https?:\/\//i.test(path)) return path;
  const base = config.apiBaseUrl.replace(/\/+$/, '');
  const normalized = path.startsWith('/') ? path : `/${path}`;
  return `${base}${normalized}`;
}

function loadExpoAudio(): ExpoAudioModule | null {
  try {
    // Dynamic require so builds without expo-audio still fall back cleanly to expo-speech.
    // eslint-disable-next-line @typescript-eslint/no-implied-eval
    const req = Function('return typeof require === "function" ? require : null')() as ((name: string) => unknown) | null;
    if (!req) return null;
    const mod = req('expo-audio') as ExpoAudioModule | null;
    return mod && typeof mod.createAudioPlayer === 'function' ? mod : null;
  } catch {
    return null;
  }
}

export function stopPlayback(): void {
  if (activePlayer) {
    try {
      activePlayer.pause?.();
      activePlayer.remove?.();
    } catch {
      // Ignore cleanup errors on already-released players.
    }
    activePlayer = null;
  }
  void Speech.stop();
}

export function playAudioOrSpeech(options: {
  mediaPath?: string | null;
  fallbackText: string;
  language: string;
  rate?: number;
  onStart?: () => void;
  onDone?: () => void;
  onError?: (message: string) => void;
}): 'piper' | 'tts' {
  stopPlayback();
  const rate = options.rate ?? 1;
  if (options.mediaPath) {
    const expoAudio = loadExpoAudio();
    if (expoAudio?.createAudioPlayer) {
      try {
        const player = expoAudio.createAudioPlayer({ uri: resolveMediaUri(options.mediaPath) });
        if (typeof rate === 'number' && Number.isFinite(rate)) {
          player.playbackRate = rate;
        }
        activePlayer = player;
        options.onStart?.();
        player.play();
        return 'piper';
      } catch {
        stopPlayback();
      }
    }
  }
  options.onStart?.();
  Speech.speak(options.fallbackText, {
    language: options.language,
    rate,
    onDone: () => options.onDone?.(),
    onStopped: () => options.onDone?.(),
    onError: () => {
      options.onDone?.();
      options.onError?.('Системный голос недоступен на этом устройстве.');
    },
  });
  return 'tts';
}
