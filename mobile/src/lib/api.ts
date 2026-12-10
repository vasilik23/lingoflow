import { t } from './locale';
import { config } from './config';
import { uiLanguage } from './locale';
import type { LessonResultPayload } from './lesson-result';

export type CourseLessonRef = { course_id: 'pl' | 'es'; activity_id: string };
export type NextCourseMaterial = CourseLessonRef & {
  title: string;
  repeat: boolean;
} & ({ kind: 'lesson' | 'reading' } | { kind: 'drill'; lesson_id: string; variant: SpanishInteractive['kind'] });

export async function loadLessonContinuation(course: 'pl' | 'es', lessonId: string, accessToken: string): Promise<NextCourseMaterial | null> {
  const snapshot = await apiRequest<{ activity: CourseLessonRef; status: string; next: NextCourseMaterial | null }>(
    `/api/v1/courses/${course}/activities/${encodeURIComponent(lessonId)}/continuation/`, accessToken,
  );
  const target = snapshot?.next;
  if (snapshot?.status !== 'completed' || snapshot.activity?.course_id !== course || snapshot.activity.activity_id !== lessonId
      || target?.course_id !== course || !target.activity_id || typeof target.title !== 'string'
      || (target.activity_id === lessonId && !(target.kind === 'lesson' && target.repeat === true))) return null;
  if (target.kind === 'lesson' || target.kind === 'reading') return target;
  if (target.kind === 'drill' && course === 'es' && target.lesson_id === lessonId
      && ['phrase_builder', 'listening_gap', 'roleplay'].includes(target.variant)) return target;
  return null;
}

export type TodayTask = { id: string; kind?: string; title: string; description: string; minutes: number; emoji: string; completed: boolean; plan_type: string; reinforcement_reason: string | null; activity?: CourseLessonRef };
export type LessonStep = { position: number; type: 'flashcard' | 'choice' | 'sentence_builder'; polish?: string; translation?: string; example?: string; prompt?: string; options?: string[]; tokens?: string[] };
export type TheorySection = [string, string] | { title?: string; heading?: string; body?: string; text?: string } | string;
export type LessonTheory = { title: string; sections: TheorySection[] };
export type NativeLesson = { lesson: { id: string; kind: string; title: string; description?: string }; theory: LessonTheory | null; steps: LessonStep[]; step_count: number };
export type AnswerResult = { correct: boolean; correct_index?: number; correct_sentence?: string; explanation: string };
export type BootstrapData = {
  course_id?: 'pl';
  profile: {
    display_name: string;
    level: string;
    daily_goal_lessons: number;
    daily_goal_minutes: number;
    study_language?: string;
    available_study_languages?: string[];
    polish_exam_goal?: boolean;
  };
  progress: { streak_days: number; active_days: number; completed_lesson_count: number };
  today: { estimated_minutes?: number; completed_estimated_minutes?: number; date: string; completed_count: number; task_count: number; progress_percent: number; tasks: TodayTask[]; resume: { lesson_id: string; title: string; kind: string; step: number; activity?: CourseLessonRef } | null };
};
export type LessonDraft = { lesson_id: string; lesson_kind: string; step_index: number; score: number };
export type LearnerProfile = {
  display_name: string;
  level: string;
  daily_goal_lessons: number;
  daily_goal_minutes: number;
  study_language?: string;
  available_study_languages?: string[];
  polish_exam_goal?: boolean;
  package_courses?: PackageCourseOption[];
};
export type ReminderPreferences = { daily_reminder_enabled: boolean; reminder_time: string; timezone: string };
export type Achievement = {
  id: string;
  icon: string;
  title: string;
  description: string;
  current: number;
  target: number;
  progress_percent: number;
  unlocked: boolean;
};
export type AchievementsData = { unlocked_count: number; achievement_count: number; achievements: Achievement[] };

export type PackageActivity = { course_id: string; activity_id: string };
export type PackageLaunch = PackageActivity & { kind: 'package' };
export type PackageCourseOption = { course_id: string; title: string; level: string };
export type PackageBootstrap = {
  course_kind: 'package';
  course_id: string;
  profile: { study_language: string; level: string; course_title: string };
  progress: { completed_lesson_count: number };
  today: { course_id: string; level: string; date: string; tasks: {
    id: string; title: string; description: string; activity: PackageActivity;
  }[] };
};
export type ActiveBootstrapData = BootstrapData | PackageBootstrap | {
  course_id: 'es';
  profile: { study_language: 'es'; level: string };
  progress: { completed_lesson_count: number; streak_days?: number; streak_freeze_used?: boolean };
  today: { course_id: 'es'; due_review_count?: number; tasks: { id: string; title: string; description: string; activity: CourseLessonRef }[] };
};

const courseId = /^(?!(?:pl|es)(?:-|$))[a-z]{2,3}(?:-[a-z0-9]{2,8}){0,2}$/;
const activityId = /^[a-z0-9][a-z0-9-]{0,63}$/;
export function isPackageBootstrap(data: ActiveBootstrapData | null): data is PackageBootstrap {
  return !!data && 'course_kind' in data && data.course_kind === 'package';
}
function samePackageActivity(ref: PackageActivity, value?: PackageActivity): boolean {
  return value?.course_id === ref.course_id && value.activity_id === ref.activity_id;
}
export async function loadBootstrap(accessToken: string): Promise<ActiveBootstrapData> {
  const data = await apiRequest<ActiveBootstrapData>('/api/v1/me/bootstrap/?course=active', accessToken);
  if (isPackageBootstrap(data)) {
    if (!isPackageCourse(data.course_id) || data.profile?.study_language !== data.course_id
        || typeof data.profile.course_title !== 'string' || typeof data.profile.level !== 'string'
        || data.today?.course_id !== data.course_id || data.today.level !== data.profile.level
        || !Number.isInteger(data.progress?.completed_lesson_count) || data.progress.completed_lesson_count < 0
        || !Array.isArray(data.today.tasks) || data.today.tasks.some(task => !task || typeof task.id !== 'string' || !activityId.test(task.id)
            || typeof task.title !== 'string' || typeof task.description !== 'string'
            || !samePackageActivity({ course_id: data.course_id, activity_id: task.id }, task.activity))) {
      throw new Error(t("Не удалось загрузить план."));
    }
    return data;
  }
  // An older server ignores the query and can return Polish data under an ES preference.
  if (!data?.profile || !Array.isArray(data.today?.tasks)
      || (data.course_id !== undefined && data.course_id !== 'pl' && data.course_id !== 'es')
      || (data.course_id === 'es' && data.today.course_id !== 'es')
      || (!data.course_id && !!data.profile.study_language && data.profile.study_language !== 'pl')) {
    throw new Error(t("Не удалось загрузить план."));
  }
  return data;
}

export function isPackageCourse(code: unknown): code is string {
  return typeof code === 'string' && courseId.test(code);
}
export function packageCourseOptions(profile: LearnerProfile): PackageCourseOption[] {
  return Array.isArray(profile.package_courses) ? profile.package_courses.filter((item) =>
    item && isPackageCourse(item.course_id) && typeof item.title === 'string' && typeof item.level === 'string'
      && profile.available_study_languages?.includes(item.course_id)) : [];
}
export async function updateStudyCourse(course: string, accessToken: string): Promise<LearnerProfile> {
  const result = await apiRequest<{ profile: LearnerProfile }>('/api/v1/me/profile/', accessToken, { study_language: course }, 'PATCH');
  if (result?.profile?.study_language !== course) throw new Error(t("Сервер вернул неполный ответ."));
  return result.profile;
}

export type PackageLesson = {
  activity: PackageActivity; title: string; level: string; completed: boolean;
  question: { prompt: string; options: string[] };
};
export type PackageAnswer = {
  activity: PackageActivity; correct: boolean; correct_index: number; explanation: string; completion_saved: boolean;
};
export type PackageNext = PackageActivity & { title: string };
function packagePath(ref: PackageActivity) {
  if (!isPackageCourse(ref.course_id) || !activityId.test(ref.activity_id)) throw new Error(t("Не удалось выполнить запрос."));
  return `/api/v1/courses/${encodeURIComponent(ref.course_id)}/activities/${encodeURIComponent(ref.activity_id)}/`;
}
const packageResponseError = () => new Error(t("Сервер вернул неполный ответ."));
export async function loadPackageLesson(ref: PackageActivity, accessToken: string): Promise<PackageLesson> {
  const lesson = await apiRequest<PackageLesson>(packagePath(ref), accessToken);
  if (!samePackageActivity(ref, lesson?.activity) || typeof lesson.title !== 'string' || typeof lesson.level !== 'string'
      || typeof lesson.completed !== 'boolean' || typeof lesson.question?.prompt !== 'string'
      || !Array.isArray(lesson.question.options) || lesson.question.options.length < 2
      || lesson.question.options.some(option => typeof option !== 'string')) throw packageResponseError();
  return lesson;
}
export async function answerPackageLesson(lesson: PackageLesson, selected: number, accessToken: string): Promise<PackageAnswer> {
  const result = await apiRequest<PackageAnswer>(`${packagePath(lesson.activity)}answer/`, accessToken, { position: 0, selected_index: selected }, 'POST');
  if (!samePackageActivity(lesson.activity, result?.activity) || typeof result.correct !== 'boolean'
      || result.completion_saved !== result.correct || typeof result.explanation !== 'string'
      || !Number.isInteger(result.correct_index) || result.correct_index < 0 || result.correct_index >= lesson.question.options.length
      || result.correct !== (selected === result.correct_index)) throw packageResponseError();
  return result;
}
export async function loadPackageNext(ref: PackageActivity, accessToken: string): Promise<PackageNext | null> {
  const result = await apiRequest<{ activity: PackageActivity; status: string; next: (PackageNext & { kind: string; repeat: boolean }) | null }>(
    `${packagePath(ref)}continuation/`, accessToken,
  );
  if (!samePackageActivity(ref, result?.activity) || result.status !== 'completed') throw packageResponseError();
  if (result.next === null) return null;
  if (result.next?.course_id !== ref.course_id || result.next.kind !== 'lesson'
      || !activityId.test(result.next.activity_id) || typeof result.next.title !== 'string') throw packageResponseError();
  return result.next.activity_id === ref.activity_id ? null : result.next;
}

export async function loadLearnerProfile(accessToken: string): Promise<LearnerProfile> {
  const result = await apiRequest<{ profile: LearnerProfile }>('/api/v1/me/profile/', accessToken);
  return result.profile;
}

export async function updateLearnerProfile(profile: LearnerProfile, accessToken: string): Promise<LearnerProfile> {
  const result = await apiRequest<{ profile: LearnerProfile }>('/api/v1/me/profile/', accessToken, { display_name: profile.display_name, level: profile.level, daily_goal_minutes: profile.daily_goal_minutes }, 'PATCH');
  return result.profile;
}

export async function loadReminderPreferences(accessToken: string): Promise<{ preferences: ReminderPreferences; delivery_active: boolean }> {
  return apiRequest('/api/v1/me/reminder-preferences/', accessToken);
}

export function updateReminderPreferences(preferences: Pick<ReminderPreferences, 'daily_reminder_enabled' | 'reminder_time'>, accessToken: string) {
  return apiRequest<{ preferences: ReminderPreferences; delivery_active: boolean }>('/api/v1/me/reminder-preferences/', accessToken, preferences, 'PATCH');
}

export function loadAchievements(accessToken: string): Promise<AchievementsData> {
  return apiRequest('/api/v1/me/achievements/', accessToken);
}

export function loadLesson(lessonId: string, accessToken: string): Promise<NativeLesson> {
  return apiRequest(`/api/v1/lessons/${encodeURIComponent(lessonId)}/`, accessToken);
}

export async function loadLatestDraft(accessToken: string): Promise<LessonDraft | null> {
  const result = await apiRequest<{ draft: LessonDraft | null }>('/api/v1/me/lesson-drafts/latest/', accessToken);
  return result.draft;
}

export function saveLessonDraft(lessonId: string, stepIndex: number, score: number, accessToken: string) {
  return apiRequest(`/api/v1/me/lesson-drafts/${encodeURIComponent(lessonId)}/`, accessToken, { step_index: stepIndex, score }, 'PUT');
}

export function deleteLessonDraft(lessonId: string, accessToken: string) {
  return apiRequest(`/api/v1/me/lesson-drafts/${encodeURIComponent(lessonId)}/`, accessToken, undefined, 'DELETE');
}

export type FeedbackCategory = 'content' | 'translation' | 'interface' | 'technical' | 'idea';
export function sendFeedback(category: FeedbackCategory, message: string, accessToken: string) {
  return apiRequest<{ created: boolean; status: string }>('/api/v1/me/feedback/', accessToken, { category, message, page_url: '/mobile/today/' }, 'POST');
}

export type Sm2Quality = 'again' | 'hard' | 'good' | 'easy';
export type Sm2Review = { id: string; word: string; translation: string; context: string; source_text_id: string; next_review_date: string | null; last_reviewed_at: string | null; due: boolean };
export async function loadSm2Reviews(accessToken: string): Promise<{ as_of: string; due_count: number; reviews: Sm2Review[] }> {
  const data = await apiRequest<{ as_of: string; due_count: number; reviews: Sm2Review[] }>('/api/v1/me/sm2/', accessToken);
  if (!Array.isArray(data.reviews) || data.reviews.some(item => !item ||
      !(item.last_reviewed_at === null || (typeof item.last_reviewed_at === 'string' && Number.isFinite(Date.parse(item.last_reviewed_at)))))) {
    throw new Error('Invalid review snapshot');
  }
  return data;
}
export async function gradeSm2Review(wordId: string, quality: Sm2Quality, accessToken: string, expectedReviewedAt: string | null) {
  if (!(expectedReviewedAt === null || (typeof expectedReviewedAt === 'string' && Number.isFinite(Date.parse(expectedReviewedAt))))) throw new Error('Missing review snapshot');
  const result = await apiRequest<{ word_id: string; quality: Sm2Quality; next_review_date: string }>(`/api/v1/me/sm2/${encodeURIComponent(wordId)}/review/`, accessToken, { quality, expected_reviewed_at: expectedReviewedAt }, 'POST');
  if (result.word_id !== wordId || result.quality !== quality || !/^\d{4}-\d{2}-\d{2}$/.test(result.next_review_date)) throw new Error('Invalid review acknowledgement');
  return result;
}

export type ReviewCourse = 'pl' | 'es';
export type CourseProgressSummary = {
  completed_lesson_count: number;
  completed_reading_count?: number;
  completed_drill_count?: number;
};
type CourseReviewBase = { id: string; prompt: string; answer: string; context: string };
export type CourseReviewCard = CourseReviewBase & (
  | { course_id: 'pl'; reviewed_at: string | null; due_on: string | null }
  | { course_id: 'es'; reviewed_on: string | null; due_on: string }
);
export type CourseProgressSnapshot = {
  course_id: ReviewCourse; progress: CourseProgressSummary; cards: CourseReviewCard[]; due_count: number;
};
const simpleDate = (value: unknown) => typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value);
export async function loadCourseProgress(accessToken: string, course: 'active' | ReviewCourse = 'active'): Promise<CourseProgressSnapshot> {
  const snapshot = await apiRequest<CourseProgressSnapshot>(`/api/v1/courses/${course}/progress/`, accessToken);
  if (!snapshot?.progress || !['pl', 'es'].includes(snapshot.course_id)
      || (course !== 'active' && course !== snapshot.course_id) || !Array.isArray(snapshot.cards)
      || snapshot.due_count !== snapshot.cards.length || !Number.isInteger(snapshot.progress.completed_lesson_count)
      || snapshot.cards.some((card) => !card?.id || typeof card.prompt !== 'string' || typeof card.answer !== 'string'
        || (snapshot.course_id === 'pl'
          ? !('reviewed_at' in card && (card.reviewed_at === null || (typeof card.reviewed_at === 'string' && Number.isFinite(Date.parse(card.reviewed_at)))))
          : !('reviewed_on' in card && simpleDate(card.due_on) && (card.reviewed_on === null || simpleDate(card.reviewed_on)))))) {
    throw new Error(t("Сервер вернул неполный ответ."));
  }
  return { ...snapshot, cards: snapshot.cards.map((card) => ({ ...card, course_id: snapshot.course_id } as CourseReviewCard)) };
}

export async function gradeCourseReview(card: CourseReviewCard, quality: Sm2Quality | 'recalled', accessToken: string) {
  if (card.course_id === 'pl') {
    if (quality === 'recalled') throw new Error('Invalid Polish review rating');
    return gradeSm2Review(card.id, quality, accessToken, card.reviewed_at);
  }
  if (quality !== 'hard' && quality !== 'recalled') throw new Error('Invalid Spanish review rating');
  const result = await apiRequest<{ activity: CourseLessonRef; reviewed_on: string; next_review_date: string }>(
    `/api/v1/courses/es/activities/${encodeURIComponent(card.id)}/review/`, accessToken,
    { rating: quality, expected_due_on: card.due_on, expected_reviewed_on: card.reviewed_on }, 'POST',
  );
  if (result?.activity?.course_id !== 'es' || result.activity.activity_id !== card.id
      || !simpleDate(result.reviewed_on) || !simpleDate(result.next_review_date)
      || result.next_review_date <= result.reviewed_on) throw new Error('Invalid Spanish review acknowledgement');
  return result;
}

export type ReadingSummary = { id: string; title: string; description: string; level: string; minutes: number; emoji: string; saved: boolean };
export type GlossaryEntry = { surface: string; lemma: string; translation: string; part_of_speech: string };
export type ReadingSelfCheck = { question: string; answer: string };
export type ReadingDetail = ReadingSummary & {
  paragraphs: string[];
  glossary: GlossaryEntry[];
  comprehension_lesson_id: string | null;
  comprehension_api_path: string | null;
  audio_url?: string | null;
  self_check?: ReadingSelfCheck[];
  translations?: { en?: { title?: string; description?: string } };
};
export type SpanishCourseReading = {
  id: string; title: string; title_es: string; description: string; level: string; minutes: number;
  paragraphs: string[]; glossary: { term: string; translation: string }[];
  questions: { id: string; prompt: string; options: string[] }[];
  audio: Partial<Record<'normal' | 'slow', string>>; completed: boolean;
};
export type ReadingQuizResult = {
  passed: boolean; score: number; total: number; completion_saved: boolean;
  results: { id: string; prompt: string; selected_text: string; correct_text: string; is_correct: boolean; explanation: string }[];
};

function courseReadingPath(ref: CourseLessonRef) {
  return `/api/v1/courses/${ref.course_id}/activities/${encodeURIComponent(ref.activity_id)}/reading/`;
}
function assertReadingIdentity(expected: CourseLessonRef, actual: CourseLessonRef) {
  if (actual?.course_id !== expected.course_id || actual.activity_id !== expected.activity_id) {
    throw new Error('Reading activity mismatch');
  }
}
export async function loadCourseReading<C extends 'pl' | 'es'>(ref: CourseLessonRef & { course_id: C }, token: string) {
  const result = await apiRequest<{ activity: CourseLessonRef; text: C extends 'pl' ? ReadingDetail : SpanishCourseReading }>(courseReadingPath(ref), token);
  assertReadingIdentity(ref, result.activity);
  return result.text;
}
export async function checkCourseReading(ref: CourseLessonRef & { course_id: 'es' }, answers: Record<string, number>, token: string) {
  const result = await apiRequest<ReadingQuizResult & { activity: CourseLessonRef }>(courseReadingPath(ref), token, { answers }, 'POST');
  assertReadingIdentity(ref, result.activity);
  return result;
}

export async function loadReadingLibrary(level: string, accessToken: string): Promise<ReadingSummary[]> {
  const result = await apiRequest<{ texts: ReadingSummary[] }>(`/api/v1/reading/?level=${encodeURIComponent(level)}`, accessToken);
  return result.texts;
}
export async function loadReadingDetail(textId: string, accessToken: string): Promise<ReadingDetail> {
  const result = await apiRequest<{ text: ReadingDetail }>(`/api/v1/reading/${encodeURIComponent(textId)}/`, accessToken);
  return result.text;
}
export function setReadingBookmark(textId: string, saved: boolean, accessToken: string) {
  return apiRequest<{ reading_text_id: string; saved: boolean }>(`/api/v1/me/reading-bookmarks/${encodeURIComponent(textId)}/`, accessToken, undefined, saved ? 'PUT' : 'DELETE');
}
export function addReadingWord(textId: string, surface: string, accessToken: string) {
  return apiRequest<{ text_id: string; surface: string; word: string; translation: string; part_of_speech: string }>(`/api/v1/reading/${encodeURIComponent(textId)}/dictionary/`, accessToken, { surface }, 'POST');
}

export type ListeningQuestion = { id: string; prompt: string; options: string[] };
export type ListeningExercise = {
  id: string;
  title: string;
  level: string;
  course_id?: CourseLessonRef['course_id'];
  speech_locale?: 'pl-PL' | 'es-ES';
  completed?: boolean;
  delivery: 'device_tts' | 'audio_files';
  transcript: string;
  media?: Record<string, string>;
  fragments: { id: string; transcript: string; audio_path?: string }[];
  questions: ListeningQuestion[];
};
export type ListeningAnswer = {
  question_id: string; correct: boolean; correct_index: number | null; explanation: string; completion_saved?: boolean;
};
export async function loadListening(accessToken: string, course: 'active' | CourseLessonRef['course_id'] = 'active'): Promise<ListeningExercise[]> {
  const result = await apiRequest<{ course_id: CourseLessonRef['course_id']; exercises: ListeningExercise[] }>(
    `/api/v1/courses/${course}/listening/`, accessToken,
  );
  if (!['pl', 'es'].includes(result.course_id) || (course !== 'active' && result.course_id !== course)) {
    throw new Error('Listening course mismatch');
  }
  return result.exercises.map((exercise) => ({ ...exercise, course_id: result.course_id }));
}
export async function checkListeningAnswer(exerciseId: string, questionId: string, selectedIndex: number, accessToken: string, courseId: CourseLessonRef['course_id'] = 'pl') {
  const result = await apiRequest<ListeningAnswer & { activity: CourseLessonRef }>(
    `/api/v1/courses/${courseId}/activities/${encodeURIComponent(exerciseId)}/listening/answer/`, accessToken,
    { question_id: questionId, selected_index: selectedIndex }, 'POST',
  );
  if (result.activity?.activity_id !== exerciseId || result.activity?.course_id !== courseId || result.question_id !== questionId
      || (courseId === 'es' && result.correct && !result.completion_saved)) throw new Error('Listening result mismatch');
  return result;
}

export function checkAnswer(lessonId: string, position: number, answer: { selected_index: number } | { token_order: number[] }, accessToken: string, courseId = 'pl'): Promise<AnswerResult> {
  return apiRequest(`/api/v1/courses/${encodeURIComponent(courseId)}/activities/${encodeURIComponent(lessonId)}/answer/`, accessToken, { position, ...answer }, 'POST');
}

export async function checkSpanishPhrase(lessonId: string, order: number[], accessToken: string): Promise<AnswerResult> {
  const activityId = `int-${lessonId}-phrase-builder`;
  const result = await apiRequest<AnswerResult & { activity: CourseLessonRef; completion_saved: boolean }>(
    `/api/v1/courses/es/activities/${encodeURIComponent(activityId)}/answer/`, accessToken, { position: 0, token_order: order }, 'POST',
  );
  if (result.activity?.activity_id !== activityId || result.activity?.course_id !== 'es'
      || typeof result.correct !== 'boolean' || typeof result.explanation !== 'string'
      || result.completion_saved !== result.correct) throw new Error('Invalid phrase receipt');
  return result;
}

export async function saveLessonResult(event: LessonResultPayload, accessToken: string) {
  const receipt = await apiRequest<{ event_id: string; status: string }>('/api/v1/me/lesson-results/', accessToken, event, 'POST');
  if (receipt?.event_id !== event.event_id || !['created', 'duplicate'].includes(receipt.status)) {
    throw new Error(t("Сервер не подтвердил сохранение результата. Повторите отправку."));
  }
  return receipt;
}

export type PracticePreferences = {
  preferences: { exclude_remote_work: boolean };
  configured: boolean;
  recommendation: { screen: 'listening' | 'writing' | 'interaction'; title: string } | null;
};
export function loadPracticePreferences(accessToken: string) {
  return apiRequest<PracticePreferences>('/api/v1/me/practice-preferences/', accessToken);
}
export function updatePracticePreferences(excludeRemoteWork: boolean, accessToken: string) {
  return apiRequest<PracticePreferences>('/api/v1/me/practice-preferences/', accessToken, { exclude_remote_work: excludeRemoteWork }, 'PATCH');
}

export type CatalogLesson = { id: string; title: string; description: string; kind: string; minutes?: number };
export type CatalogTopic = { id: string; title: string; description?: string; lessons: CatalogLesson[] };
export type CatalogCourse = { id?: string; level: string; title: string; topics?: CatalogTopic[]; lessons?: CatalogLesson[] };
export async function loadCourseCatalog(): Promise<CatalogCourse[]> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 12_000);
  try {
    const response = await fetch(`${config.apiBaseUrl}/api/v1/catalog/`, { headers: { Accept: 'application/json' }, signal: controller.signal });
    if (!response.ok) throw new Error(t("Не удалось загрузить каталог курса."));
    const payload = (await response.json()) as { data?: { courses?: CatalogCourse[] } };
    return Array.isArray(payload?.data?.courses) ? payload.data.courses : [];
  } finally { clearTimeout(timeout); }
}

export type SpanishLessonState = {
  completed: boolean;
  completed_on: string | null;
  saved_for_review: boolean;
  due_on: string | null;
  review_due: boolean;
  last_reviewed_on: string | null;
};
export type SpanishAudio = {
  dialogue_normal: string;
  dialogue_slow: string;
  phrase_normal: string;
  phrase_slow: string;
};
export type SpanishLessonSummary = {
  id: string;
  level: string;
  title: string;
  summary: string;
  phrase: string;
  audio: SpanishAudio;
  state: SpanishLessonState;
};
export type SpanishOverview = {
  language: 'es';
  levels: string[];
  lesson_count: number;
  completed_lesson_count: number;
  due_review_count: number;
  interactive_count: number;
  interactive_completed_count: number;
  lessons: SpanishLessonSummary[];
};
export type SpanishLessonDetail = SpanishLessonSummary & {
  dialogue: string[];
  dialogue_guide: string;
  grammar_note: string;
  vocab: { phrase: string; translation: string }[];
  questions: { id: string; prompt: string; hint?: string; options: string[] }[];
  writing: { prompt: string; check: string; sample_answer: string; checklist: string[] };
  recall: string;
};
export async function loadSpanishOverview(accessToken: string): Promise<SpanishOverview> {
  return apiRequest<SpanishOverview>('/api/v1/study/es/', accessToken);
}
export async function loadSpanishLesson(lessonId: string, accessToken: string): Promise<SpanishLessonDetail> {
  const result = await apiRequest<{ lesson: SpanishLessonDetail }>(`/api/v1/study/es/lessons/${encodeURIComponent(lessonId)}/`, accessToken);
  return result.lesson;
}
export async function applySpanishLessonAction(
  lessonId: string,
  action: 'finish' | 'save' | 'unsave' | 'review',
  accessToken: string,
  rating?: 'hard' | 'recalled',
): Promise<SpanishLessonState> {
  const body = rating ? { action, rating } : { action };
  const result = await apiRequest<{ state: SpanishLessonState }>(`/api/v1/study/es/lessons/${encodeURIComponent(lessonId)}/action/`, accessToken, body, 'POST');
  return result.state;
}

type InteractiveCopy = { instructions?: string; title: string; correct?: string; wrong?: string };
type RoleplayNode = { line: string; choices: { label: string; target: string }[]; result?: 'success' | 'miss' };
export type SpanishInteractive = { level: string; title: string; lesson_id: string; completed: boolean } & (
  | { kind: 'phrase_builder'; payload: InteractiveCopy & { parts: [number, string][] } }
  | { kind: 'listening_gap'; audio_url?: string; transcript?: string; payload: InteractiveCopy & { choices: string[]; answer_index: number; before: string; after: string } }
  | { kind: 'roleplay'; payload: InteractiveCopy & { goal: string; flow: { nodes: Record<string, RoleplayNode>; results: Record<'success' | 'miss', string> } } }
);

export async function loadSpanishInteractive(accessToken: string) {
  return (await apiRequest<{ exercises: SpanishInteractive[] }>('/api/v1/study/es/interactive/', accessToken)).exercises;
}

export async function completeSpanishInteractive(exercise: SpanishInteractive, accessToken: string) {
  const { lesson_id, kind } = exercise;
  const result = await apiRequest<{ completed: boolean; lesson_id: string; kind: string }>(
    `/api/v1/study/es/interactive/${encodeURIComponent(lesson_id)}/${kind}/complete/`, accessToken, {}, 'POST',
  );
  if (!result.completed || result.lesson_id !== lesson_id || result.kind !== kind) throw new Error('Invalid exercise receipt');
}

export type LearnerDataExport = {
  schema_version: string;
  account: { email: string | null };
  [dataset: string]: unknown;
};

export function exportLearnerData(accessToken: string): Promise<LearnerDataExport> {
  return apiRequest<LearnerDataExport>('/api/v1/me/export/', accessToken);
}

export async function deleteLearnerAccount(password: string, accessToken: string): Promise<{ deleted: true }> {
  if (!password || password.length > 1024) {
    throw new Error(t("Введите текущий пароль для подтверждения."));
  }
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 12_000);
  try {
    const response = await fetch(`${config.apiBaseUrl}/api/v1/me/account/`, {
      method: 'DELETE',
      headers: { Accept: 'application/json', Authorization: `Bearer ${accessToken}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ password }),
      signal: controller.signal,
    });
    if (!response.ok) {
      if (response.status === 401) throw new Error(t("Сессия истекла. Войдите снова."));
      if (response.status === 403) throw new Error(t("Неверный пароль. Проверьте пароль и попробуйте снова."));
      if (response.status === 429) throw new Error(t("Слишком много попыток. Попробуйте немного позже."));
      if (response.status === 503) throw new Error(t("Удаление аккаунта временно недоступно. Попробуйте позже."));
      throw new Error(t("Не удалось удалить аккаунт."));
    }
    const payload = (await response.json()) as { data?: { deleted?: boolean } };
    if (!payload?.data || payload.data.deleted !== true) {
      throw new Error(t("Сервер не подтвердил удаление аккаунта."));
    }
    return { deleted: true };
  } finally { clearTimeout(timeout); }
}

async function apiRequest<T>(path: string, accessToken: string, body?: object, method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE' = 'GET'): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 12_000);
  try {
    const response = await fetch(`${config.apiBaseUrl}${path}`, {
      method,
      headers: { Accept: 'application/json', 'Accept-Language': uiLanguage(), Authorization: `Bearer ${accessToken}`, ...(body ? { 'Content-Type': 'application/json' } : {}) },
      body: body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
    if (!response.ok) throw new Error(response.status === 401 ? t("Сессия истекла. Войдите снова.") : t("Не удалось выполнить запрос."));
    const payload = (await response.json()) as { data: T };
    if (!payload || !('data' in payload)) throw new Error(t("Сервер вернул неполный ответ."));
    return payload.data;
  } finally { clearTimeout(timeout); }
}

export type CheckpointCourse = 'pl' | 'es';
export type CheckpointRef = { course_id: CheckpointCourse; level: string; unit_id: string; title: string };
export type CheckpointList = { course_id: CheckpointCourse; level: string; completion_status?: 'available' | 'disabled' | 'unconfirmed'; checkpoints: (CheckpointRef & { question_count: number; completed_on?: string | null })[] };
export type CheckpointDetail = CheckpointRef & { version: string; questions: { key: string; prompt: string; subject: string; options: string[] }[] };
export type CheckpointResult = CheckpointRef & { passed: boolean; score: number; total: number; completion_status?: 'saved' | 'unconfirmed' | 'disabled' | 'not_passed'; completed_on?: string | null; questions: { key: string; correct: boolean; correct_index: number }[] };

const checkpointPath = (ref: CheckpointRef) =>
  `/api/v1/courses/${ref.course_id}/checkpoints/${encodeURIComponent(ref.level)}/${encodeURIComponent(ref.unit_id)}/`;
const matchesCheckpoint = (ref: CheckpointRef, data: CheckpointRef) =>
  data?.course_id === ref.course_id && data.level === ref.level && data.unit_id === ref.unit_id;
const checkpointDate = (value: unknown) => typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value);
const checkpointResponseError = () => new Error(t("Сервер вернул неполный ответ."));

export async function listCheckpoints(course: CheckpointCourse, level: string | undefined, accessToken: string): Promise<CheckpointList> {
  const data = await apiRequest<CheckpointList>(
    `/api/v1/courses/${course}/checkpoints/${level ? `?level=${encodeURIComponent(level)}` : ''}`, accessToken,
  );
  if (data?.course_id !== course || typeof data.level !== 'string' || (level && data.level !== level)
      || (data.completion_status !== undefined && !['available', 'disabled', 'unconfirmed'].includes(data.completion_status))
      || !Array.isArray(data.checkpoints) || data.checkpoints.some(ref => ref?.course_id !== course
          || ref.level !== data.level || !ref.unit_id || typeof ref.title !== 'string'
          || !Number.isInteger(ref.question_count) || ref.question_count < 1
          || (ref.completed_on != null && (data.completion_status !== 'available' || !checkpointDate(ref.completed_on))))) throw checkpointResponseError();
  return data;
}

export async function loadCheckpoint(ref: CheckpointRef, accessToken: string): Promise<CheckpointDetail> {
  const data = await apiRequest<CheckpointDetail>(checkpointPath(ref), accessToken);
  if (!matchesCheckpoint(ref, data) || typeof data.version !== 'string' || !Array.isArray(data.questions)
      || !data.questions.length || data.questions.some(q => !q?.key || typeof q.prompt !== 'string' || typeof q.subject !== 'string'
          || !Array.isArray(q.options) || !q.options.length || q.options.some(option => typeof option !== 'string'))
      || new Set(data.questions.map(q => q.key)).size !== data.questions.length) throw checkpointResponseError();
  return data;
}

export async function gradeCheckpoint(detail: CheckpointDetail, answers: Record<string, number>, accessToken: string): Promise<CheckpointResult> {
  const data = await apiRequest<CheckpointResult>(checkpointPath(detail), accessToken, { version: detail.version, answers }, 'POST');
  if (!matchesCheckpoint(detail, data) || !Number.isInteger(data.score) || data.score < 0
      || data.total !== detail.questions.length || data.score > data.total
      || data.passed !== (data.score === data.total)
      || (data.completion_status !== undefined && !(data.passed
          ? ['saved', 'unconfirmed', 'disabled'].includes(data.completion_status) : data.completion_status === 'not_passed'))
      || (data.completion_status === 'saved' ? !checkpointDate(data.completed_on) : data.completed_on != null)
      || !Array.isArray(data.questions)
      || data.questions.length !== data.total || data.questions.some((answer, i) => answer?.key !== detail.questions[i].key
          || !Number.isInteger(answer.correct_index) || answer.correct_index < 0
          || answer.correct_index >= detail.questions[i].options.length || typeof answer.correct !== 'boolean'
          || answer.correct !== (answers[answer.key] === answer.correct_index))
      || data.score !== data.questions.filter(answer => answer.correct).length) throw checkpointResponseError();
  return data;
}
