"""Compatibility for saved version 1/2 selections; new nodes use engine.py."""
import json
import secrets
from .engine import ROOT, matches, prompt_tags
CONFIG = json.loads((ROOT / "data/legacy-config.json").read_text(encoding="utf-8"))
CATALOG = json.loads((ROOT / CONFIG["catalog_file"]).read_text(encoding="utf-8"))
LAYOUT = json.loads((ROOT / CONFIG["ui_file"]).read_text(encoding="utf-8"))
CATEGORIES = {c["id"]: c for c in CATALOG["categories"]}

def parse_selection(value):
    data = json.loads(value or '{"version":1,"fields":{}}')
    if not isinstance(data, dict) or data.get("version") not in (1, 2) or not isinstance(data.get("fields"), dict):
        raise ValueError("选择配置格式错误")
    if any(not isinstance(field, dict) for field in data["fields"].values()):
        raise ValueError("分类选择配置必须是对象")
    return data

def default_selection(module):
    return {"version": 2, "outfit_mode": "ensemble", "fields": {
        key: {"mode": "random", "count": 1} for key in CONFIG["defaults"][module]}}

def active_fields(module, state):
    active = set()
    for group in LAYOUT[module]:
        if group.get("branch") and group["branch"] != state.get("outfit_mode", "ensemble"):
            continue
        if group.get("picker"):
            selected = state.get(group["picker"], group["default"])
            if selected not in group["fields"]:
                raise ValueError("服装子分类不属于当前分组")
            active.add(selected)
        else:
            active.update(group["fields"])
    return active

def has_random(module, selection, enabled=True):
    if not enabled:
        return False
    state = parse_selection(selection)
    active = active_fields(module, state)
    return any(key in active and f.get("mode") == "random" for key, f in state["fields"].items())

def select_tags(module, selection, enabled=True):
    if not enabled:
        return "", {"module": module, "selected": {}}
    state = parse_selection(selection)
    active = active_fields(module, state)
    chosen, tags = {}, []
    random = secrets.SystemRandom()
    for key, field in state["fields"].items():
        category = CATEGORIES.get(key)
        if not category or category["module"] != module:
            raise ValueError(f"分类不存在或不属于当前节点：{key}")
        mode = field.get("mode", "off")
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
            pool = [o for o in category["options"] if matches(o, field.get("query", ""))
                    and (not field.get("path") or o["path"][:len(field["path"])] == field["path"])
                    and (not field.get("pool") or o["id"] in field["pool"])]
            if not pool:
                raise ValueError(f"{category['label']} 的随机池为空，请清除筛选")
            count = int(field.get("count", 1))
            if count < 1 or count > len(pool):
                raise ValueError(f"{category['label']} 抽取数应为 1–{len(pool)}")
            selected = random.sample(pool, count)
        else:
            raise ValueError(f"未知选择模式：{mode}")
        chosen[key] = selected
        tags.extend(t for item in selected for t in item["tags"])
    return prompt_tags(tags), {"module": module, "selected": chosen}
