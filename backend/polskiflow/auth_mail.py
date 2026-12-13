"""Browser mail feedback and privacy-preserving operational signal."""
import logging

from django.utils.translation import get_language

logger = logging.getLogger(__name__)

_COPY = {
    "ru": {
        "forgot": "Если аккаунт существует, ищите письмо со ссылкой для сброса пароля.",
        "resend": "Если подтверждение ожидается, ищите письмо со ссылкой.",
        "hint": "Проверьте входящие и спам. Если письма нет, проверьте адрес и повторите запрос позже.",
        "limited": "Сейчас нельзя отправить ещё одно письмо. Проверьте входящие и спам или попробуйте позже.",
    },
    "pl": {
        "forgot": "Jeśli konto istnieje, poszukaj wiadomości z linkiem do zmiany hasła.",
        "resend": "Jeśli adres wymaga potwierdzenia, poszukaj wiadomości z linkiem.",
        "hint": "Sprawdź skrzynkę odbiorczą i spam. Jeśli nie ma wiadomości, sprawdź adres i spróbuj ponownie później.",
        "limited": "Nie można teraz wysłać kolejnej wiadomości. Sprawdź skrzynkę i spam lub spróbuj później.",
    },
    "en": {
        "forgot": "If the account exists, look for a password reset email.",
        "resend": "If confirmation is pending, look for an email with a link.",
        "hint": "Check your inbox and spam folder. If there is no email, check the address and try again later.",
        "limited": "Another email can’t be sent right now. Check your inbox and spam folder or try again later.",
    },
}


def mail_copy(key):
    locale = (get_language() or "ru").split("-", 1)[0]
    return _COPY.get(locale, _COPY["ru"])[key]


def report_mail_failure(operation, error):
    """Report only fixed categories; never include email, raw error, or callback."""
    if error.code == "over_email_send_rate_limit":
        category = "email_rate_limit"
    elif error.status_code == 429:
        category = "request_rate_limit"
    elif error.status_code is None:
        category = "outcome_unconfirmed"
    elif error.status_code >= 500:
        category = "provider_unavailable"
    else:
        return None
    logger.warning("auth_mail_request_unconfirmed operation=%s category=%s", operation, category)
    return category
