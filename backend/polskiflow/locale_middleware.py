from django.conf import settings
from django.middleware.locale import LocaleMiddleware
from django.utils import translation
from django.utils.translation.trans_real import parse_accept_lang_header


class InterfaceLocaleMiddleware(LocaleMiddleware):
    """Choose the interface language independently of the Russian source strings."""

    def process_request(self, request):
        language = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME)
        if language not in dict(settings.LANGUAGES):
            language = settings.INTERFACE_LANGUAGE_FALLBACK
            for candidate, quality in parse_accept_lang_header(request.headers.get("Accept-Language", "")):
                if candidate == "*":
                    break
                if quality == 0:
                    continue
                try:
                    language = translation.get_supported_language_variant(candidate)
                except LookupError:
                    continue
                break
        translation.activate(language)
        request.LANGUAGE_CODE = translation.get_language()
