"""Format only the boundary between prompt chunks, not their contents."""


def split_prompt(text):
    """Split top-level commas while preserving weighted groups and escapes."""
    start, escaped = 0, False
    closing = []
    pairs = {'(': ')', '[': ']', '{': '}'}
    for index, char in enumerate(text):
        if escaped:
            escaped = False
        elif char == '\\':
            escaped = True
        elif char in pairs:
            closing.append(pairs[char])
        elif closing and char == closing[-1]:
            closing.pop()
        elif char == ',' and not closing:
            if tag := text[start:index].strip():
                yield tag
            start = index + 1
    if tag := text[start:].strip():
        yield tag


def merge_prompts(chunks):
    tags = dict.fromkeys(tag for text in chunks for tag in split_prompt(text))
    return finish_prompt(', '.join(tags))


def finish_prompt(text):
    if not text:
        return ""
    end = len(text)
    while end and (text[end - 1] == "," or text[end - 1].isspace()):
        end -= 1
    body = text[:end]
    return body + "," if body else ""
