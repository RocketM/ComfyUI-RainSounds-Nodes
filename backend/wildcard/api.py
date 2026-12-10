import json
from aiohttp import web
from .engine import (CONFIG, CATALOG, CATEGORIES, CHARACTERS, SERIES, CHARACTER_INDEX, LAYOUT,
                     character_pool, public_character, matches, select_tags)
from .engine import select_person
from .engine import ARTISTS, ARTIST_INDEX, artist_pool
from .composition import allows
from .formatting import finish_prompt

PROFILE_CAPABILITIES = {profile: {
    key: any(row.get(column) for row in rows)
    for key, column in (("full_appearance", "appearance_tags"), ("full_clothing", "clothing_tags"))
} for profile, rows in CHARACTERS.items()}


def page(request, rows):
    offset = max(0, int(request.query.get("offset", 0)))
    limit = max(1, min(CONFIG["max_page_size"], int(request.query.get("limit", CONFIG["page_size"]))))
    return {"total": len(rows), "offset": offset, "items": rows[offset:offset + limit]}


def register(routes):
    prefix = CONFIG['api_prefix']

    @routes.get(prefix + "/catalog")
    async def catalog(request):
        return web.json_response({"modules": CONFIG["modules"], "profiles": CONFIG["profiles"], "defaults": CONFIG["defaults"],
            "profile_capabilities": PROFILE_CAPABILITIES,
            "counts": {k: len(v) for k, v in CHARACTERS.items()},
            "page_size": CONFIG["page_size"], "genders": CONFIG["genders"], "outfit_modes": CONFIG["outfit_modes"],
            "mode_labels": CONFIG.get('mode_labels', {}), "scene_modes": CONFIG.get('scene_modes', {}),
            "profile_labels": CONFIG.get('profile_labels', {}), "layout": LAYOUT,
            "cast_modes": CONFIG["cast_modes"],
            "artist_sources": CONFIG.get('artist_sources', {}),
            "artist_counts": {key: len(ARTISTS[key]) for key in CONFIG["artist_sources"]},
            "artist_weights_default": CONFIG["artist_weights_default"],
            "categories": [c | {"count": len(c["options"]),
                "paths": sorted({tuple(o["path"]) for o in c["options"]})} for c in CATALOG["categories"]]})

    @routes.get(prefix + "/options")
    async def options(request):
        try:
            category = CATEGORIES[request.query["category"]]
            path = json.loads(request.query.get("path", "[]"))
            cast = request.query.get('cast')
            if cast is not None and cast not in CONFIG['cast_modes'].get(category['module'], {}):
                raise ValueError('参与者组合不属于当前节点')
            rows = [o for o in category["options"] if matches(o, request.query.get("q", ""))
                    and (cast is None or (allows(category, cast) and allows(o, cast)))
                    and o["path"][:len(path)] == path]
            return web.json_response(page(request, rows))
        except (KeyError, ValueError) as error:
            return web.json_response({"error": str(error)}, status=400)

    @routes.get(prefix + "/characters")
    async def characters(request):
        try:
            rows = character_pool(request.query.get("profile", "anima"), request.query.get("q", ""),
                                  request.query.get("series", ""), request.query.get("gender", ""))
            result = page(request, rows)
            result["items"] = [public_character(r) for r in result["items"]]
            return web.json_response(result)
        except ValueError as error:
            return web.json_response({"error": str(error)}, status=400)

    @routes.get(prefix + "/series")
    async def series(request):
        try:
            rows = [r for r in SERIES[request.query["profile"]] if matches(r, request.query.get("q", ""))]
            if 'id' in request.query:
                rows = [r for r in rows if r['id'] == request.query['id']]
            return web.json_response(page(request, rows))
        except (KeyError, ValueError) as error:
            return web.json_response({"error": str(error)}, status=400)

    @routes.get(prefix + "/artists")
    async def artists(request):
        try:
            rows = artist_pool(request.query.get('source', 'anima'), request.query.get('q', ''))
            return web.json_response(page(request, rows))
        except ValueError as error:
            return web.json_response({'error': str(error)}, status=400)

    @routes.get(prefix + "/artist")
    async def artist(request):
        try:
            return web.json_response(ARTIST_INDEX[request.query['source']][request.query['id']])
        except KeyError:
            return web.json_response({'error': '画师记录不存在'}, status=404)

    @routes.get(prefix + "/character")
    async def character(request):
        try:
            row = CHARACTER_INDEX[request.query["profile"]][request.query["id"]]
            return web.json_response(public_character(row))
        except KeyError:
            return web.json_response({"error": "角色记录不存在"}, status=404)

    @routes.post(prefix + "/preview")
    async def preview(request):
        try:
            data = await request.json()
            if data.get('module') == 'character':
                prompt, _, _, report = select_person(data['selection'], data.get('enabled', True))
            else:
                prompt, report = select_tags(data["module"], data["selection"], data.get("enabled", True))
            return web.json_response({"prompt": finish_prompt(prompt), "report": report})
        except (ValueError, KeyError, TypeError) as error:
            return web.json_response({"error": str(error)}, status=400)
