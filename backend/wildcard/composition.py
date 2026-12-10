"""Participant validation and filtering for the current catalogue."""


def cast_tags(cast):
    result = []
    for letter, noun in [('f', 'girl'), ('m', 'boy')]:
        count = cast.count(letter)
        if count:
            result.append(f'{count}{noun}' + ('s' if count > 1 else ''))
    if len(cast) == 1:
        result.append('solo')
    return result


def allows(entry, cast):
    return 'casts' not in entry or cast in entry['casts']


def normalize_cast(module, state, modes):
    if module in modes:
        cast = state.setdefault('cast', next(iter(modes[module])))
        if cast not in modes[module]:
            raise ValueError('参与者组合不属于当前节点')
    return module, state
