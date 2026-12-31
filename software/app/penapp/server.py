"""The small web server between the window and the app. It answers this computer only."""

from __future__ import annotations

import asyncio
import hmac
import json
import logging
from pathlib import Path
from urllib.parse import quote

from aiohttp import WSMsgType, web

from .app import App
from .engine import work
from .page import Unreadable
from .run import OutOfOrder, Refused

log = logging.getLogger("penapp.server")

WEB = Path(__file__).resolve().parents[1] / "web"
BIGGEST_FILE = 64 * 1024 * 1024
AT_MOST_EVERY = 0.05  # seconds between two states sent to a window


@web.middleware
async def only_from_here(request: web.Request, handler):
    """Refuse other websites: a page elsewhere may not steer the printer through this browser."""
    port = request.transport.get_extra_info("sockname")[1]
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    origin = request.headers.get("Origin")
    if request.host not in hosts or (origin and origin.partition("://")[2] not in hosts):
        raise web.HTTPForbidden()
    return await handler(request)


def only_with(key: str):
    """Refuse everyone but the window that was given this key; it comes as a cookie with every request."""

    @web.middleware
    async def middleware(request: web.Request, handler):
        if not hmac.compare_digest(request.cookies.get("key", "").encode(), key.encode()):
            raise web.HTTPForbidden()
        return await handler(request)

    return middleware


async def nothing_from_elsewhere(_request, response) -> None:
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"


@web.middleware
async def in_words(request: web.Request, handler):
    try:
        return await handler(request)
    except (Refused, Unreadable) as error:
        return web.json_response({"words": str(error)}, status=409)
    except OutOfOrder:
        return web.json_response({"words": ""}, status=409)
    except (KeyError, TypeError, ValueError):
        return web.json_response({"words": "That didn’t work"}, status=400)


def serve(app: App, key: str = "") -> web.Application:
    guards = [only_from_here, *([only_with(key)] if key else [])]
    site = web.Application(middlewares=[*guards, in_words], client_max_size=BIGGEST_FILE)
    site.on_response_prepare.append(nothing_from_elsewhere)
    routes = web.RouteTableDef()
    done = lambda: web.json_response({})

    @routes.get("/")
    async def index(_):
        return web.FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})

    @routes.get("/api/machine")
    async def machine(_):
        return web.json_response(app.machine())

    @routes.get("/api/drawing")
    async def drawing(_):
        return web.Response(body=await work(app.drawing), content_type="application/octet-stream")

    @routes.get("/api/program")
    async def program(_):
        body = await work(app.program)
        if body is None:
            raise web.HTTPNotFound()
        return web.Response(body=body, content_type="application/octet-stream")

    @routes.get("/api/file")
    async def file(_):
        name, body = await work(app.file)
        there = f"attachment; filename*=UTF-8''{quote(name)}.gcode.3mf"
        return web.Response(body=body, content_type="application/octet-stream", headers={"Content-Disposition": there})

    @routes.get("/api/film")
    async def film(_):
        """The one of the page that has just been written."""
        if not app.lapse or app.lapse.state != "ready":
            raise web.HTTPNotFound()
        return web.FileResponse(app.lapse.out, headers={"Cache-Control": "no-store"})

    @routes.post("/api/film/{what}")
    async def film_do(request):
        what = request.match_info["what"]
        if what == "show":
            app.show_film()
        elif what in ("on", "off"):
            app.film_on(what == "on")
        else:
            raise web.HTTPNotFound()
        return done()

    @routes.post("/api/printer")
    async def printer(request):
        body = await request.json()
        await app.choose(str(body["serial"]), str(body.get("host", "")), str(body.get("code", "")))
        return done()

    @routes.post("/api/mount")
    async def mount(request):
        body = await request.json()
        app.mount_on(str(body["serial"]), str(body["mount"]))
        return done()

    @routes.post("/api/page/file")
    async def page_file(request):
        async for part in await request.multipart():
            if part.filename:
                await app.open_file(part.filename, await part.read())
                break
        return done()

    @routes.post("/api/page/letter")
    async def page_letter(request):
        body = await request.json()
        await app.write_letter(str(body["text"]), dict(body.get("options") or {}))
        return done()

    @routes.get("/api/blanks")
    async def blanks(_):
        return web.json_response(await work(app.blanks))

    @routes.post("/api/page/fill")
    async def page_fill(request):
        await app.fill(dict((await request.json())["answers"]))
        return done()

    @routes.post("/api/page/test")
    async def page_test(request):
        body = await request.json()
        await app.open_test(str(body["which"]), [str(p) for p in body["pens"]])
        return done()

    @routes.post("/api/pen/{what}")
    async def pen(request):
        what, body = request.match_info["what"], await request.json()
        if what == "write":
            told = {k: str(body[k]) for k in ("name", "kind", "color")}
            press = None if body["press"] is None else float(body["press"])
            return web.json_response({"id": app.write_down(str(body["id"]), barrel=float(body["barrel"]), press=press, **told)})
        if what == "remove":
            app.remove_pen(str(body["id"]))
        elif what == "measure":
            app.measure(str(body["id"]), **{k: float(body[k]) for k in ("left", "top", "highest", "barrel")})
        elif what == "read":
            app.read_test({str(pen): dict(answers) for pen, answers in dict(body["answers"]).items()})
        else:
            raise web.HTTPNotFound()
        return done()

    @routes.get("/api/pen/test")
    async def pen_test(_):
        return web.json_response(await work(app.test_to_read))

    @routes.post("/api/page/set")
    async def page_set(request):
        if app.locked:
            raise Refused("A page is being written")
        body = await request.json()
        if "sheet" in body:
            await app.turn_to(int(body.pop("sheet")))
        if body and app.page.drawn:
            app.page.set(**body)
        return done()

    @routes.post("/api/page/clear")
    async def page_clear(_):
        if app.locked:
            raise Refused("A page is being written")
        app.page.clear()
        return done()

    @routes.post("/api/run/{what}")
    async def run(request):
        what = request.match_info["what"]
        body = await request.json() if request.can_read_body else {}
        if what == "begin":
            app.begin()
        elif what == "next":
            await app.begin_next()
        elif what == "home":
            await app.home_first()
        elif what == "answer":
            await app.answer(str(body["step"]))
        elif what == "again":
            await app.again(int(body["stroke"]))
        elif what == "stop":
            await app.stop(str(body.get("why", "")))
        elif what in ("pause", "resume", "leave"):
            await getattr(app, what)()
        else:
            raise web.HTTPNotFound()
        return done()

    @routes.post("/api/practice")
    async def practice(request):
        if not app.practice:
            raise web.HTTPNotFound()
        body = await request.json()
        if "off" in body:
            app.practice.switch_off(float(body["off"]))
        if "cut" in body:
            app.practice.cut_link(float(body["cut"]))
        if "fault" in body:
            app.practice.machine.fault()
        if "speed" in body:
            app.clock.speed = min(max(float(body["speed"]), 0.25), 60)
            app.changed()
        return done()

    @routes.get("/api/live")
    async def live(request):
        """The state now, and again whenever it changes."""
        socket = web.WebSocketResponse(heartbeat=20)
        await socket.prepare(request)
        news = asyncio.Event()
        news.set()
        app.listeners.add(news.set)

        async def tell() -> None:
            while True:
                # Also without news now and then: the estimate moves by itself.
                try:
                    await asyncio.wait_for(news.wait(), 1.0)
                except asyncio.TimeoutError:
                    pass
                news.clear()
                await socket.send_str(json.dumps(app.snapshot()))
                await asyncio.sleep(AT_MOST_EVERY)

        teller = asyncio.create_task(tell())
        try:
            async for message in socket:
                if message.type == WSMsgType.ERROR:
                    break
        finally:
            app.listeners.discard(news.set)
            teller.cancel()
        return socket

    site.add_routes(routes)
    site.router.add_static("/", WEB)

    async def life(_):
        await app.open()
        yield
        await app.close()

    site.cleanup_ctx.append(life)
    return site
