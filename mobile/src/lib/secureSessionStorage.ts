import * as SecureStore from 'expo-secure-store';

const CHUNK_BYTE_LIMIT = 1800;
const options: SecureStore.SecureStoreOptions = {
  keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
};

function baseKey(key: string): string {
  return `polskiflow.${key}`;
}

function utf8ByteLength(char: string): number {
  const code = char.codePointAt(0) ?? 0;
  if (code <= 0x7f) return 1;
  if (code <= 0x7ff) return 2;
  if (code <= 0xffff) return 3;
  return 4;
}

function splitUtf8Chunks(value: string, maxBytes: number): string[] {
  const chunks: string[] = [];
  let current = '';
  let currentBytes = 0;
  for (const ch of value) {
    const chBytes = utf8ByteLength(ch);
    if (currentBytes + chBytes > maxBytes && current.length > 0) {
      chunks.push(current);
      current = ch;
      currentBytes = chBytes;
    } else {
      current += ch;
      currentBytes += chBytes;
    }
  }
  if (current.length > 0 || chunks.length === 0) {
    chunks.push(current);
  }
  return chunks;
}

export const secureSessionStorage = {
  async getItem(key: string): Promise<string | null> {
    const prefix = baseKey(key);
    const countRaw = await SecureStore.getItemAsync(`${prefix}.chunks`, options);
    if (!countRaw) {
      return SecureStore.getItemAsync(prefix, options);
    }
    const count = Number.parseInt(countRaw, 10);
    if (!Number.isFinite(count) || count <= 0) {
      return null;
    }
    const parts: string[] = [];
    for (let i = 0; i < count; i += 1) {
      const part = await SecureStore.getItemAsync(`${prefix}.chunk.${i}`, options);
      if (part === null) return null;
      parts.push(part);
    }
    return parts.join('');
  },

  async setItem(key: string, value: string): Promise<void> {
    const prefix = baseKey(key);
    const prevCountRaw = await SecureStore.getItemAsync(`${prefix}.chunks`, options);
    const prevCount = prevCountRaw ? Number.parseInt(prevCountRaw, 10) : 0;
    const chunks = splitUtf8Chunks(value, CHUNK_BYTE_LIMIT);
    if (chunks.length === 1) {
      await SecureStore.setItemAsync(prefix, chunks[0], options);
      if (prevCountRaw) {
        await SecureStore.deleteItemAsync(`${prefix}.chunks`, options);
        if (Number.isFinite(prevCount) && prevCount > 0) {
          for (let i = 0; i < prevCount; i += 1) {
            await SecureStore.deleteItemAsync(`${prefix}.chunk.${i}`, options);
          }
        }
      }
      return;
    }
    for (let i = 0; i < chunks.length; i += 1) {
      await SecureStore.setItemAsync(`${prefix}.chunk.${i}`, chunks[i], options);
    }
    await SecureStore.setItemAsync(`${prefix}.chunks`, String(chunks.length), options);
    await SecureStore.deleteItemAsync(prefix, options);
    if (Number.isFinite(prevCount) && prevCount > chunks.length) {
      for (let i = chunks.length; i < prevCount; i += 1) {
        await SecureStore.deleteItemAsync(`${prefix}.chunk.${i}`, options);
      }
    }
  },

  async removeItem(key: string): Promise<void> {
    const prefix = baseKey(key);
    const countRaw = await SecureStore.getItemAsync(`${prefix}.chunks`, options);
    if (countRaw) {
      const count = Number.parseInt(countRaw, 10);
      if (Number.isFinite(count) && count > 0) {
        for (let i = 0; i < count; i += 1) {
          await SecureStore.deleteItemAsync(`${prefix}.chunk.${i}`, options);
        }
      }
      await SecureStore.deleteItemAsync(`${prefix}.chunks`, options);
    }
    await SecureStore.deleteItemAsync(prefix, options);
  },
};
