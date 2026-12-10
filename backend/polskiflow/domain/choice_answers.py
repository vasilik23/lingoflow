"""Evaluate a single choice without depending on the course or client."""


class InvalidChoice(ValueError):
    pass


def grade_choice(selected_index, *, option_count: int, correct_index: int) -> bool:
    if type(selected_index) is not int or not 0 <= selected_index < option_count:
        raise InvalidChoice("invalid_selected_index")
    return selected_index == correct_index
