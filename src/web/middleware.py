from aiohttp import web
from pydantic import ValidationError

from auto_clip import auto_clip

dashboard = web.AppKey("dashboard", object)
json_body = web.RequestKey("body", dict)


@web.middleware
async def check_origin(request, handler):
    server = request.app[dashboard]
    if (
        "http://" + request.host != server.origin
        or request.headers.get("Origin", server.origin) != server.origin
    ):
        raise web.HTTPForbidden()
    return await handler(request)


@web.middleware
async def validate_write(request, handler):
    if request.method not in ("PATCH", "POST") or request.match_info.http_exception is not None:
        return await handler(request)
    if auto_clip.closing:
        raise web.HTTPServiceUnavailable()
    try:
        body = await request.json()
        if not isinstance(body, dict):
            raise ValueError("JSON")
        request[json_body] = body
        return await handler(request)
    except ValidationError as exc:
        return web.json_response({"error": str(exc.errors()[0]["loc"])}, status=400)
    except (ValueError, TypeError, KeyError, OverflowError, UnicodeError):
        return web.json_response({"error": "Invalid value"}, status=400)
    except (OSError, RuntimeError) as exc:
        return web.json_response({"error": str(exc)}, status=409)
