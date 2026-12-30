import * as SecureStore from 'expo-secure-store';

const CHUNK_SIZE = 1800;
const options: SecureStore.SecureStoreOptions = {
  keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
};

function baseKey(key: string): string {
  return `polskiflow.${key}`;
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
    await secureSessionStorage.removeItem(key);
    if (value.length <= CHUNK_SIZE) {
      await SecureStore.setItemAsync(prefix, value, options);
      return;
    }
    const count = Math.ceil(value.length / CHUNK_SIZE);
    for (let i = 0; i < count; i += 1) {
      const slice = value.slice(i * CHUNK_SIZE, (i + 1) * CHUNK_SIZE);
      await SecureStore.setItemAsync(`${prefix}.chunk.${i}`, slice, options);
    }
    await SecureStore.setItemAsync(`${prefix}.chunks`, String(count), options);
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
