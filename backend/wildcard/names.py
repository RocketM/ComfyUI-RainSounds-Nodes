"""Render names without losing untranslated qualifiers or repeating their translations."""
import html
import re


def canonical(text):
    return html.unescape(text).strip().replace('\\(', '(').replace('\\)', ')').replace(' ', '_').lower()


def qualifier_spans(text):
    depth, start = 0, 0
    for index, char in enumerate(text):
        if char in '(（':
            if depth == 0:
                start = index
            depth += 1
        elif char in ')）' and depth:
            depth -= 1
            if depth == 0:
                yield start, index + 1, text[start + 1:index]


def name_qualifiers(text):
    return [canonical(value) for _, _, value in qualifier_spans(text)]


def display_name(label, fallback):
    return re.sub(r'^待校对\s*[·：:]?\s*', '', label).strip() or fallback


def character_display(row, series_lookup, rules):
    if row['name_status'] == '缺少中文名':
        return row['identity'][0]
    label = display_name(row['zh'], row['identity'][0])
    aliases = rules['series_aliases']

    def series_name(value):
        key = canonical(value)
        return series_lookup.get(aliases.get(key, key), {})

    series = series_name(row['series_id'])
    series_keys = {canonical(value) for value in [row['series_id'], row['copyright'], row['series_zh'],
                   series.get('zh', ''), *series.get('aliases', [])] if value}

    def is_current_series(value):
        key = canonical(value)
        candidate = series_name(key)
        return key in series_keys or (bool(candidate) and candidate.get('zh') == series.get('zh'))

    # Remove exact series qualifiers anywhere in the label, including mixed-case English.
    for start, end, qualifier in reversed(list(qualifier_spans(label))):
        if is_current_series(qualifier):
            label = label[:start] + label[end:]

    qualifiers = dict.fromkeys(name_qualifiers(row['identity'][0]) + name_qualifiers(row['name']))
    for qualifier in qualifiers:
        if is_current_series(qualifier):
            continue
        translated = rules['qualifiers'].get(qualifier, [])
        other_series = series_name(qualifier)
        if other_series:
            translated = [*translated, other_series['zh'], *other_series.get('aliases', [])]
        # A translated qualifier must account for this exact meaning, not merely any Chinese suffix.
        exact_only = rules.get('exact_qualifiers', {}).get(qualifier, [])
        existing = set(name_qualifiers(label))
        if any((canonical(value) in existing if value in exact_only else canonical(value) in canonical(label))
               for value in translated if value):
            continue
        if any(re.search(r'(?<![a-z0-9_])' + re.escape(qualifier) + r'(?![a-z0-9_])', value)
               for value in name_qualifiers(label)):
            continue
        replacement = translated[0] if translated and qualifier in rules['auto_translate'] else qualifier
        label += '（' + replacement + '）'
    return label.strip() or row['identity'][0]
