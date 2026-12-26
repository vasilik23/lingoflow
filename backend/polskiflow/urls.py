from django.http import JsonResponse
from django.urls import path
from polskiflow.browser_reminders import browser_reminder
from polskiflow.course_skills_views import course_skills
from polskiflow.topic_journey_views import topic_journey
from django.contrib import admin

from polskiflow.api_views import catalog_v1, learner_account_v1, learner_achievements_v1, learner_bootstrap_v1, learner_data_export_v1, learner_feedback_v1, learner_history_v1, learner_latest_lesson_draft_v1, learner_lesson_draft_v1, learner_profile_v1, learner_practice_preferences_v1, learner_progress_v1, learner_reading_bookmark_v1, learner_reading_bookmarks_v1, learner_reminder_preferences_v1, learner_sm2_review_v1, learner_sm2_v1, learner_today_v1, lesson_results_session_v1, lesson_results_v1, native_diagnostic_evaluate_v1, native_diagnostic_v1, native_dictionary_word_v1, native_interaction_answer_v1, native_interaction_v1, native_lesson_answer_v1, native_lesson_v1, native_listening_answer_v1, native_listening_v1, native_reading_detail_v1, native_reading_dictionary_v1, native_reading_library_v1, native_writing_check_v1, native_writing_v1, news_v1, openapi_v1
from polskiflow.course_checkpoint_api import course_checkpoint_v1, course_checkpoints_v1
from polskiflow.course_dialogue_api import course_dialogue_v1
from polskiflow.course_listening_api import course_listening_v1, course_listening_answer_v1
from polskiflow.course_history_api import course_history_v1
from polskiflow.course_progress_api import course_progress_v1, course_spanish_review_v1
from polskiflow.course_reading_api import course_reading_v1
from polskiflow.word_deck_views import word_deck, word_decks
from polskiflow.word_listen import word_listen
from polskiflow.package_course_views import (
    english_reading, italian_pilot_activity, italian_pilot_home, italian_pilot_reading, package_activity_api, package_lesson,
)
from polskiflow.package_diagnostic import english_diagnostic, italian_diagnostic
from polskiflow.italian_checkpoint import italian_checkpoint
from polskiflow.italian_review_views import italian_phrase_review, italian_phrase_save
from polskiflow.lesson_continuation_api import course_lesson_continuation_v1
from polskiflow.spanish_api_views import study_es_interactive_complete_v1, study_es_interactive_v1, study_es_lesson_action_v1, study_es_lesson_v1, study_es_overview_v1
from polskiflow.learning_funnel import observe as observe_learning_funnel
from polskiflow.account_views import account_delete, account_security
from polskiflow.auth import require_supabase_user
from polskiflow.auth_views import b1_exam_prep, course, daily_tasks, forgot_password, home, listening_practice, login_view, logout_view, onboarding, practice_hub, privacy, profile, profile_data_export, register_view, resend_confirmation, reset_password, sources, writing_practice
from polskiflow.diagnostic_views import diagnostic
from polskiflow.auth_views import learn_hub, study_language_preferences, study_languages
from polskiflow.placement_views import placement_check
from polskiflow.public_views import (
    english_guest_demo,
    italian_guest_demo,
    pricing_view,
    public_about,
    public_demo,
    robots_txt,
    set_interface_language,
    sitemap_xml,
    terms_view,
)
from polskiflow.billing import billing_checkout_view, billing_webhook_view
from polskiflow.practice_drills import practice_pairs_view, practice_shadowing_view
from polskiflow.grammar_drills import practice_grammar_view
from polskiflow.order_drills import practice_order_view
from polskiflow.translate_drills import practice_translate_view
from polskiflow.error_drills import practice_error_view
from polskiflow.spanish_interactive import spanish_interactive_complete, spanish_interactive_practice
from polskiflow.spanish_mistakes import spanish_mistakes_view
from polskiflow.spanish_pilot import spanish_cafe_pilot, spanish_guest_demo, spanish_vocab_review, spanish_vocab_toggle
from polskiflow.spanish_diagnostic import spanish_diagnostic
from polskiflow.spanish_reading import spanish_reading_detail, spanish_reading_library
from polskiflow.spanish_reading_vocab import review_reading_vocab, save_reading_vocab
from polskiflow.unit_checkpoints import unit_checkpoint
from polskiflow.feedback_views import feedback, help_center, retired_beta
from polskiflow.ai_speaking_views import ai_speech_transcribe, ai_speech_review
from polskiflow.ai_writing_views import ai_writing_review
from polskiflow.b1_writing_views import exam_writing, writing_history_save
from polskiflow.history_views import learning_history
from polskiflow.lesson_views import lesson, lesson_note, lesson_step
from polskiflow.interaction_views import interaction_practice
from polskiflow.learning_space_views import learning_space
from polskiflow.operational_views import health, readiness
from polskiflow.pwa_views import offline_shell, service_worker, web_app_manifest
from polskiflow.reading_views import (
    add_dictionary_word,
    dictionary,
    dictionary_practice,
    dictionary_practice_step,
    news_library,
    reader,
    reading_library,
    toggle_reading_bookmark,
    remove_dictionary_word,
)
from polskiflow.search_views import global_search
from polskiflow.saved_views import saved_learning, toggle_lesson_bookmark
from polskiflow.mistake_views import mistake_notebook, mistake_practice
from polskiflow.note_views import delete_lesson_note, lesson_notes
from polskiflow.collection_views import add_material_to_collection, collection_action, collections, create_collection_view, remove_collection_item
from polskiflow.b1_mock_views import b1_exam_simulation, b1_weekly_mock
from polskiflow.b1_run_views import b1_training_run


@require_supabase_user
def current_user(request):
    return JsonResponse(
        {"id": request.supabase_user.id, "email": request.supabase_user.email}
    )


urlpatterns = [
    path("learn/", learn_hub, name="learn-hub"),
    path("learn/courses/<slug:course_id>/<slug:activity_id>/", package_lesson, name="package-course-lesson"),
    path("learn/italian-pilot/", italian_pilot_home, name="italian-pilot-home"),
    path("learn/it/reading/", italian_pilot_reading, name="italian-pilot-reading"),
    path("learn/it/diagnostic/", italian_diagnostic, name="italian-diagnostic"),
    path("learn/en/reading/", english_reading, name="english-reading"),
    path("learn/en/diagnostic/", english_diagnostic, name="english-diagnostic"),
    path("learn/italian-pilot/<slug:activity_id>/", italian_pilot_activity, name="italian-pilot-activity"),
    path("learn/languages/", study_languages, name="study-languages"),
    path("language/", set_interface_language, name="set-language"),
    path("admin/", admin.site.urls),
    path("manifest.webmanifest", web_app_manifest, name="web-app-manifest"),
    path("service-worker.js", service_worker, name="service-worker"),
    path("offline/", offline_shell, name="offline-shell"),
    path("", home, name="home"),
    path("tasks/", daily_tasks, name="daily-tasks"),
    path("course/", course, name="course"),
    path("course/skills/", course_skills, name="course-skills"),
    path("course/topic/<slug:topic_id>/", topic_journey, name="topic-journey"),
    path("practice/pairs/", practice_pairs_view, name="practice-pairs"),
    path("practice/shadowing/", practice_shadowing_view, name="practice-shadowing"),
    path("practice/grammar/", practice_grammar_view, name="practice-grammar"),
    path("practice/order/", practice_order_view, name="practice-order"),
    path("practice/translate/", practice_translate_view, name="practice-translate"),
    path("practice/errors/", practice_error_view, name="practice-errors"),
    path("practice/es/mistakes/", spanish_mistakes_view, name="spanish-mistakes"),
    path("practice/es/interactive/<slug:lesson_id>/", spanish_interactive_practice, name="spanish-interactive-practice"),
    path("practice/es/interactive/<slug:lesson_id>/<slug:kind>/", spanish_interactive_practice, name="spanish-interactive-practice-kind"),
    path("practice/es/interactive/<slug:lesson_id>/<slug:kind>/complete/", spanish_interactive_complete, name="spanish-interactive-complete"),
    path("practice/words/", word_decks, name="word-decks"),
    path("practice/words/<slug:course_id>/<slug:level>/<slug:topic>/", word_deck, name="word-deck"),
    path("practice/words/<slug:course_id>/<slug:level>/<slug:topic>/listen/", word_listen, name="word-listen"),
    path("practice/it/topic-check/", italian_checkpoint, name="italian-topic-check"),
    path("practice/it/review/", italian_phrase_review, name="italian-phrase-review"),
    path("practice/it/review/save/<slug:activity_id>/", italian_phrase_save, name="italian-phrase-save"),
    path("practice/es/vocab/<slug:lesson_id>/<int:index>/", spanish_vocab_review, name="spanish-vocab-review"),
    path("practice/es/vocab/<slug:lesson_id>/<int:index>/toggle/", spanish_vocab_toggle, name="spanish-vocab-toggle"),
    path("practice/", practice_hub, name="practice-hub"),
    path("exam/b1/run/", b1_training_run, name="b1-training-run"),
    path("exam/b1/", b1_exam_prep, name="b1-exam-prep"),
    path("exam/b1/mock/", b1_weekly_mock, name="b1-weekly-mock"),
    path("exam/b1/simulation/", b1_exam_simulation, name="b1-exam-simulation"),
    path("my-learning/", learning_space, name="learning-space"),
    path("welcome/", onboarding, name="onboarding"),
    path("welcome/check/", placement_check, name="placement-check"),
    path("start/", public_about, name="public-intro"),
    path("robots.txt", robots_txt, name="robots-txt"),
    path("sitemap.xml", sitemap_xml, name="sitemap-xml"),
    path("terms/", terms_view, name="terms"),
    path("pricing/", pricing_view, name="pricing"),
    path("billing/checkout/", billing_checkout_view, name="billing-checkout"),
    path("billing/webhook/stripe/", billing_webhook_view, name="billing-webhook-stripe"),
    path("demo/", public_demo, name="public-demo"),
    path("pilot/es/a1/cafe/", spanish_cafe_pilot, name="spanish-cafe-pilot"),
    path("pilot/es/a1/introductions/", spanish_cafe_pilot, {"lesson_id": "introductions"}, name="spanish-introductions-pilot"),
    path("pilot/es/a1/directions/", spanish_cafe_pilot, {"lesson_id": "directions"}, name="spanish-directions-pilot"),
    path("pilot/es/a1/shopping/", spanish_cafe_pilot, {"lesson_id": "shopping"}, name="spanish-shopping-pilot"),
    path("pilot/es/a1/time-transport/", spanish_cafe_pilot, {"lesson_id": "time-transport"}, name="spanish-time-transport-pilot"),
    path("learn/es/a1/restaurant/", spanish_cafe_pilot, {"lesson_id": "a1-restaurant"}, name="spanish-a1-restaurant"),
    path("learn/es/a1/hotel/", spanish_cafe_pilot, {"lesson_id": "a1-hotel"}, name="spanish-a1-hotel"),
    path("learn/es/a1/pharmacy/", spanish_cafe_pilot, {"lesson_id": "a1-pharmacy"}, name="spanish-a1-pharmacy"),
    path("learn/es/a1/family/", spanish_cafe_pilot, {"lesson_id": "a1-family"}, name="spanish-a1-family"),
    path("learn/es/a1/weather-plans/", spanish_cafe_pilot, {"lesson_id": "a1-weather-plans"}, name="spanish-a1-weather-plans"),
    path("learn/es/a1/taxi-airport/", spanish_cafe_pilot, {"lesson_id": "a1-taxi-airport"}, name="spanish-a1-taxi-airport"),
    path("learn/es/a1/numbers-prices/", spanish_cafe_pilot, {"lesson_id": "a1-numbers-prices"}, name="spanish-a1-numbers-prices"),
    path("learn/es/a2/reschedule/", spanish_cafe_pilot, {"lesson_id": "a2-reschedule"}, name="spanish-a2-reschedule"),
    path("learn/es/a2/order-mixup/", spanish_cafe_pilot, {"lesson_id": "a2-order-mixup"}, name="spanish-a2-order-mixup"),
    path("learn/es/a2/yesterday/", spanish_cafe_pilot, {"lesson_id": "a2-yesterday"}, name="spanish-a2-yesterday"),
    path("learn/es/a2/pharmacy/", spanish_cafe_pilot, {"lesson_id": "a2-pharmacy"}, name="spanish-a2-pharmacy"),
    path("learn/es/a2/weekend-plans/", spanish_cafe_pilot, {"lesson_id": "a2-weekend-plans"}, name="spanish-a2-weekend-plans"),
    path("learn/es/a2/hotel-luggage/", spanish_cafe_pilot, {"lesson_id": "a2-hotel-luggage"}, name="spanish-a2-hotel-luggage"),
    path("learn/es/a2/exchange-size/", spanish_cafe_pilot, {"lesson_id": "a2-exchange-size"}, name="spanish-a2-exchange-size"),
    path("learn/es/a2/train-cancelled/", spanish_cafe_pilot, {"lesson_id": "a2-train-cancelled"}, name="spanish-a2-train-cancelled"),
    path("learn/es/a2/doctor-appointment/", spanish_cafe_pilot, {"lesson_id": "a2-doctor-appointment"}, name="spanish-a2-doctor-appointment"),
    path("learn/es/a2/apartment-repair/", spanish_cafe_pilot, {"lesson_id": "a2-apartment-repair"}, name="spanish-a2-apartment-repair"),
    path("learn/es/a2/restaurant-allergy/", spanish_cafe_pilot, {"lesson_id": "a2-restaurant-allergy"}, name="spanish-a2-restaurant-allergy"),
    path("learn/es/b1/job-interview/", spanish_cafe_pilot, {"lesson_id": "b1-job-interview"}, name="spanish-b1-job-interview"),
    path("learn/es/b1/service-complaint/", spanish_cafe_pilot, {"lesson_id": "b1-service-complaint"}, name="spanish-b1-service-complaint"),
    path("learn/es/b1/remote-work-debate/", spanish_cafe_pilot, {"lesson_id": "b1-remote-work-debate"}, name="spanish-b1-remote-work-debate"),
    path("learn/es/b1/rental-contract/", spanish_cafe_pilot, {"lesson_id": "b1-rental-contract"}, name="spanish-b1-rental-contract"),
    path("learn/es/b1/project-deadline/", spanish_cafe_pilot, {"lesson_id": "b1-project-deadline"}, name="spanish-b1-project-deadline"),
    path("learn/es/b1/travel-insurance/", spanish_cafe_pilot, {"lesson_id": "b1-travel-insurance"}, name="spanish-b1-travel-insurance"),
    path("learn/es/b1/bank-mortgage/", spanish_cafe_pilot, {"lesson_id": "b1-bank-mortgage"}, name="spanish-b1-bank-mortgage"),
    path("learn/es/b1/doctor-specialist/", spanish_cafe_pilot, {"lesson_id": "b1-doctor-specialist"}, name="spanish-b1-doctor-specialist"),
    path("learn/es/b1/car-rental/", spanish_cafe_pilot, {"lesson_id": "b1-car-rental"}, name="spanish-b1-car-rental"),
    path("learn/es/b1/volunteer-community/", spanish_cafe_pilot, {"lesson_id": "b1-volunteer-community"}, name="spanish-b1-volunteer-community"),
    path("learn/es/b2/budget-negotiation/", spanish_cafe_pilot, {"lesson_id": "b2-budget-negotiation"}, name="spanish-b2-budget-negotiation"),
    path("learn/es/b2/policy-proposal/", spanish_cafe_pilot, {"lesson_id": "b2-policy-proposal"}, name="spanish-b2-policy-proposal"),
    path("learn/es/b2/media-factcheck/", spanish_cafe_pilot, {"lesson_id": "b2-media-factcheck"}, name="spanish-b2-media-factcheck"),
    path("learn/es/b2/team-conflict/", spanish_cafe_pilot, {"lesson_id": "b2-team-conflict"}, name="spanish-b2-team-conflict"),
    path("learn/es/b2/customer-escalation/", spanish_cafe_pilot, {"lesson_id": "b2-customer-escalation"}, name="spanish-b2-customer-escalation"),
    path("learn/es/b2/sustainability-report/", spanish_cafe_pilot, {"lesson_id": "b2-sustainability-report"}, name="spanish-b2-sustainability-report"),
    path("learn/es/b2/ai-ethics/", spanish_cafe_pilot, {"lesson_id": "b2-ai-ethics"}, name="spanish-b2-ai-ethics"),
    path("learn/es/b2/urban-mobility/", spanish_cafe_pilot, {"lesson_id": "b2-urban-mobility"}, name="spanish-b2-urban-mobility"),
    path("learn/es/b2/consumer-rights/", spanish_cafe_pilot, {"lesson_id": "b2-consumer-rights"}, name="spanish-b2-consumer-rights"),
    path("learn/es/b2/career-feedback/", spanish_cafe_pilot, {"lesson_id": "b2-career-feedback"}, name="spanish-b2-career-feedback"),
    path("learn/checkpoint/<slug:language>/<slug:level>/<slug:unit_id>/", unit_checkpoint, name="unit-checkpoint"),
    path("learn/es/reading/", spanish_reading_library, name="spanish-reading-library"),
    path("learn/es/reading/<slug:reading_id>/vocab/<int:index>/", save_reading_vocab, name="spanish-reading-vocab-save"),
    path("practice/es/reading-vocab/<slug:reading_id>/<int:index>/", review_reading_vocab, name="spanish-reading-vocab-review"),
    path("learn/es/reading/<slug:reading_id>/", spanish_reading_detail, name="spanish-reading-detail"),
    path("learn/es/diagnostic/", spanish_diagnostic, name="spanish-diagnostic"),
    path("demo/en/", english_guest_demo, name="english-guest-demo"),
    path("demo/it/", italian_guest_demo, name="italian-guest-demo"),
    path("demo/es/", spanish_guest_demo, name="spanish-guest-demo"),
    path("search/", global_search, name="global-search"),
    path("saved/", saved_learning, name="saved-learning"),
    path("mistakes/", mistake_notebook, name="mistake-notebook"),
    path("mistakes/practice/", mistake_practice, name="mistake-practice"),
    path("notes/", lesson_notes, name="lesson-notes"),
    path("notes/<slug:lesson_id>/delete/", delete_lesson_note, name="delete-lesson-note"),
    path("collections/", collections, name="collections"),
    path("collections/create/", create_collection_view, name="create-collection"),
    path("collections/<uuid:collection_id>/", collection_action, name="collection-action"),
    path("collections/items/<uuid:item_id>/remove/", remove_collection_item, name="remove-collection-item"),
    path("collections/add/<str:content_type>/<slug:content_id>/", add_material_to_collection, name="add-material-to-collection"),
    path("diagnostic/", diagnostic, name="diagnostic"),
    path("profile/", profile, name="profile"),
    path("profile/study-language/", study_language_preferences, name="study-language-preferences"),
    path("settings/", profile, {"section": "settings"}, name="system-settings"),
    path("help/", help_center, name="help-center"),
    path("account/security/", account_security, name="account-security"),
    path("account/delete/", account_delete, name="account-delete"),
    path("feedback/", feedback, name="feedback"),
    path("beta/", retired_beta, name="beta-center"),
    path("history/", learning_history, name="learning-history"),
    path("profile/export/", profile_data_export, name="profile-data-export"),
    path("speaking/ai-transcribe/", ai_speech_transcribe, name="ai-speech-transcribe"),
    path("speaking/ai-review/", ai_speech_review, name="ai-speech-review"),
    path("writing/ai-review/", ai_writing_review, name="ai-writing-review"),
    path("writing/exam/b1/history/", writing_history_save, name="b1-writing-history-save"),
    path("writing/exam/b1/", exam_writing, name="b1-exam-writing"),
    path("writing/", writing_practice, name="writing-practice"),
    path("interaction/", interaction_practice, name="interaction-practice"),
    path("listening/", listening_practice, name="listening-practice"),
    path("sources/", sources, name="sources"),
    path("privacy/", privacy, name="privacy"),
    path("login/", login_view, name="login"),
    path("register/", register_view, name="register"),
    path("forgot-password/", forgot_password, name="forgot-password"),
    path("reset-password/", reset_password, name="reset-password"),
    path("resend-confirmation/", resend_confirmation, name="resend-confirmation"),
    path("logout/", logout_view, name="logout"),
    path("lesson/<slug:lesson_id>/", lesson, name="lesson"),
    path("lesson/<slug:lesson_id>/bookmark/", toggle_lesson_bookmark, name="toggle-lesson-bookmark"),
    path("lesson/<slug:lesson_id>/step/", lesson_step, name="lesson-step"),
    path("lesson/<slug:lesson_id>/note/", lesson_note, name="lesson-note"),
    path("reading/", reading_library, name="reading-library"),
    path("news/", news_library, name="news-library"),
    path("reading/<slug:text_id>/", reader, name="reader"),
    path("reading/<slug:text_id>/bookmark/", toggle_reading_bookmark, name="toggle-reading-bookmark"),
    path("reading/<slug:text_id>/save/", add_dictionary_word, name="add-dictionary-word"),
    path("dictionary/", dictionary, name="dictionary"),
    path("dictionary/practice/", dictionary_practice, name="dictionary-practice"),
    path("dictionary/practice/step/", dictionary_practice_step, name="dictionary-practice-step"),
    path("dictionary/<uuid:word_id>/delete/", remove_dictionary_word, name="remove-dictionary-word"),
    path("health/", health, name="health"),
    path("ready/", readiness, name="readiness"),
    path("api/auth/me/", current_user, name="current-user"),
    path("metrics/learning/", observe_learning_funnel, name="learning-funnel"),
    path("api/v1/catalog/", catalog_v1, name="api-v1-catalog"),
    path("api/v1/news/", news_v1, name="api-v1-news"),
    path("api/v1/lessons/<slug:lesson_id>/", native_lesson_v1, name="api-v1-native-lesson"),
    path("api/v1/lessons/<slug:lesson_id>/answer/", native_lesson_answer_v1, name="api-v1-native-lesson-answer"),
    path("api/v1/courses/<slug:course_id>/activities/<slug:activity_id>/", package_activity_api, name="api-v1-course-activity"),
    path("api/v1/courses/<slug:course_id>/activities/<slug:lesson_id>/answer/", native_lesson_answer_v1, name="api-v1-course-activity-answer"),
    path("api/v1/courses/<slug:course_id>/activities/<slug:activity_id>/dialogue/", course_dialogue_v1, name="api-v1-course-dialogue"),
    path("api/v1/courses/<slug:course_id>/checkpoints/", course_checkpoints_v1, name="api-v1-course-checkpoints"),
    path("api/v1/courses/<slug:course_id>/checkpoints/<slug:level>/<slug:unit_id>/", course_checkpoint_v1, name="api-v1-course-checkpoint"),
    path("api/v1/courses/<slug:course_id>/history/", course_history_v1, name="api-v1-course-history"),
    path("api/v1/courses/<slug:course_id>/progress/", course_progress_v1, name="api-v1-course-progress"),
    path("api/v1/courses/es/activities/<slug:activity_id>/review/", course_spanish_review_v1, name="api-v1-course-spanish-review"),
    path("api/v1/courses/<slug:course_id>/listening/", course_listening_v1, name="api-v1-course-listening"),
    path("api/v1/courses/<slug:course_id>/activities/<slug:activity_id>/listening/answer/", course_listening_answer_v1, name="api-v1-course-listening-answer"),
    path("api/v1/courses/<slug:course_id>/activities/<slug:activity_id>/reading/", course_reading_v1, name="api-v1-course-reading"),
    path("api/v1/courses/<slug:course_id>/activities/<slug:lesson_id>/continuation/", course_lesson_continuation_v1, name="api-v1-course-lesson-continuation"),
    path("api/v1/listening/", native_listening_v1, name="api-v1-native-listening"),
    path("api/v1/listening/<slug:exercise_id>/answer/", native_listening_answer_v1, name="api-v1-native-listening-answer"),
    path("api/v1/interaction/", native_interaction_v1, name="api-v1-native-interaction"),
    path("api/v1/interaction/<slug:scenario_id>/answer/", native_interaction_answer_v1, name="api-v1-native-interaction-answer"),
    path("api/v1/diagnostic/", native_diagnostic_v1, name="api-v1-native-diagnostic"),
    path("api/v1/diagnostic/evaluate/", native_diagnostic_evaluate_v1, name="api-v1-native-diagnostic-evaluate"),
    path("api/v1/writing/", native_writing_v1, name="api-v1-native-writing"),
    path("api/v1/writing/<slug:prompt_id>/check/", native_writing_check_v1, name="api-v1-native-writing-check"),
    path("api/v1/reading/", native_reading_library_v1, name="api-v1-native-reading-library"),
    path("api/v1/reading/<slug:text_id>/", native_reading_detail_v1, name="api-v1-native-reading-detail"),
    path("api/v1/reading/<slug:text_id>/dictionary/", native_reading_dictionary_v1, name="api-v1-native-reading-dictionary"),
    path("api/v1/study/es/", study_es_overview_v1, name="api-v1-study-es-overview"),
    path("api/v1/study/es/lessons/<slug:lesson_id>/", study_es_lesson_v1, name="api-v1-study-es-lesson"),
    path("api/v1/study/es/lessons/<slug:lesson_id>/action/", study_es_lesson_action_v1, name="api-v1-study-es-lesson-action"),
    path("api/v1/study/es/interactive/", study_es_interactive_v1, name="api-v1-study-es-interactive"),
    path("api/v1/study/es/interactive/<slug:lesson_id>/<slug:kind>/complete/", study_es_interactive_complete_v1, name="api-v1-study-es-interactive-complete"),
    path("api/v1/openapi.json", openapi_v1, name="api-v1-openapi"),
    path("api/v1/me/progress/", learner_progress_v1, name="api-v1-learner-progress"),
    path("api/v1/me/practice-preferences/", learner_practice_preferences_v1, name="api-v1-learner-practice-preferences"),
    path("api/v1/me/profile/", learner_profile_v1, name="api-v1-learner-profile"),
    path("api/v1/me/account/", learner_account_v1, name="api-v1-learner-account"),
    path("api/v1/me/export/", learner_data_export_v1, name="api-v1-learner-data-export"),
    path("api/v1/me/reminder-preferences/", learner_reminder_preferences_v1, name="api-v1-learner-reminder-preferences"),
    path("session/reminder/", browser_reminder, name="browser-reminder"),
    path("api/v1/me/feedback/", learner_feedback_v1, name="api-v1-learner-feedback"),
    path("api/v1/me/today/", learner_today_v1, name="api-v1-learner-today"),
    path("api/v1/me/bootstrap/", learner_bootstrap_v1, name="api-v1-learner-bootstrap"),
    path("api/v1/me/achievements/", learner_achievements_v1, name="api-v1-learner-achievements"),
    path("api/v1/me/history/", learner_history_v1, name="api-v1-learner-history"),
    path("api/v1/me/lesson-drafts/latest/", learner_latest_lesson_draft_v1, name="api-v1-latest-lesson-draft"),
    path("api/v1/me/lesson-drafts/<slug:lesson_id>/", learner_lesson_draft_v1, name="api-v1-lesson-draft"),
    path("api/v1/me/sm2/", learner_sm2_v1, name="api-v1-learner-sm2"),
    path("api/v1/me/sm2/<uuid:word_id>/review/", learner_sm2_review_v1, name="api-v1-learner-sm2-review"),
    path("api/v1/me/dictionary/<uuid:word_id>/", native_dictionary_word_v1, name="api-v1-native-dictionary-word"),
    path("api/v1/me/reading-bookmarks/", learner_reading_bookmarks_v1, name="api-v1-reading-bookmarks"),
    path("api/v1/me/reading-bookmarks/<slug:text_id>/", learner_reading_bookmark_v1, name="api-v1-reading-bookmark"),
    path("api/v1/me/lesson-results/", lesson_results_v1, name="api-v1-lesson-results"),
    path("api/v1/me/lesson-results/session/", lesson_results_session_v1, name="api-v1-lesson-results-session"),
]
