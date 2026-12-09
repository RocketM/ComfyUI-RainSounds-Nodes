"""Offline catalogue, Chinese display names and OS-backed random selection."""
import json
import html
import re
import secrets
import gzip
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def load_json(relative_path):
    path = ROOT / relative_path
    if path.suffix == '.gz':
        with gzip.open(path, 'rt', encoding='utf-8') as stream:
            return json.load(stream)
    return json.loads(path.read_text(encoding="utf-8"))


def load_data(key):
    return load_json(CONFIG[key])


def load_characters():
    if 'character_files' in CONFIG:
        return {profile: load_json(path) for profile, path in CONFIG['character_files'].items()}
    return load_data('character_file')


CATALOG = load_data("catalog_file")
CHARACTERS = load_characters()
NAMES = load_data("names_file")
LAYOUT = load_data("ui_file")
CATEGORIES = {c["id"]: c for c in CATALOG["categories"]}
ARTISTS = load_data('artist_file')
ARTIST_INDEX = {source: {row['id']: row for row in rows} for source, rows in ARTISTS.items()}


def canonical(tag):
    return html.unescape(tag).strip().replace("\\(", "(").replace("\\)", ")").replace(" ", "_").lower()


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
KNOWN_SERIES = set(SERIES_NAMES) | {
    canonical(row["copyright"]) for rows in CHARACTERS.values() for row in rows if row["copyright"]}
IDENTITY_SERIES = {}
for rows in CHARACTERS.values():
    for row in rows:
        if row["copyright"]:
            IDENTITY_SERIES.setdefault(canonical(row["identity"][0]), set()).add(canonical(row["copyright"]))
SERIES = {}
CHARACTER_INDEX = {}
for profile, rows in CHARACTERS.items():
    series = {}
    profile_names = NAMES.get(profile + '_characters', {})
    profile_series = NAMES.get(profile + '_series', {})
    for row in rows:
        tag = canonical(row['identity'][0])
        name = profile_names.get(tag) or CHARACTER_NAMES.get(canonical(row["id"])) or CHARACTER_NAMES.get(tag)
        row["zh"] = name["zh"] if name else row['identity'][0]
        row["name_status"] = name["status"] if name else "缺少中文名"
        row["name_source"] = name["source"] if name else ""
        row["aliases"] = name["aliases"] if name else []
        series_tag = canonical(row["copyright"])
        if not series_tag:
            known = IDENTITY_SERIES.get(canonical(row["identity"][0]), set())
            if len(known) == 1:
                series_tag = next(iter(known))
                row["series_source"] = "与已收录人物表的规范角色标签精确匹配"
        if not series_tag:
            suffix = re.search(r"_\(([^()]*)\)$", canonical(row["identity"][0]))
            if suffix and suffix[1] in KNOWN_SERIES:
                series_tag = suffix[1]
                row["series_source"] = "规范角色标签后缀，与已知作品标签精确匹配"
        row["series_id"] = series_tag or "__unknown__"
        series_name = profile_series.get(row['series_id']) or SERIES_NAMES.get(row["series_id"])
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


def display_name(label, fallback):
    """A known name may contain only letters/digits; missing names use the original tag."""
    label = re.sub(r'^待校对\s*[·：:]?\s*', '', label).strip()
    label = re.sub(r'[（(][^（）()]*[A-Za-z][^（）()]*[)）]', '', label).strip()
    return label or fallback


for _profile, _rows in CHARACTERS.items():
    for _row in _rows:
        _label = _row['zh']
        for _suffix in (_row['series_zh'], _row['copyright']):
            _label = _label.removesuffix('（' + _suffix + '）').removesuffix('(' + _suffix + ')')
        _row['display'] = (display_name(_label, _row['identity'][0])
                           if _row['name_status'] != '缺少中文名' else _row['identity'][0])
    for _series in SERIES[_profile]:
        _series['display'] = (_series['id'] if _series['name_status'] == '缺少中文名' and _series['id'] != '__unknown__'
                              else display_name(_series['label'], _series['id']))
    _series_display = {item['id']: item['display'] for item in SERIES[_profile]}
    for _row in _rows:
        _row['series_display'] = _series_display[_row['series_id']]
        _row['_search'] += ' ' + canonical(_row['display'])


def parse_selection(value):
    data = json.loads(value or '{"version":1,"fields":{}}')
    if not isinstance(data, dict) or data.get("version") != 3 or not isinstance(data.get("fields"), dict):
        raise ValueError("选择配置格式错误")
    if any(not isinstance(field, dict) for field in data["fields"].values()):
        raise ValueError("分类选择配置必须是对象")
    if data.get('random_mode', 'partial') not in CONFIG['mode_labels']:
        raise ValueError('未知随机模式')
    data['fields'].pop('subject', None)
    return data


def default_selection(module):
    state = {"version": 3, "random_mode": "manual", "outfit_mode": "ensemble", "scene_mode": "outdoor", "fields": {
        c['id']: {"mode": "off"} for c in CATALOG['categories'] if c['module'] == module}}
    if module == 'style':
        state.update(artist_source='anima', artist={'mode': 'off', 'id': ''}, artist_states={})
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


def select_artist(state):
    source, selected, mode = artist_state(state)
    if mode == 'off':
        return source, {}
    if mode == 'fixed':
        row = ARTIST_INDEX[source].get(selected.get('id'))
        if row is None:
            raise ValueError('请选择当前来源中的画师')
        return source, row
    pool = ARTISTS[source]
    if not pool:
        raise ValueError('当前来源没有画师记录')
    return source, secrets.SystemRandom().choice(pool)


def active_fields(module, state):
    branch = state.get('scene_mode', 'outdoor') if module == 'scene' else state.get('outfit_mode', 'ensemble')
    if module == 'clothing' and branch not in CONFIG['outfit_modes']:
        raise ValueError('未知穿搭方式')
    if module == 'scene' and branch not in CONFIG['scene_modes']:
        raise ValueError('未知场景类型')
    active = {c['id'] for c in CATALOG['categories'] if c['module'] == module and (not c.get('branch') or c['branch'] == branch)}
    for key in list(active):
        parent = CATEGORIES[key].get('color_for')
        if parent and (parent not in active or effective_mode(state, state['fields'].get(parent, {})) == 'off'):
            active.remove(key)
    return active


def effective_mode(state, field):
    mode = field.get('mode', 'off')
    if mode not in ('off', 'fixed', 'random'):
        raise ValueError('未知字段选择模式')
    if mode == 'off':
        return 'off'
    global_mode = state.get('random_mode', 'partial')
    if global_mode == 'full':
        return 'random'
    if global_mode == 'manual' and mode == 'random':
        return 'off'
    return mode


def has_random(module, selection, enabled=True):
    if not enabled:
        return False
    state = parse_selection(selection)
    active = active_fields(module, state)
    return ((module == 'style' and artist_state(state)[2] == 'random') or
            any(key in active and effective_mode(state, f) == "random" for key, f in state["fields"].items()))


def select_tags(module, selection, enabled=True):
    if not enabled:
        return "", {"module": module, "selected": {}}
    state = parse_selection(selection)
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
            continue
        category = CATEGORIES.get(key)
        if not category or category["module"] != module:
            raise ValueError(f"分类不存在或不属于当前节点：{key}")
        mode = effective_mode(state, field)
        if mode == "off" or key not in active:
            continue
        if mode == "fixed":
            wanted = field.get("ids", [])
            if not isinstance(wanted, list) or any(not isinstance(k, str) for k in wanted):
                raise ValueError("固定选项必须是字符串数组")
            lookup = {o["id"]: o for o in category["options"]}
            if set(wanted) - lookup.keys():
                raise ValueError(f"{category['label']} 的固定选项已失效，请重新选择")
            selected = [lookup[k] for k in dict.fromkeys(wanted)]
        elif mode == "random":
            # Search only locates menu items; it never silently narrows the random pool.
            pool = category['options']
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
        base_tags = [canonical(t) for item in chosen[target] for t in item['tags']]
        nouns = {
            'top': ['shirt', 'sweater', 'hoodie', 'cardigan', 'vest', 'jacket', 'tank_top'],
            'bottom': ['skirt', 'pants', 'shorts', 'jeans', 'hakama'], 'dress': ['dress', 'overalls', 'jumpsuit'],
            'outerwear': ['coat', 'jacket', 'cape', 'cardigan', 'hoodie'],
            'socks': ['thighhighs', 'pantyhose', 'socks', 'kneehighs', 'leg_warmers'],
            'footwear': ['footwear'], 'hat': ['headwear'],
        }.get(target, [])
        noun = next((n for n in nouns if any(t == n or t.endswith('_' + n) for t in base_tags)), None)
        noun = noun or {'footwear': 'footwear', 'hat': 'headwear'}.get(target, 'clothes')
        tags.extend(color + '_' + noun for item in selected for color in item['tags'])
    report = {"module": module, "selected": chosen}
    prompt = prompt_tags(tags)
    if module == 'style':
        source, artist = select_artist(state)
        report.update(artist_source=source, artist=artist)
        prompt = ', '.join(text for text in (artist.get('prompt', ''), prompt) if text)
    return prompt, report


def default_person():
    character = default_character() | {'mode': 'off', 'series_mode': 'off'}
    character.pop('include_traits', None)
    return default_selection('appearance') | {'profile': 'anima', 'appearance_enabled': False,
        'full_appearance': False, 'full_clothing': False,
        'character': character, 'profile_states': {}}


def person_character_state(state):
    profile = state.get('profile', 'anima')
    if profile not in CONFIG['profile_labels']:
        raise ValueError('未知角色来源')
    char = default_character() | state.get('character', {})
    # V3 no longer appends database appearance tags, including from older saved states.
    char['include_traits'] = False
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
        if series_mode == 'off':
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
              'full_appearance': bool(state.get('full_appearance', False)),
              'full_clothing': bool(state.get('full_clothing', False)),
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
    combined = prompt_tags(row["identity"] + (row["tags"] if state["include_traits"] else []))
    return combined, identity, traits, public_character(row)
