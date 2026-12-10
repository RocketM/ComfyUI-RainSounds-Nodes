"""Offline catalogue, Chinese display names and OS-backed random selection."""
import html
import json
import re
import secrets

from .composition import allows, cast_tags, normalize_cast
from .resources import load_json
from .names import canonical, display_name, name_qualifiers
from .names import character_display as render_character_name

CONFIG = load_json("config.json")
CATALOG = load_json(CONFIG["catalog_file"])
CHARACTERS = {profile: load_json(path) for profile, path in CONFIG["character_files"].items()}
NAMES = load_json(CONFIG["names_file"])
NAME_DISPLAY = load_json("data/name-display.json")
LAYOUT = load_json(CONFIG["ui_file"])
CATEGORIES = {c["id"]: c for c in CATALOG["categories"]}
ARTISTS = load_json(CONFIG["artist_file"])
ARTIST_INDEX = {source: {row['id']: row for row in rows} for source, rows in ARTISTS.items()}


def prompt_tags(tags):
    return ", ".join(dict.fromkeys(
        html.unescape(t).strip().replace("_", " ").replace("\\(", "(").replace("\\)", ")")
        .replace("(", "\\(").replace(")", "\\)") for t in tags if t.strip()))


def matches(item, query):
    if not query.strip():
        return True
    fields = ("label", "tags", "path", "aliases") if "tags" in item else ("id", "label", "original", "aliases")
    text = item.get("_search") or canonical(json.dumps([item.get(k, "") for k in fields], ensure_ascii=False))
    return all(canonical(token) in text for token in re.split(r"[,，]+", query) if token.strip())


def name_lookup(kind):
    lookup = {canonical(tag): row for tag, row in NAMES[kind].items()}
    aliases = {}
    for tag, row in NAMES[kind].items():
        for alias in row["aliases"]:
            aliases.setdefault(canonical(alias), set()).add(tag)
    for alias, tags in aliases.items():
        if len(tags) == 1:
            lookup.setdefault(alias, NAMES[kind][next(iter(tags))])
    return lookup


CHARACTER_NAMES = name_lookup("characters")
SERIES_NAMES = name_lookup("series")
# Derived Danbooru mappings must not become evidence for the original source profiles.
REFERENCE_PROFILES = [rows for profile, rows in CHARACTERS.items() if profile != 'danbooru']
KNOWN_SERIES = set(SERIES_NAMES) | {
    canonical(row["copyright"]) for rows in REFERENCE_PROFILES for row in rows if row["copyright"]}
IDENTITY_SERIES = {}
for rows in REFERENCE_PROFILES:
    for row in rows:
        if row["copyright"]:
            IDENTITY_SERIES.setdefault(canonical(row["identity"][0]), set()).add(canonical(row["copyright"]))
SERIES = {}
CHARACTER_INDEX = {}
for profile, rows in CHARACTERS.items():
    series = {}
    profile_names = NAMES.get(profile + '_characters', {})
    profile_series = NAMES.get(profile + '_series', {})
    snapshot = profile == 'danbooru'
    char_lookup = NAMES['characters'] if snapshot else CHARACTER_NAMES
    series_lookup = NAMES['series'] if snapshot else SERIES_NAMES
    for row in rows:
        tag = canonical(row['identity'][0])
        name = profile_names.get(tag) or char_lookup.get(canonical(row["id"])) or char_lookup.get(tag)
        row["zh"] = name["zh"] if name else row['identity'][0]
        row["name_status"] = name["status"] if name else "缺少中文名"
        row["name_source"] = name["source"] if name else ""
        aliases = name["aliases"] if name else []
        row["aliases"] = list(dict.fromkeys([*row.get('aliases', []), *aliases]))
        series_tag = canonical(row["copyright"])
        if not series_tag and not snapshot:
            known = IDENTITY_SERIES.get(canonical(row["identity"][0]), set())
            if len(known) == 1:
                series_tag = next(iter(known))
                row["series_source"] = "与已收录人物表的规范角色标签精确匹配"
        if not series_tag and not snapshot:
            suffix = re.search(r"_\(([^()]*)\)$", canonical(row["identity"][0]))
            if suffix and suffix[1] in KNOWN_SERIES:
                series_tag = suffix[1]
                row["series_source"] = "规范角色标签后缀，与已知作品标签精确匹配"
        row["series_id"] = series_tag or "__unknown__"
        series_name = profile_series.get(row['series_id']) or series_lookup.get(row["series_id"])
        row["series_zh"] = series_name["zh"] if series_name else (
            "系列待补充" if not series_tag else series_tag)
        row['series_name_status'] = series_name['status'] if series_name else '缺少中文名'
        row["_search"] = canonical(" ".join([row["name"], row["id"], row["zh"], row["copyright"],
            row["series_zh"], series_tag, *row["aliases"], *row["tags"]]))
        item = series.setdefault(row["series_id"], {"id": row["series_id"], "label": row["series_zh"],
            "original": row["copyright"] or series_tag, "count": 0, "aliases": series_name["aliases"] if series_name else [],
            "name_status": row['series_name_status'], "name_source": series_name['source'] if series_name else ''})
        item["count"] += 1
    rows.sort(key=lambda r: (r["name_status"] == "缺少中文名", r["zh"], r["id"]))
    SERIES[profile] = sorted(series.values(), key=lambda r: (r['name_status'] == '缺少中文名', r["label"]))
    CHARACTER_INDEX[profile] = {r["id"]: r for r in rows}


def public_character(row):
    return {k: v for k, v in row.items() if not k.startswith("_")} | {'trigger_tags': row['identity']}


def character_display(row):
    return render_character_name(row, SERIES_NAMES, NAME_DISPLAY)


for _profile, _rows in CHARACTERS.items():
    _display_groups = {}
    for _row in _rows:
        _row['display'] = character_display(_row)
        _display_groups.setdefault((_row['series_id'], _row['display']), []).append(_row)
    for _group in _display_groups.values():
        if len(_group) > 1:
            for _row in _group:
                _row['display'] += '（' + _row['identity'][0] + '）'
    for _series in SERIES[_profile]:
        _series['display'] = (_series['id'] if _series['name_status'] == '缺少中文名' and _series['id'] != '__unknown__'
                              else display_name(_series['label'], _series['id']))
    _series_display = {item['id']: item['display'] for item in SERIES[_profile]}
    for _row in _rows:
        _row['series_display'] = _series_display[_row['series_id']]
        _row['_search'] += ' ' + canonical(_row['display'])


def parse_selection(value):
    data = json.loads(value or '{}')
    if not isinstance(data, dict) or data.get("version") != 3 or not isinstance(data.get("fields"), dict):
        raise ValueError("选择配置格式错误")
    if any(not isinstance(field, dict) for field in data["fields"].values()):
        raise ValueError("分类选择配置必须是对象")
    if data.get('random_mode', 'partial') not in CONFIG['mode_labels']:
        raise ValueError('未知随机模式')
    return data


def default_selection(module):
    state = {"version": 3, "random_mode": "manual", "outfit_mode": "ensemble", "scene_mode": "outdoor", "fields": {
        c['id']: {"mode": "off"} for c in CATALOG['categories'] if c['module'] == module}}
    if module in CONFIG['cast_modes']:
        state['cast'] = next(iter(CONFIG['cast_modes'][module]))
    if module == 'style':
        state.update(artist_source='anima', artist={'mode': 'off', 'id': ''}, artist_states={},
                     artist_weights=CONFIG['artist_weights_default'])
    return state


def artist_state(state):
    source = state.get('artist_source', 'anima')
    if source not in ARTISTS:
        raise ValueError('未知画师来源')
    selected = state.get('artist', {'mode': 'off', 'id': ''})
    if not isinstance(selected, dict):
        raise ValueError('画师选择配置必须是对象')
    return source, selected, effective_mode(state, selected)


def artist_pool(source, query=''):
    if source not in ARTISTS:
        raise ValueError('未知画师来源')
    tokens = [canonical(t) for t in re.split(r'[,，]+', query) if t.strip()]
    return [row for row in ARTISTS[source] if all(token in canonical(row['label']) for token in tokens)]


def select_artists(state):
    source, selected, mode = artist_state(state)
    if mode == 'off':
        return source, []
    if mode == 'fixed':
        row = ARTIST_INDEX[source].get(selected.get('id'))
        if row is None:
            raise ValueError('请选择当前来源中的画师')
        return source, [row]

    text = state.get('artist_weights', CONFIG['artist_weights_default'])
    weights = [s.strip() for s in re.split('[,，]', text)] if isinstance(text, str) else []
    if not weights or any(not re.fullmatch(r'-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)', w) for w in weights):
        raise ValueError('画师权重须为逗号分隔的数字，例如 0.6,0.3,0.2')
    pool = ARTISTS[source]
    if len(weights) > len(pool):
        raise ValueError(f'画师权重数量超过当前来源人数（{len(pool)}）')
    rows = secrets.SystemRandom().sample(pool, len(weights))
    # Catalogue prompts already have the source-specific prefix and escaped parentheses.
    return source, [row | {'weight': weight, 'prompt': f"({row['prompt']}:{weight})"}
                    for row, weight in zip(rows, weights)]


def module_selection(module, selection):
    return normalize_cast(module, parse_selection(selection), CONFIG['cast_modes'])


def active_fields(module, state):
    branch = state.get('scene_mode', 'outdoor') if module == 'scene' else state.get('outfit_mode', 'ensemble')
    if module == 'clothing' and branch not in CONFIG['outfit_modes']:
        raise ValueError('未知穿搭方式')
    if module == 'scene' and branch not in CONFIG['scene_modes']:
        raise ValueError('未知场景类型')
    active = {c['id'] for c in CATALOG['categories'] if c['module'] == module and (not c.get('branch') or c['branch'] == branch)}
    if module in CONFIG['cast_modes']:
        cast = state['cast']
        active = {k for k in active if allows(CATEGORIES[k], cast) and any(allows(o, cast) for o in CATEGORIES[k]['options'])}
    for key in list(active):
        parent = CATEGORIES[key].get('color_for')
        if parent and (parent not in active or effective_mode(state, state['fields'].get(parent, {})) == 'off'):
            active.remove(key)
        elif parent:
            field = state['fields'].get(parent, {})
            if effective_mode(state, field) == 'fixed':
                selected = [o for o in CATEGORIES[parent]['options'] if o['id'] in field.get('ids', [])]
                if selected and all(o.get('color_exempt') for o in selected):
                    active.remove(key)
    return active


def effective_mode(state, field):
    mode = field.get('mode', 'off')
    if mode not in ('off', 'fixed', 'random'):
        raise ValueError('未知字段选择模式')
    global_mode = state.get('random_mode', 'partial')
    if global_mode == 'full' or (global_mode == 'partial' and mode != 'fixed'):
        return 'random'
    return mode


def field_mode(state, category):
    field = state['fields'].get(category['id'], {})
    mode = effective_mode(state, field)
    # A pin saved for another cast stays stored, but is unset in this cast.
    if mode == 'fixed' and state.get('random_mode') == 'partial' and 'cast' in state:
        if not any(o['id'] in field.get('ids', []) and allows(o, state['cast']) for o in category['options']):
            return 'random'
    return mode


def has_random(module, selection, enabled=True):
    if not enabled:
        return False
    module, state = module_selection(module, selection)
    active = active_fields(module, state)
    return ((module == 'style' and artist_state(state)[2] == 'random') or
            any(field_mode(state, CATEGORIES[key]) == "random" for key in active))


def select_tags(module, selection, enabled=True):
    if not enabled:
        return "", {"module": module, "selected": {}}
    module, state = module_selection(module, selection)
    active = active_fields(module, state)
    chosen, tags = {}, []
    random = secrets.SystemRandom()
    # Use catalogue order, so output order is independent of click/clipboard order.
    unknown = state['fields'].keys() - CATEGORIES.keys()
    if unknown:
        raise ValueError('分类不存在：' + ', '.join(sorted(unknown)))
    for key in CATEGORIES:
        field = state['fields'].get(key)
        if field is None:
            if key not in active:
                continue
            field = {}
        category = CATEGORIES.get(key)
        if not category or category["module"] != module:
            raise ValueError(f"分类不存在或不属于当前节点：{key}")
        mode = field_mode(state, category)
        if mode == "off" or key not in active:
            continue
        if mode == "fixed":
            wanted = field.get("ids", [])
            if not isinstance(wanted, list) or any(not isinstance(k, str) for k in wanted):
                raise ValueError("固定选项必须是字符串数组")
            lookup = {o["id"]: o for o in category["options"]}
            if set(wanted) - lookup.keys():
                raise ValueError(f"{category['label']} 的固定选项已失效，请重新选择")
            selected = [lookup[k] for k in dict.fromkeys(wanted) if allows(lookup[k], state.get('cast'))]
            if not selected:
                continue
        elif mode == "random":
            # Search only locates menu items; it never silently narrows the random pool.
            pool = category['options']
            if module in CONFIG['cast_modes']:
                pool = [o for o in pool if allows(o, state['cast'])]
            if key.startswith('hair_detail_') or key == 'prop_2' or key == 'hand_action_2':
                used = {tuple(o['tags']) for prior, items in chosen.items()
                        if prior.rsplit('_', 1)[0] == key.rsplit('_', 1)[0] for o in items}
                pool = [o for o in pool if tuple(o['tags']) not in used] or pool
            selected = [random.choice(pool)]
        else:
            raise ValueError(f"未知选择模式：{mode}")
        chosen[key] = selected
        if not category.get('color_for'):
            tags.extend(t for item in selected for t in item["tags"])
    for key, selected in chosen.items():
        target = CATEGORIES[key].get('color_for')
        if not target or target not in chosen:
            continue
        if all(item.get('color_exempt') for item in chosen[target]):
            continue
        base_tags = [canonical(t) for item in chosen[target] for t in item['tags']]
        nouns = CONFIG['color_nouns'].get(target, [])
        noun = next((n for n in nouns if any(t == n or t.endswith('_' + n) for t in base_tags)), None)
        noun = noun or {'footwear': 'footwear', 'hat': 'headwear'}.get(target, 'clothes')
        tags.extend(color + '_' + noun for item in selected for color in item['tags'])
    report = {"module": module, "selected": chosen}
    if module in CONFIG['cast_modes']:
        report['cast'] = state['cast']
        if tags or state.get('cast_selected'):
            tags = cast_tags(state['cast']) + tags
    prompt = prompt_tags(tags)
    if module == 'style':
        source, artists = select_artists(state)
        report.update(artist_source=source, artists=artists, artist=artists[0] if artists else {})
        prompt = ', '.join(filter(None, [*(row['prompt'] for row in artists), prompt]))
    return prompt, report


def default_person():
    character = default_character() | {'mode': 'off', 'series_mode': 'off'}
    return default_selection('appearance') | {'profile': 'anima', 'appearance_enabled': False,
        'full_appearance': False, 'full_clothing': False,
        'character': character, 'profile_states': {}}


def person_character_state(state):
    profile = state.get('profile', 'anima')
    if profile not in CONFIG['profile_labels']:
        raise ValueError('未知角色来源')
    char = default_character() | state.get('character', {})
    char['mode'] = effective_mode(state, {'mode': char['mode']})
    return profile, char


def person_has_random(selection, enabled=True):
    if not enabled:
        return False
    state = parse_selection(selection)
    profile, char = person_character_state(state)
    return (profile != 'original' and char['mode'] == 'random') or (
        (profile == 'original' or state.get('appearance_enabled', False)) and has_random('appearance', selection))


def select_person(selection, enabled=True):
    if not enabled:
        return '', '', '', {}
    state = parse_selection(selection)
    profile, char = person_character_state(state)
    identity_tags, traits, clothing, row = [], [], [], {}
    if profile != 'original' and char['mode'] != 'off':
        series_mode = char.get('series_mode', 'fixed' if char['series'] else 'off')
        series_mode = effective_mode(state, {'mode': series_mode})
        if series_mode == 'off' or (series_mode == 'random' and char['mode'] == 'fixed'):
            char['series'] = ''
        elif series_mode == 'random' and char['mode'] == 'random':
            candidates = character_pool(profile, char['query'], gender=char['gender'])
            available = sorted({r['series_id'] for r in candidates})
            if not available:
                raise ValueError('没有符合筛选条件的角色')
            char['series'] = secrets.SystemRandom().choice(available)
        _, _, _, row = select_character(profile, json.dumps(char))
        identity_tags = row['identity']
        if state.get('full_appearance', False):
            traits.extend(row.get('appearance_tags', []))
        if state.get('full_clothing', False):
            clothing.extend(row.get('clothing_tags', []))
    selected = {}
    if profile == 'original' or state.get('appearance_enabled', False):
        _, detail = select_tags('appearance', selection)
        selected = detail['selected']
        traits.extend(t for items in selected.values() for o in items for t in o['tags'])
    identity = prompt_tags(identity_tags)
    appearance = prompt_tags(traits)
    report = {'module': 'character', 'profile': profile, 'character': row, 'selected': selected,
              'full_appearance': bool(state.get('full_appearance') and row.get('appearance_tags')),
              'full_clothing': bool(state.get('full_clothing') and row.get('clothing_tags')),
              'clothing_prompt': prompt_tags(clothing)}
    return prompt_tags(identity_tags + traits + clothing), identity, appearance, report


def character_pool(profile, query="", series="", gender=""):
    if profile not in CONFIG["profiles"]:
        raise ValueError("未知角色资料库")
    return [r for r in CHARACTERS[profile] if matches(r, query)
            and (not series or r["series_id"] == canonical(series))
            and (not gender or gender in r["tags"])]


def default_character():
    return dict(CONFIG["character_defaults"])


def parse_character(selection):
    data = json.loads(selection)
    if not isinstance(data, dict) or data.get("version") != 2:
        raise ValueError("角色选择配置格式错误")
    return default_character() | data


def select_character(profile, selection, enabled=True):
    if not enabled:
        return "", "", "", {}
    state = parse_character(selection)
    pool = character_pool(profile, state["query"], state["series"], state["gender"])
    if state["mode"] == "fixed":
        row = CHARACTER_INDEX[profile].get(state["selected_id"])
        if row is None or row not in pool:
            raise ValueError("请选择当前系列中的角色")
    elif state["mode"] == "random":
        if not pool:
            raise ValueError("没有符合筛选条件的角色")
        row = secrets.SystemRandom().choice(pool)
    elif state["mode"] == "off":
        return "", "", "", {}
    else:
        raise ValueError("未知角色选择模式")
    identity = prompt_tags(row["identity"])
    traits = prompt_tags(row["tags"])
    return identity, identity, traits, public_character(row)
