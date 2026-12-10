"""Language-agnostic checking of an ordered set of visible phrase parts."""


class InvalidPhraseOrder(ValueError):
    pass


def grade_phrase_order(parts: list[str], order: object, expected: str) -> bool:
    """Every visible slot must appear exactly once; judge its text, not its ID."""
    if (not isinstance(order, list) or len(order) != len(parts)
            or any(type(index) is not int or not 0 <= index < len(parts) for index in order)
            or len(set(order)) != len(parts)):
        raise InvalidPhraseOrder("invalid_token_order")
    return " ".join(parts[index] for index in order) == expected
