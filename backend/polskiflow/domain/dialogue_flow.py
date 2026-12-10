"""Shared choice-history traversal for deterministic roleplay dialogues."""


class InvalidDialogueChoice(ValueError):
    pass


def dialogue_turn(flow, path):
    nodes = flow["nodes"]
    node = nodes["start"]
    for choice_id in path:
        selected = next((choice for index, choice in enumerate(node["choices"]) if str(index) == choice_id), None)
        if selected is None or node.get("result"):
            raise InvalidDialogueChoice
        node = nodes[selected["target"]]
    result = node.get("result")
    return {
        "status": result or "continue",
        "turn": {"line": node["line"], "choices": [
            {"id": str(index), "text": choice["label"]} for index, choice in enumerate(node["choices"])
        ]},
        "explanation": flow["results"].get(result, ""),
    }
