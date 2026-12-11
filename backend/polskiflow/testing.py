from django.conf import settings
from django.test import override_settings
from django.test.runner import DiscoverRunner, ParallelTestSuite


SOURCE_LANGUAGE = "ru"


def _use_source_language():
    settings.INTERFACE_LANGUAGE_FALLBACK = SOURCE_LANGUAGE


class SourceLanguageParallelSuite(ParallelTestSuite):
    process_setup = _use_source_language


class SourceLanguageTestRunner(DiscoverRunner):
    """Keep the original Russian wording for tests that assert source copy."""

    parallel_test_suite = SourceLanguageParallelSuite

    def run_tests(self, test_labels, **kwargs):
        with override_settings(INTERFACE_LANGUAGE_FALLBACK=SOURCE_LANGUAGE):
            return super().run_tests(test_labels, **kwargs)
