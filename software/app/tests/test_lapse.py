"""The time-lapse: a film when the camera is there, and never any harm to the page when it is not."""

import asyncio
import io
import logging

import av
import numpy as np
import pytest
from aiohttp.test_utils import TestClient, TestServer
from conftest import CODE, FAST, PracticePrinter, go
from PIL import Image
from test_app import LETTER, link_lost, one_page, opened, until, write

from penapp import film as cutting
from penapp.app import App
from penapp.clock import Clock
from penapp.film import HOLD, RATE, each, film
from penapp.printer import Camera
from penapp.printer.report import Report
from penapp.run import Refused
from penapp.server import serve


async def writing(folder, speed=FAST, **camera):
    """A page under way; `camera`: how the practice printer's is before that."""
    printer = PracticePrinter(Clock(speed))
    for name, value in camera.items():
        setattr(printer.camera, name, value)
    app = await opened(folder, printer)
    app.reveal = lambda path: app.shown.append(path)
    app.shown = []
    await app.open_file("a letter.txt", LETTER * 8)
    await app.page.planned()
    await write(app)
    return app


async def cut(app):
    await until(app, lambda: app.lapse.state in ("ready", "none"), 6000)


def seen(path):
    with av.open(str(path)) as file:
        video = file.streams.video[0]
        assert (video.codec_context.name, video.codec_context.pix_fmt, video.average_rate) == ("h264", "yuv420p", RATE)
        return [frame.to_ndarray(format="rgb24").astype(float) for frame in file.decode(video)]


def long(stops):
    """How many pictures the file of a film of so many stops has."""
    return stops * each(stops) + int(RATE * HOLD)


def pink(frame):
    """How much ink there is in a picture."""
    red, green, blue = np.moveaxis(frame, -1, 0)
    return int(((red - green > 60) & (blue - green > 30)).sum())


def test_a_film_of_a_page(tmp_path):
    async def main():
        app = await writing(tmp_path, FAST / 4)  # slow enough that a busy computer takes each picture at its moment
        stops = len(app.run.program.shots)
        assert stops >= 6
        await until(app, lambda: app.run.step == "done")
        await cut(app)
        assert app.snapshot()["lapse"] == {"on": True, "films": 1, "state": "ready", "words": "", "film": app.films()[0].name}
        frames = seen(app.films()[0])
        assert len(frames) == long(stops) and 4 <= len(frames) / RATE <= 7.5, "each stop for a while, and the last one for two seconds more"
        ink = [pink(f) for f in frames[each(stops) - 1 :: each(stops)][:stops]]  # each stop once it has come in
        assert ink[0] == 0 and all(b > 0.9 * a for a, b in zip(ink, ink[1:])) and ink[-1] > 100, "from the empty sheet to the whole page"
        assert "a letter" in app.films()[0].name and app.practice.machine.damage == []
        assert not any((tmp_path / "pages" / "lapse").iterdir()), "the single pictures are gone"
        app.show_film()
        assert app.shown == app.films()
        await app.leave()
        await app.page.planned()
        await app.begin_next()
        await write(app)
        await until(app, lambda: app.run.step == "done")
        await cut(app)
        assert len(app.films()) == 2, "every page has its own"
        assert pink(seen(app.films()[1])[0]) == 0
        await app.close()

    go(main())


def test_the_window_gets_the_film(tmp_path):
    async def main():
        app = App(tmp_path, practice=PracticePrinter(Clock(FAST)))
        shown = []
        app.reveal = shown.append
        async with TestClient(TestServer(serve(app))) as window:
            assert (await window.get("/api/film")).status == 404
            await app.open_file("a letter.txt", LETTER * 2)
            await app.page.planned()
            await write(app)
            await until(app, lambda: app.run.step == "done")
            await cut(app)
            answer = await window.get("/api/film")
            assert answer.status == 200 and answer.content_type == "video/mp4" and await answer.read() == app.films()[0].read_bytes()
            assert (await window.post("/api/film/show")).status == 200 and shown == app.films()
            await app.leave()
            assert (await window.post("/api/film/off")).status == 200 and not app.page.film
            assert (await window.post("/api/film/on")).status == 200 and app.page.film
            assert (await window.post("/api/film/burn")).status == 404

    go(main())


def test_no_camera_no_film_and_no_stops(tmp_path):
    async def main():
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        app.practice.camera.answers = False
        await app.open_file("a letter.txt", LETTER * 8)
        await app.page.planned()
        app.begin()
        assert app.run.program.shots
        await until(app, lambda: not app.run.program.shots)
        assert app.run.step == "board", "it is found out before anything is sent"
        assert app.page.program is app.run.program and app.run.timeline.total == app.run.program.seconds
        await write(app)
        await until(app, lambda: app.run.step == "done")
        await cut(app)
        assert app.lapse.words == "No time-lapse: the printer\u2019s camera didn\u2019t answer" and app.films() == []
        assert app.practice.machine.damage == [] and app.run.still_there, "it is no reason to home either"
        await app.leave()
        await app.page.planned()
        assert app.page.program.shots, "the next page tries again"
        await app.close()

    go(main())


def test_a_camera_that_is_lost_on_the_way(tmp_path):
    async def main():
        app = await writing(tmp_path)
        await until(app, lambda: len([s for s in app.lapse._pictures() if s]) == 2)
        app.practice.camera.answers = False
        app.practice.camera.cut()
        await until(app, lambda: app.run.step == "done")
        assert app.practice.machine.damage == [] and app.practice.commands.count("stop") == 0
        await cut(app)
        assert app.lapse.words == "No time-lapse: the camera was lost on the way" and app.films() == []
        await app.close()

    go(main())


def test_a_camera_that_comes_back(tmp_path):
    async def main():
        app = await writing(tmp_path)
        stops = len(app.run.program.shots)
        got = lambda: len([s for s in app.lapse._pictures() if s])
        await until(app, lambda: got() == 2)
        app.practice.camera.answers = False
        app.practice.camera.cut()
        layer = app.run.program.shots[stops // 2 + 1].layer
        await until(app, lambda: app.link.status.layer > layer)
        app.practice.camera.answers = True
        await until(app, lambda: app.run.step == "done")
        await cut(app)
        assert app.lapse.state == "ready" and "the camera was away" in app.lapse.words and str(stops) in app.lapse.words
        assert len(seen(app.films()[0])) in [long(n) for n in range(3, stops)]
        await app.close()

    go(main())


def test_a_page_that_is_stopped(tmp_path):
    async def main():
        app = await writing(tmp_path)
        await until(app, lambda: len([s for s in app.lapse._pictures() if s]) == 4)
        await app.stop()
        await until(app, lambda: app.run.over)
        await cut(app)
        assert app.lapse.snapshot() == {"state": "ready", "words": "", "film": app.films()[0].name}, "a film of as far as it got"
        assert len(seen(app.films()[0])) in (long(4), long(5))
        await app.again(app.run.snapshot()["stroke"])
        assert app.lapse.state == "taking" and app.run.program.shots
        await app.stop()
        assert not app.lapse.folder.exists(), "called off before it was sent: nothing is left of it"
        await app.page.planned()
        app.begin()
        for step in ("board", "empty"):
            await app.answer(step)
        await until(app, lambda: app.run.step == "pen")
        await app.stop()
        await until(app, lambda: app.run.over)
        await cut(app)
        assert app.lapse.snapshot() == {"state": "none", "words": "", "film": ""} and len(app.films()) == 1
        await app.close()

    go(main())


def test_the_switch(tmp_path):
    async def main():
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        await app.open_file("a letter.txt", LETTER * 8)
        app.film_on(False)
        await app.page.planned()
        assert app.page.program.shots == [] and app.page.snapshot()["forFilm"] == 0
        await write(app)
        with pytest.raises(Refused):
            app.film_on(True)
        await until(app, lambda: app.run.step == "done")
        assert app.lapse is None and app.practice.camera.sent == 0 and app.films() == [], "nobody even looks"
        await app.leave()
        await app.close()
        assert not App(tmp_path).page.film, "it is kept"
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        app.film_on(True)
        await app.open_file("a letter.txt", LETTER * 8)
        app.page.set(rehearsal=True)
        await app.page.planned()
        assert app.page.program.shots == [], "a rehearsal leaves nothing to see"
        await app.close()

    go(main())


def test_a_page_that_goes_on_while_the_app_is_closed(tmp_path):
    async def main():
        app = await writing(tmp_path)
        printer, stops = app.practice, len(app.run.program.shots)
        await until(app, lambda: len([s for s in app.lapse._pictures() if s]) == 3)
        await app.run.close()
        app.lapse.close()
        await app.link.close()
        printer.clock.speed = 5
        again = App(tmp_path, practice=printer)
        printer.open = lambda: asyncio.sleep(0)
        await again.open()
        assert again.lapse.folder == app.lapse.folder
        await until(again, lambda: again.run.step == "writing" and again.link.online)
        printer.clock.speed = FAST
        await until(again, lambda: again.run.step == "done")
        await cut(again)
        assert again.lapse.state == "ready" and len(seen(again.films()[0])) in [long(n) for n in range(stops - 2, stops + 1)]
        await again.close()

    go(main())


def test_a_lost_link_costs_a_few_pictures_only(tmp_path):
    async def main():
        app = await writing(tmp_path)
        await link_lost(app)
        await until(app, lambda: app.run.step == "done", 3000)
        await cut(app)
        assert app.practice.machine.damage == [] and app.lapse.state in ("ready", "none")
        await app.close()

    go(main())


def test_only_with_the_code_and_never_a_word_of_it(caplog):
    async def main():
        caplog.set_level(logging.DEBUG)
        printer = PracticePrinter(Clock(FAST))
        await printer.open()
        for code, there in ((CODE, True), ("wrong123", False)):
            got, camera = [], Camera("127.0.0.1", code, printer.clock, port=printer.camera.port)
            looking = asyncio.create_task(camera.look(got.append, lambda: None))
            while not got and camera.failed < 3:
                await asyncio.sleep(0.01)
            looking.cancel()
            assert bool(got) == there
            assert code not in caplog.text and code not in repr(camera)
        assert Image.open(io.BytesIO(printer.camera.picture())).size == (480, 336)
        await printer.close()

    go(main())


def test_which_pictures_are_taken_standing_still(tmp_path):
    """Those of other views are left out, and so is half a picture."""
    rng = np.random.default_rng(1)
    view, others = (rng.uniform(20, 235, (12, 16, 3)) for _ in range(2)), [rng.uniform(20, 235, (12, 16, 3)) for _ in range(3)]
    view = next(view)

    def shot(name, blocks, ink=0, brighter=1.0):
        blocks = blocks.copy()
        blocks[5, : ink + 1] = (194, 24, 127)
        Image.fromarray(np.clip(blocks * brighter, 0, 255).astype(np.uint8)).resize((640, 480), Image.NEAREST).save(tmp_path / name, quality=95)
        return tmp_path / name

    stops = [[shot("0a.jpg", view), shot("0b.jpg", others[0])], [shot("1a.jpg", others[1])], [shot("2a.jpg", view, 2, 1.05), shot("2b.jpg", view, 2)],
             [shot("3a.jpg", view, 4)], [], [shot("5a.jpg", others[2]), shot("5b.jpg", view, 6)]]
    (tmp_path / "3b.jpg").write_bytes((tmp_path / "3a.jpg").read_bytes()[:3000])
    stops[3].append(tmp_path / "3b.jpg")
    assert [[p.name for p in s] for s in cutting._still(stops)] == [["0a.jpg"], ["2a.jpg", "2b.jpg"], ["3a.jpg"], ["5b.jpg"]]
    assert film(stops, tmp_path / "film.mp4") == 4 and len(seen(tmp_path / "film.mp4")) == long(4)
    assert film(stops[:2], tmp_path / "none.mp4") == 0 and not (tmp_path / "none.mp4").exists()


@pytest.mark.parametrize("bands", [0, 23, 54])
def test_the_bands_of_the_lamps_go(bands):
    rng = np.random.default_rng(2)
    plain = np.kron(rng.uniform(60, 200, (8, 10, 3)), np.ones((135, 150, 1)))
    lit = plain * (1 + 0.1 * bool(bands) * np.sin(2 * np.pi * bands * np.arange(1080) / 1080 + 1))[:, None, None]
    assert cutting._bands([lit]) == bands
    off = lambda a: np.abs(a - plain).mean()
    assert off(cutting._flat(lit, bands)) <= 0.25 * off(lit)


def test_progress_of_the_last_job_is_not_the_next_ones():
    """As a real A1 told it on 2026-12-31: while it prepares a page, the marks of the page before, under the new name."""
    report, told = Report(), []
    for state, layer, percent, job in (("RUNNING", 94, 99, "one"), ("FINISH", 94, 100, "one"), ("IDLE", 0, 0, "two"), ("PREPARE", 0, 0, "two"),
                                       ("PREPARE", 94, 100, "two"), ("RUNNING", 0, 0, "two"), ("RUNNING", 3, 12, "two")):
        report.fold({"print": {"gcode_state": state, "layer_num": layer, "mc_percent": percent, "subtask_name": job}})
        told.append((report.status.layer, report.status.percent))
    assert told == [(94, 99), (94, 100), (0, 0), (0, 0), (0, 0), (0, 0), (3, 12)]
