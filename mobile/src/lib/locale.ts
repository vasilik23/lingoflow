import { messages } from './messages';

export type UiLanguage = 'ru' | 'en' | 'pl';

export function uiLanguage(locale = Intl.DateTimeFormat().resolvedOptions().locale): UiLanguage {
  const code = locale?.toLowerCase().split(/[-_]/)[0];
  return code === 'pl' ? 'pl' : code === 'ru' ? 'ru' : 'en';
}

export function t(source: string): string {
  const language = uiLanguage();
  const pair = messages[source];
  return language === 'ru' || !pair ? source : pair[language === 'en' ? 0 : 1];
}

export function format(source: string, ...args: (number | string)[]): string {
  return t(source).replace(/\{(\d+)\}/g, (placeholder, index) => String(args[Number(index)] ?? placeholder));
}
