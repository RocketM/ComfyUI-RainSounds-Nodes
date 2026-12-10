"""Format only the boundary between prompt chunks, not their contents."""


def finish_prompt(text):
    if not text:
        return ""
    end = len(text)
    while end and (text[end - 1] == "," or text[end - 1].isspace()):
        end -= 1
    body = text[:end]
    return body + "," if body else ""
