"""The app as the window uses it: a page, its pens, and a run that outlives the app."""

import asyncio
import io
import json
import zipfile

import pytest
from aiohttp.test_utils import TestClient, TestServer
from conftest import CODE, FAST, SERIAL, PracticePrinter, go

from penapp.app import App
from penapp.clock import Clock
from penapp.engine import SOFTWARE, a1pen
from penapp.pens import PENS, RealPen, measured, pens
from penapp.run import OutOfOrder, Refused
from penapp.server import serve

LETTER = b"Dear Nora,\n\nthe snow is deep.\n"


async def opened(folder, printer):
    app = App(folder, practice=printer)
    await app.open()
    return app


async def until(app, happened, seconds=600):
    end = app.clock.now() + seconds
    while not happened():
        assert app.clock.now() < end, app.snapshot()["run"]
        await asyncio.sleep(0.01)


async def write(app):
    """A person at the window: everything up to the first word."""
    if not app.run:
        app.begin()
    for step in [*app.run.before, *([] if app.run.program.homed else ["pen", "dot"])]:
        await until(app, lambda: app.run.step == step and not app.run.doing and app.link.online)
        await app.answer(step)
    await until(app, lambda: app.run.step == "writing")


async def one_page(folder, **printer):
    """An app whose first page is written and put away, with its pen still in the holder."""
    app = await opened(folder, PracticePrinter(Clock(FAST), **printer))
    await app.open_file("letter.txt", LETTER)
    await app.page.planned()
    await write(app)
    await until(app, lambda: app.run.step == "done")
    assert app.run.still_there
    await app.leave()
    await app.page.planned()
    return app


def test_the_next_page_with_the_same_pen(tmp_path):
    async def main():
        app = await one_page(tmp_path)
        machine, storage = app.practice.machine, app.practice.storage
        assert app.goes_on and app.snapshot()["goesOn"]
        first = set(storage.files)
        for lines in (2, 4):  # and one more after it
            await app.open_file("letter.txt", LETTER * lines)
            await app.page.planned()
            machine.inked, machine.homings = 0, 0
            await app.begin_next()
            assert app.run.before == ["sheet", "clear"]
            with pytest.raises(OutOfOrder):
                await app.answer("clear")
            await write(app)
            assert set(storage.files) - first == {app.run.file}
            await until(app, lambda: app.run.step == "done")
            assert machine.inked == pytest.approx(sum(s.length for s in app.page.placed().strokes), rel=0.01) and machine.homings == 0
            assert machine.damage == [], "a homing would have pushed the pen into the board"
            await app.leave()
            assert set(storage.files) == first, "nobody can start it from the printer's own screen"
            await app.page.planned()
            assert app.goes_on and not app.page.program.homed
        await app.close()

    go(main())


async def stopped(app):
    app.begin()
    await write(app)
    await app.stop()
    await until(app, lambda: app.run.over)
    await app.leave()
    await app.page.planned()


async def faulty(app):
    app.practice.machine.error = 0x0300_4000
    await until(app, lambda: app.link.status.fault)
    app.practice.machine.error = 0
    await until(app, lambda: not app.link.status.fault)


async def foreign_job(app):
    last = app.practice.machine.job
    app.practice.machine.start(["G4 S20"], "someone else's", "other.gcode")
    await until(app, lambda: app.link.status.job != last)
    await until(app, lambda: app.link.status.state == "FINISH")


async def same_page_started_at_the_printer(app):
    machine = app.practice.machine
    machine.start(["G4 S20"], machine.job, machine.file)
    await until(app, lambda: app.link.status.busy)
    await until(app, lambda: app.link.status.state == "FINISH")


async def switched_off(app):
    app.practice.switch_off(30)
    await until(app, lambda: not app.link.online)
    await until(app, lambda: app.link.online)


async def link_lost(app):
    app.practice.cut_link(30)
    await until(app, lambda: not app.link.online)
    await until(app, lambda: app.link.online)


async def motors_let_go(app):
    app.practice.machine.homed = False
    await until(app, lambda: not app.link.status.homed)
    app.practice.machine.homed = True
    await until(app, lambda: app.link.status.homed)


async def linked_anew(app):
    keep = app.practice
    keep.close, keep.open = (lambda: asyncio.sleep(0)), (lambda: asyncio.sleep(0))
    await app._disconnect()
    app.practice = keep
    await app._connect()
    await until(app, lambda: app.link.online)
    del keep.close, keep.open


async def on_another_plate(app):
    app.mount_on("", "flat")
    await app.page.planned()


async def another_pen(app):
    app.page.set(pens=["black-gel"])
    await app.page.planned()


@pytest.mark.parametrize("doubt", [stopped, faulty, foreign_job, same_page_started_at_the_printer, switched_off, link_lost, motors_let_go, linked_anew,
                                   on_another_plate, another_pen], ids=lambda f: f.__name__)
def test_in_doubt_it_homes(tmp_path, doubt):
    """Whatever may have cost the printer its place since the last page: the next one is not offered without homing, and not to be had."""
    async def main():
        app = await one_page(tmp_path)
        assert app.goes_on
        await doubt(app)
        await until(app, lambda: app.link.online)
        assert not app.goes_on and not app.snapshot()["goesOn"]
        with pytest.raises(Refused, match="home first"):
            await app.begin_next()
        assert app.run is None
        app.begin()
        assert app.run.before == ["board", "empty"] and "G28 Z" in app.run.program.gcode
        await app.close()

    go(main())


@pytest.mark.parametrize("doubt", [foreign_job, switched_off, faulty, motors_let_go], ids=lambda f: f.__name__)
def test_a_doubt_that_comes_at_the_last_moment(tmp_path, doubt):
    async def main():
        app = await one_page(tmp_path)
        await app.begin_next()
        await app.answer("sheet")
        assert app.run.refusal() == ""
        before = set(app.practice.storage.files)
        await doubt(app)
        with pytest.raises(Refused, match="home first"):
            await app.answer("clear")
        assert set(app.practice.storage.files) == before and app.practice.commands.count("project_file") == 1
        await app.home_first()
        assert app.run.step == "board" and not app.run.program.homed and not app.goes_on
        await write(app)
        await until(app, lambda: app.run.step == "done")
        assert app.practice.machine.damage == []
        await app.close()

    go(main())


@pytest.mark.parametrize("what", ["paused", "link lost", "app closed"])
def test_a_page_that_was_disturbed_is_followed_by_homing(tmp_path, what):
    async def main():
        printer = PracticePrinter(Clock(FAST))
        app = await opened(tmp_path, printer)
        await app.open_file("letter.txt", LETTER * 8)
        await app.page.planned()
        await write(app)
        if what == "paused":
            await app.pause()
            await until(app, lambda: app.run.paused)
            await app.resume()
        elif what == "link lost":
            await link_lost(app)
        else:
            await app.run.close()
            await app.link.close()
            printer.clock.speed = 5
            app = App(tmp_path, practice=printer)
            printer.open = lambda: asyncio.sleep(0)
            await app.open()
            await until(app, lambda: app.run.step == "writing" and app.link.online)
            printer.clock.speed = FAST
        await until(app, lambda: app.run.step == "done", 3000)
        assert not app.run.still_there
        await app.leave()
        await app.page.planned()
        assert not app.goes_on
        await app.close()

    go(main())


def test_stopping_a_page_that_did_not_home(tmp_path):
    async def main():
        app = await one_page(tmp_path)
        await app.open_file("letter.txt", LETTER * 8)
        await app.page.planned()
        await app.begin_next()
        await write(app)
        await until(app, lambda: app.practice.machine.pen_on_paper)
        await app.stop()
        await until(app, lambda: app.run.over)
        assert app.practice.machine.at.z >= app.params.lift_z and app.practice.machine.damage == []
        await app.again(app.run.snapshot()["stroke"])
        assert app.run.before == ["board", "empty"], "going on after a stop homes"
        await app.close()

    go(main())


def test_not_sure_is_an_answer(tmp_path):
    async def main():
        app = await one_page(tmp_path)
        with pytest.raises(Refused):
            await app.home_first()
        await app.begin_next()
        await app.answer("sheet")
        await app.home_first()
        assert app.run.step == "board" and "G28 Z" in app.run.program.gcode
        await app.stop()
        await app.page.planned()
        assert not app.goes_on, "who was not sure is not asked again"
        await app.close()

    go(main())


def test_a_saved_file_always_homes(tmp_path):
    async def main():
        app = await one_page(tmp_path)
        assert app.goes_on
        with zipfile.ZipFile(io.BytesIO(app.file()[1])) as plate:
            assert b"G28 Z" in plate.read("Metadata/plate_1.gcode")
        await app.begin_next()
        with pytest.raises(Refused):
            app.file()
        await app.stop()  # nothing was sent yet
        await app.page.planned()
        assert not app.page.program.homed and app.goes_on, "nothing happened to the printer"
        await app.close()

    go(main())


def test_what_the_holder_is_screwed_to(tmp_path, monkeypatch):
    monkeypatch.setenv("A1PEN_PARAMS", str(SOFTWARE.parent / "params.json"))

    async def main():
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        assert app.snapshot()["printer"]["mounts"] == {"": "clip-on"}, "the plate that every printer had first"
        assert app.params == a1pen.params(mount="clip-on")
        await app.open_file("letter.txt", LETTER)
        await app.page.planned()
        reach = app.page.snapshot()["reach"]
        app.mount_on("", "flat")
        await app.page.planned()
        assert app.params == app.page.params == app.page.program.params == a1pen.params(mount="flat") != a1pen.params(mount="clip-on")
        assert app.page.snapshot()["reach"][1] == pytest.approx(reach[1] + 5.5)
        app.write_down("", name="thick", kind="marker", color="#000000", barrel=18.5, press=None)
        thick = app.page.choice[0].id
        app.measure(thick, left=a1pen.FRAME, top=a1pen.FRAME + 9, highest=0, barrel=18.5)  # so far off that the frame has no room on the flat plate
        app.mount_on("", "clip-on")
        await app.open_test("corners", [thick])
        app.mount_on("", "flat")
        await app.page.planned()
        assert app.page.problem == "Part of it is out of reach" and app.link.online
        await app.open_file("letter.txt", LETTER)
        app.page.set(pens=["blue-ballpoint"])
        await app.page.planned()
        app.begin()
        with pytest.raises(Refused):
            app.mount_on("", "clip-on")
        await app.close()
        for serial, mount in (("", "glued"), ("039UNKNOWN", "flat")):
            with pytest.raises(ValueError):
                app.printers.mount_on(serial, mount)
        assert App(tmp_path).params == a1pen.params(mount="flat"), "it is kept"

    go(main())


FLAIR = {"id": "magenta-flair", "name": "Magenta Flair", "kind": "felt tip", "color": "#c2187f", "width": 0.7, "barrel": 10.0, "right": 2.1, "down": 2.1,
         "lower": 0.0, "speed": 80.0, "smallest": 1.8, "soaks": False, "tested": "2026-12-31", "press": 2.8}


def test_a_list_of_pens_from_before_and_a_press(tmp_path):
    old = [{k: v for k, v in FLAIR.items() if k != "press"}, FLAIR]
    (tmp_path / "pens.json").write_text(json.dumps(old))
    before, now = pens(tmp_path)
    params = a1pen.params(SOFTWARE.parent / "params.json", "clip-on")
    assert (params.press_of(before.for_engine()), params.press_of(now.for_engine())) == (2.6, 2.8), "one without says what its kind needs"
    known = now.for_engine()
    assert (known.top_speed, known.smallest_mm, known.soaks, known.right, known.down, known.width_mm, known.barrel_mm) == (80, 1.8, False, 2.1, 2.1, 0.7, 10)
    for mount in a1pen.MOUNTS:
        params = a1pen.params(SOFTWARE.parent / "params.json", mount)
        job, _ = a1pen.fit(a1pen.load(str(SOFTWARE / "examples" / "letter.txt"), pen=known), params)
        for homed in (False, True):
            assert a1pen.check(a1pen.plan(job, params, homed=homed)).ok

    async def main():
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        told = {"name": "Magenta Flair", "kind": "felt tip", "color": "#c2187f", "barrel": 10}
        app.write_down("magenta-flair", **told, press=3)
        assert pens(tmp_path)[0].press == 3 and app.machine()["pens"][0]["press"] == 3
        app.write_down("magenta-flair", **told, press=None)
        assert pens(tmp_path)[0].press is None and app.machine()["press"]["kinds"]["felt tip"] == 2.6
        for bad in (0.1, app.machine()["press"]["most"] + 0.1):
            with pytest.raises(ValueError):
                app.write_down("magenta-flair", **told, press=bad)
        await app.close()

    go(main())


def test_a_run_is_found_again_after_the_app_was_closed(tmp_path):
    async def main():
        printer = PracticePrinter(Clock(FAST))
        first = await opened(tmp_path, printer)
        await first.open_file("letter.txt", LETTER * 8)
        await first.page.planned()
        await write(first)
        await first.run.close()
        await first.link.close()  # the app is gone; the printer writes on
        printer.clock.speed = 5  # opening the app takes a moment of real time

        second = App(tmp_path, practice=printer)
        second.practice.open = lambda: asyncio.sleep(0)  # it is open already
        await second.open()
        await until(second, lambda: second.run.step == "writing" and second.run.follower.known > 0)
        assert second.run.job == printer.machine.job
        printer.clock.speed = FAST
        await second.stop()
        await until(second, lambda: second.run.over)
        await second.leave()
        assert not (tmp_path / "run.json").exists()
        await second.close()
        assert printer.machine.damage == []

    go(main())


def test_a_run_the_printer_lost_can_go_on(tmp_path):
    async def main():
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        await app.open_file("letter.txt", LETTER * 8)
        await app.page.planned()
        await write(app)
        await until(app, lambda: app.run.snapshot()["stroke"] > 20)
        await app.close()

        again = await opened(tmp_path, PracticePrinter(Clock(FAST)))  # switched off and on: it knows nothing
        await until(again, lambda: again.run.over)
        assert again.run.why == "It ended while the app was closed"
        assert again.run.snapshot()["stroke"] > 5
        await again.close()

    go(main())


def test_going_on_from_a_stroke_after_a_stop(tmp_path):
    async def main():
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        machine = app.practice.machine
        await app.open_file("letter.txt", LETTER * 3)
        await app.page.planned()
        await write(app)
        await until(app, lambda: machine.pen_on_paper and app.run.snapshot()["stroke"] > 5)
        await app.stop()
        await until(app, lambda: app.run.over)
        stroke = app.run.snapshot()["stroke"]
        rest = sum(s.length for s in app.page.placed().strokes[stroke:])
        await app.again(stroke)
        assert app.run.step == "board", "from the top: it homes again, so the pen comes out first"
        machine.inked = 0
        await write(app)
        await until(app, lambda: app.run.step == "done")
        assert rest < machine.inked < rest * 1.2 + 40
        assert machine.damage == []
        await app.close()

    go(main())


def test_the_page_is_locked_while_it_is_written(tmp_path):
    async def main():
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        await app.open_file("letter.txt", LETTER)
        await app.page.planned()
        app.begin()
        for change in (app.open_file("other.txt", LETTER), app.write_letter("no", {}), app.open_test("corners", [PENS[0].id])):
            with pytest.raises(Refused):
                await change
        with pytest.raises(Refused):
            app.measure(PENS[0].id, left=14, top=14, highest=0, barrel=8)
        await app.close()

    go(main())


def test_out_of_reach_is_not_planned(tmp_path):
    async def main():
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        await app.open_file("letter.txt", LETTER)
        app.page.set(layout={"dx": 400})
        await app.page.planned()
        assert app.page.program is None and app.page.problem == "Part of it is out of reach"
        with pytest.raises(Refused):
            app.begin()
        await app.close()

    go(main())


def test_measuring_adds_to_what_was_known():
    frame = a1pen.FRAME
    pen = measured(PENS[0], left=frame + 1.5, top=frame - 1, highest=0.2, barrel=8.2)
    assert (pen.right, pen.down, pen.lower, pen.barrel) == (1.5, -1.0, 0.2, 8.2)
    again = measured(pen, left=frame + 0.1, top=frame, highest=0, barrel=8.2)
    assert (again.right, again.down, again.lower) == (1.6, -1.0, 0.2)
    with pytest.raises(ValueError):
        measured(pen, left=140, top=frame, highest=0, barrel=8)


def test_a_page_on_a_printer_that_is_gone_can_be_let_go(tmp_path):
    async def main():
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        await app.open_file("letter.txt", LETTER * 8)
        await app.page.planned()
        await write(app)
        app.practice.cut_link(1e6)
        await until(app, lambda: not app.link.online)
        with pytest.raises(Refused):
            await app.leave()  # it writes on: nobody gave it up
        await app.stop()
        await app.leave()
        assert app.run is None and not (tmp_path / "run.json").exists()
        await app.close()

    go(main())


def test_printers_by_name(tmp_path):
    async def main():
        practice = PracticePrinter(Clock(1))
        await practice.open()
        listed = [
            {"name": "One", "serial": SERIAL, "host": "127.0.0.1", "port": practice.broker.port, "files_port": practice.storage.port, "own": 1},
            {"name": "Small", "serial": "030MINI", "host": "127.0.0.1", "access_code": "x"},
            {"name": "Off", "serial": "039OFF", "host": "127.0.0.1", "port": 9, "access_code": "madeup12"},
        ]
        (tmp_path / "printers.json").write_text(json.dumps(listed))
        app = App(tmp_path)
        await app.open()

        async def linked(trouble):
            for _ in range(500):
                if app.link.trouble == trouble and app.link.online == (not trouble):
                    return
                await asyncio.sleep(0.01)
            raise AssertionError((app.link.trouble, trouble))

        assert app.snapshot()["printer"]["practice"], "the first time it practices"
        assert [p["name"] for p in app.snapshot()["printer"]["all"]] == ["One", "Off"], "an A1 mini cannot carry the holder"
        await app.choose(SERIAL, code="wrong")
        await linked("code")
        await app.choose(SERIAL, code=CODE)
        await linked("")
        assert app.snapshot()["printer"]["name"] == "One"
        assert CODE not in json.dumps(app.snapshot()) and CODE not in repr(app.printer)
        kept = json.loads((tmp_path / "printers.json").read_text())
        assert kept[1:] == listed[1:] and kept[0] == {**listed[0], "access_code": CODE}, "nothing else in the list changes"
        assert (tmp_path / "printers.json").stat().st_mode & 0o777 == 0o600
        practice.broker.answers = False  # lets in and hangs up, as one with too many connections
        practice.broker.cut()
        await linked("full")
        await app.choose("039OFF")
        await linked("full")
        with pytest.raises(ValueError):
            await app.choose("039UNKNOWN")
        await app.close()
        await practice.close()

    go(main())


def test_the_file_for_a_card_is_the_page(tmp_path):
    async def main():
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        with pytest.raises(Refused):
            app.file()
        await app.open_file("A letter.txt", LETTER)
        await app.page.planned()
        name, data = app.file()
        with zipfile.ZipFile(io.BytesIO(data)) as plate:
            assert plate.read("Metadata/plate_1.gcode").decode().splitlines() == list(a1pen.plan(app.page.placed(), app.params).lines), "as it is, without stops for a camera"
        assert name == "A letter"
        await app.close()

    go(main())


def test_only_the_window_with_the_key_gets_in(tmp_path):
    async def main():
        async with TestClient(TestServer(serve(App(tmp_path), "secret"))) as anyone:
            for path in ("/", "/api/machine", "/api/live", "/js/main.js"):
                assert (await anyone.get(path)).status == 403
                assert (await anyone.get(path, cookies={"key": "guess"})).status == 403
            assert (await anyone.get("/", cookies={"key": "secret"})).status == 200
            assert (await anyone.get("/", cookies={"key": "secret"}, headers={"Origin": "http://elsewhere"})).status == 403

    go(main())


def test_a_pen_of_their_own(tmp_path):
    async def main():
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        new = app.write_down("", name="  Sign  pen ", kind="marker", color="#C0272D", barrel=12.25, press=None)
        pen = pens(tmp_path)[0]
        assert (pen.id, pen.name, pen.color, pen.width) == (new, "Sign pen", "#c0272d", 1.0), "it is kept, and a marker until it is tested"
        await app.open_test("pens", [new])
        app.read_test({new: {"width": 0.8, "speed": 160, "letters": 1.8, "landing": "standing"}})
        pen = pens(tmp_path)[0]
        assert (pen.width, pen.speed, pen.smallest, pen.soaks) == (0.9, 120.0, 1.8, False) and pen.tested
        known = pen.for_engine()
        assert (known.width_mm, known.top_speed, known.smallest_mm, known.soaks) == (0.9, 120.0, 1.8, False)
        app.write_down(new, name="Sign pen", kind="marker", color="#c0272d", barrel=13, press=None)
        assert pens(tmp_path)[0].width == 0.9, "a new name or thickness changes nothing it was tested for"
        app.write_down(new, name="Sign pen", kind="gel", color="#c0272d", barrel=13, press=None)
        assert not pens(tmp_path)[0].tested, "another kind of pen is another pen"
        await app.open_file("letter.txt", LETTER)
        app.page.set(pens=[new])
        app.remove_pen(new)
        assert app.page.pens[0].id == "red-felt", "the page goes to the pen closest to it"
        for bad in ({"name": ""}, {"kind": "brush"}, {"color": "red"}, {"barrel": 25}):
            with pytest.raises(ValueError):
                app.write_down("", **{"name": "x", "kind": "gel", "color": "#000000", "barrel": 9, "press": None, **bad})
        await app.close()

    go(main())


def test_a_page_that_tries_pens(tmp_path):
    async def main():
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        assert app.test_to_read() is None
        tried = ["black-marker", "blue-ballpoint"]
        await app.open_test("pens", tried)
        await app.page.planned()
        assert app.page.snapshot()["order"] == tried and app.page.program, app.page.problem
        await write(app)
        await until(app, lambda: app.run.step == "swap")
        assert (app.run.snapshot()["out"], app.run.snapshot()["pen"]) == (0, 1)
        await app.answer("swap")
        await until(app, lambda: app.run.step == "dot" and not app.run.doing)
        await app.answer("dot")
        await until(app, lambda: app.run.step == "done")
        assert app.practice.machine.damage == []
        await app.leave()
        test = app.test_to_read()
        assert [r["pen"] for r in test["readings"]] == ["black-marker"] * 4 + ["blue-ballpoint"] * 4
        for reading in test["readings"]:
            x0, y0, x1, y1 = reading["box"]
            assert reading["lines"], "each question comes with that piece of the page"
            assert all(c["box"] is None or x0 <= c["box"][0] < c["box"][2] <= x1 for c in reading["choices"])
        app.read_test({"black-marker": {"width": 1.0}})
        assert [p.id for p in app.page.choice if p.tested] == ["black-marker"]
        with pytest.raises(ValueError):
            await app.open_test("pens", [p.id for p in PENS])  # seven
        await app.close()

    go(main())


def test_colors_and_the_pens_that_draw_them(tmp_path):
    async def main():
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        await app.open_file("hills.svg", (SOFTWARE / "examples" / "hills.svg").read_bytes())
        await app.page.planned()
        page = app.page.snapshot()
        assert len(page["colors"]) == len(page["pens"]) == len(page["order"]) == 3
        strokes = len(app.page.program.job.strokes)
        app.page.set(pens=["black-felt", "blue-ballpoint", "black-felt"])
        await app.page.planned()
        page = app.page.snapshot()
        assert page["order"] == ["black-felt", "blue-ballpoint"], "two colors given to one pen are one swap less"
        assert sum(kind == "swap pen" for kind, _ in page["waits"]) == 1
        assert len(app.page.program.job.strokes) == strokes
        await app.close()

    go(main())


def test_what_a_pen_will_not_do_well(tmp_path):
    async def main():
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        await app.write_letter("quite small", {"size_mm": 1.6})
        app.page.set(pens=["black-marker"])
        for _ in range(500):
            if app.page.snapshot()["notes"]:
                break
            await asyncio.sleep(0.01)
        assert [(n["pen"], n["kind"]) for n in app.page.snapshot()["notes"]] == [("black-marker", "letters")]
        app.page.set(pens=["blue-ballpoint"])
        assert app.page.snapshot()["notes"] == [], "nothing is said of a pen that is gone"
        await app.close()

    go(main())


def test_going_on_in_the_middle_of_a_color(tmp_path):
    async def main():
        app = await opened(tmp_path, PracticePrinter(Clock(FAST)))
        await app.open_file("hills.svg", (SOFTWARE / "examples" / "hills.svg").read_bytes())
        await app.page.planned()
        app.begin()
        assert app.run.step == "pens", "several pens go into their adapters first"
        await app.stop()
        strokes = app.page.placed().strokes
        second = next(i for i, s in enumerate(strokes) if s.pen == 1)
        app.page.set(start_at=second + 5)
        await app.page.planned()
        await write(app)
        run = app.run.snapshot()
        assert (run["pen"], run["out"]) == (1, None), "it asks for the pen it stopped with, not for the first"
        await until(app, lambda: app.run.step == "swap")
        assert (app.run.snapshot()["out"], app.run.snapshot()["pen"]) == (1, 2)
        assert app.practice.machine.damage == []
        await app.stop()
        await until(app, lambda: app.run.over)
        await app.close()

    go(main())
