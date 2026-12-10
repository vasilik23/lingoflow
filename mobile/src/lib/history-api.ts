import { t, uiLanguage } from './locale';
import { config } from './config';
import type { ReviewCourse } from './api';

export type HistoryPeriod = '7' | '30' | '90' | 'all';
export type HistoryKind = 'lesson' | 'reading' | 'phrase_builder' | 'listening_gap' | 'roleplay';
export type HistoryCompletion = {
  activity_id: string;
  title: string;
  completed_on: string;
  kind: HistoryKind;
  level: string | null;
  score: { total: number; known: number } | null;
};

export type HistoryPage = {
  course_id: ReviewCourse;
  period: HistoryPeriod;
  page: number;
  page_size: number;
  has_previous: boolean;
  has_next: boolean;
  completions: HistoryCompletion[];
};

export async function loadLearningHistory(
  accessToken: string, period: HistoryPeriod = '30', page = 1, course: 'active' | ReviewCourse = 'active',
): Promise<HistoryPage> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 12_000);
  try {
    const query = new URLSearchParams({ period, page: String(page) });
    const response = await fetch(`${config.apiBaseUrl}/api/v1/courses/${course}/history/?${query}`, {
      headers: { Accept: 'application/json', 'Accept-Language': uiLanguage(), Authorization: `Bearer ${accessToken}` },
      signal: controller.signal,
    });
    if (!response.ok) {
      throw new Error(response.status === 401 ? t("Сессия истекла. Войдите снова.") : t("Не удалось загрузить историю."));
    }
    const { data } = (await response.json()) as { data?: HistoryPage };
    if (!data || !['pl', 'es'].includes(data.course_id) || (course !== 'active' && data.course_id !== course)
        || data.period !== period || data.page !== page || !Array.isArray(data.completions)) {
      throw new Error(t("Сервер вернул неполный ответ."));
    }
    return data;
  } finally {
    clearTimeout(timeout);
  }
}
