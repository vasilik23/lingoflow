import { t } from './locale';
import { createAudioPlayer, type AudioPlayer } from 'expo-audio';
import * as Speech from 'expo-speech';
import { config } from './config';

type Playback = { release?: () => void };
let activePlayback: Playback | null = null;

function resolveMediaUri(path: string): string {
  if (/^https?:\/\//i.test(path)) return path;
  const base = config.apiBaseUrl.replace(/\/+$/, '');
  const normalized = path.startsWith('/') ? path : `/${path}`;
  return `${base}${normalized}`;
}

export function stopPlayback(): void {
  const previous = activePlayback;
  activePlayback = null;
  previous?.release?.();
  void Speech.stop();
}

export function playAudioOrSpeech(options: {
  mediaPath?: string | null;
  fallbackText: string;
  language: string;
  rate?: number;
  speechRate?: number;
  onStart?: () => void;
  onDone?: () => void;
  onError?: (message: string) => void;
}): 'piper' | 'tts' {
  stopPlayback();
  const playback: Playback = {};
  activePlayback = playback;
  const rate = options.rate ?? 1;
  const finish = () => {
    if (activePlayback !== playback) return;
    activePlayback = null;
    playback.release?.();
    options.onDone?.();
  };
  const speak = () => {
    Speech.speak(options.fallbackText, {
      language: options.language,
      rate: options.speechRate ?? rate,
      onDone: finish,
      onStopped: finish,
      onError: () => {
        if (activePlayback !== playback) return;
        finish();
        options.onError?.(t("Системный голос недоступен на этом устройстве."));
      },
    });
  };

  options.onStart?.();
  if (options.mediaPath) {
    try {
      const player: AudioPlayer = createAudioPlayer({ uri: resolveMediaUri(options.mediaPath) });
      let subscription: { remove: () => void } | undefined;
      playback.release = () => {
        playback.release = undefined;
        subscription?.remove();
        player.remove();
      };
      subscription = player.addListener('playbackStatusUpdate', (status) => {
        if (activePlayback !== playback || !playback.release) return;
        if (status.error) {
          playback.release();
          speak();
        } else if (status.didJustFinish) {
          finish();
        }
      });
      player.setPlaybackRate(rate);
      player.play();
      return 'piper';
    } catch {
      playback.release?.();
    }
  }
  speak();
  return 'tts';
}
