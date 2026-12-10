import { t, uiLanguage } from './locale';
import { config } from './config';

type BaseScenario = { id: string; level: string; mode: string; title: string; situation: string };
export type ChoiceScenario = BaseScenario & { kind: 'choice'; prompt: string; options: { id: string; text: string }[] };
export type SequenceScenario = BaseScenario & { kind: 'sequence'; prompt: string; blocks: { id: string; text: string }[] };
export type FreeScenario = BaseScenario & { kind: 'free_production'; task: string; checklist: string[]; submission: 'local_only' };
export type InteractionScenario = ChoiceScenario | SequenceScenario | FreeScenario;
export type InteractionAnswer = { scenario_id: string; kind: 'choice' | 'sequence'; correct: boolean; correct_option_id?: string; correct_order?: string[]; explanation: string };

async function request<T>(path: string, accessToken: string, body?: object): Promise<T> {
  const controller = new AbortController(); const timeout = setTimeout(() => controller.abort(), 12_000);
  try {
    const response = await fetch(`${config.apiBaseUrl}${path}`, { method: body ? 'POST' : 'GET', headers: { Accept: 'application/json', 'Accept-Language': uiLanguage(), Authorization: `Bearer ${accessToken}`, ...(body ? { 'Content-Type': 'application/json' } : {}) }, body: body ? JSON.stringify(body) : undefined, signal: controller.signal });
    if (!response.ok) {
      if (response.status === 401) throw new Error(t("Сессия истекла. Войдите снова."));
      if (response.status === 429) throw new Error(t("Слишком много проверок. Попробуйте позже."));
      throw new Error(t("Не удалось выполнить запрос."));
    }
    const payload = await response.json() as { data?: T };
    if (!payload.data) throw new Error(t("Сервер вернул неполный ответ."));
    return payload.data;
  } catch (error) {
    if (error instanceof Error && error.name === 'AbortError') throw new Error(t("Сервер не ответил вовремя."));
    throw error;
  } finally { clearTimeout(timeout); }
}

export async function loadInteraction(accessToken: string): Promise<InteractionScenario[]> {
  const data = await request<{ scenarios: InteractionScenario[] }>('/api/v1/interaction/', accessToken);
  return data.scenarios;
}

type DialogueCourse = 'pl' | 'es';
export type DialogueSnapshot = {
  activity: { course_id: DialogueCourse; activity_id: string };
  status: 'continue' | 'success' | 'miss';
  turn: { line: string; choices: { id: string; text: string }[] } | null;
  explanation: string;
  completion_saved: boolean;
  correct_option_id?: string;
};

export async function courseDialogue(course: DialogueCourse, activityId: string, accessToken: string, choices?: string[]) {
  const data = await request<DialogueSnapshot>(
    `/api/v1/courses/${course}/activities/${encodeURIComponent(activityId)}/dialogue/`, accessToken, choices ? { choices } : undefined,
  );
  if (data.activity?.course_id !== course || data.activity?.activity_id !== activityId
      || !['continue', 'success', 'miss'].includes(data.status) || typeof data.explanation !== 'string'
      || (data.status === 'continue' && (!data.turn || !data.turn.choices?.length))
      || (course === 'es' && (!data.turn || data.completion_saved !== (data.status === 'success')))) {
    throw new Error(t("Сервер вернул неполный ответ."));
  }
  return data;
}

export async function checkInteraction(scenarioId: string, answer: { option_id: string } | { block_ids: string[] }, accessToken: string): Promise<InteractionAnswer> {
  if ('option_id' in answer) {
    const result = await courseDialogue('pl', scenarioId, accessToken, [answer.option_id]);
    if (result.status === 'continue') throw new Error(t("Сервер вернул неполный ответ."));
    return { scenario_id: scenarioId, kind: 'choice', correct: result.status === 'success', correct_option_id: result.correct_option_id, explanation: result.explanation };
  }
  return request<InteractionAnswer>(`/api/v1/interaction/${encodeURIComponent(scenarioId)}/answer/`, accessToken, answer);
}
