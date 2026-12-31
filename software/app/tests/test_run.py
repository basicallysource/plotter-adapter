"""What could hurt the pen, the paper or the machine."""

import asyncio

import pytest
from conftest import drawing, go

from penapp.engine import a1pen
from penapp.run import OutOfOrder, Refused


def test_a_whole_page(bench):
    async def main():
        async with bench(drawing()) as b:
            await b.to_writing()
            await b.until(lambda: b.run.step == "done")
            ink = sum(s.length for s in b.program.job.strokes)
            assert b.machine.inked >= ink  # and the tick beside it
            assert b.machine.damage == []
            assert b.run.follower.at(b.clock.now()) == b.run.timeline.total

    go(main())


def test_steps_only_in_order(bench):
    async def main():
        async with bench(drawing()) as b:
            for early in ("empty", "pen", "dot", "swap", "writing"):
                with pytest.raises(OutOfOrder):
                    await b.run.answer(early)
            await b.run.answer("board")
            for wrong in ("board", "pen", "dot"):
                with pytest.raises(OutOfOrder):
                    await b.run.answer(wrong)
            assert b.printer.commands == [], "nothing goes out before the holder is said to be empty"
            await b.run.answer("empty")
            with pytest.raises(OutOfOrder):  # it homes: the pen may not go in yet
                await b.run.answer("pen")
            await b.step("pen")
            assert b.machine.homed
            with pytest.raises(OutOfOrder):
                await b.run.answer("dot")

    go(main())


def test_waits_that_last_until_resume(bench):
    async def main():
        async with bench(drawing(24, pens=2), waits="button") as b:
            await b.to_writing()
            assert b.printer.commands.count("resume") == 2
            await b.step("swap")
            await b.run.answer("swap")
            await b.step("dot")
            await b.run.answer("dot")
            await b.until(lambda: b.run.step == "done")
            assert b.machine.damage == []

    go(main())


@pytest.mark.parametrize("silent_at", ["pen", "dot"])
def test_a_wait_nobody_answers_ends_the_job(bench, silent_at):
    async def main():
        async with bench(drawing()) as b:
            await b.run.answer("board")
            await b.run.answer("empty")
            await b.step("pen")
            if silent_at == "dot":
                b.machine.pen_in = True
                await b.run.answer("pen")
                await b.step("dot")
            drawn = b.machine.inked
            await b.until(lambda: b.run.step == "stopped")
            assert b.run.why == "Nobody answered"
            assert b.machine.inked == drawn and b.machine.damage == []
            assert b.machine.at.z >= b.params.lift_z

    go(main())


def test_the_nozzle_stays_cold(bench):
    async def main():
        async with bench(drawing(60), waits="button") as b:
            await b.to_writing()  # each wait of this kind warms it
            await b.run.pause()
            await b.until(lambda: b.run.paused)
            await b.clock.sleep(30)
            assert b.machine.nozzle_target == 0
            b.machine.stuck_heater = True
            await b.run.resume()
            await b.until(lambda: b.run.step == "stopped")
            assert b.run.why == "The nozzle stays warm"

    go(main())


@pytest.mark.parametrize("wait", [0.3, 1.1, 2.6])
def test_stop_lifts_the_pen_first(bench, wait):
    async def main():
        async with bench(drawing(60)) as b:
            await b.to_writing()
            await b.until(lambda: b.machine.pen_on_paper)
            await b.clock.sleep(wait)
            before = len(b.printer.commands)
            await b.run.stop()
            await b.until(lambda: b.run.step == "stopped")
            sent = b.printer.commands[before:]
            assert sent.index("gcode_line") < sent.index("stop")
            assert "pause" not in sent, "a pause would park the head at the wiper with the pen in"
            assert b.machine.at.z >= b.params.lift_z
            assert b.machine.state == "FAILED" and b.machine.damage == []

    go(main())


def test_stop_while_it_homes_moves_nothing(bench):
    async def main():
        async with bench(drawing()) as b:
            await b.run.answer("board")
            await b.run.answer("empty")
            await b.until(lambda: b.machine.state == "RUNNING")
            await b.run.stop()
            await b.until(lambda: b.run.step == "stopped")
            assert not b.machine.homed and b.machine.damage == [] and b.machine.state == "FAILED"

    go(main())


@pytest.mark.parametrize("when", ["sending", "starting"])
def test_stop_before_it_has_begun(bench, when):
    async def main():
        async with bench(drawing()) as b:
            await b.run.answer("board")
            going = asyncio.create_task(b.run.answer("empty"))
            if when == "sending":
                await b.until(lambda: b.run.doing == "sending")
            else:
                await b.until(lambda: "project_file" in b.printer.commands)
            await b.run.stop()
            await going
            await b.until(lambda: b.run.step == "stopped")
            await b.clock.sleep(60)
            assert not b.machine.busy and not b.machine.homed, "it began after it was called off"

    go(main())


def test_stop_while_the_link_is_down_happens_once_it_is_back(bench):
    async def main():
        async with bench(drawing(600)) as b:  # long enough for the link to come back
            await b.to_writing()
            b.printer.cut_link(15)
            await b.until(lambda: not b.link.online)
            await b.run.stop()
            assert b.run.doing == "stopping"
            await b.until(lambda: b.run.step == "stopped")
            assert b.machine.state == "FAILED" and b.machine.damage == []

    go(main())


def test_a_printer_that_does_not_wait_is_stopped(bench):
    async def main():
        async with bench(drawing(60), waits="button") as b:
            b.machine.ignores_waits = True
            await b.run.answer("board")
            await b.run.answer("empty")
            await b.until(lambda: b.run.step == "stopped")
            assert b.run.why == "The printer didn’t wait"
            assert b.machine.state == "FAILED" and b.machine.at.z >= b.params.lift_z

    go(main())


def test_a_printer_that_tells_no_layers_is_stopped(bench):
    async def main():
        async with bench(drawing(60), counts_layers=False) as b:
            await b.run.answer("board")
            await b.run.answer("empty")
            await b.until(lambda: b.run.step == "stopped")
            assert b.run.why == "Nobody answered" and b.machine.damage == []

    go(main())


def test_an_unchecked_program_is_never_sent(bench):
    async def main():
        async with bench(drawing()) as b:
            low = next(i for i, p in enumerate(b.program.phase) if p == "down")
            b.program.lines[low] = "G1 Z2 F1200"
            await b.run.answer("board")
            await b.run.answer("empty")
            assert b.run.step == "empty" and b.run.trouble == "The safety check failed"
            assert b.printer.storage.files == {} and "project_file" not in b.printer.commands

    go(main())


def test_the_file_on_the_card_is_the_one_checked(bench, monkeypatch):
    async def main():
        async with bench(drawing()) as b:
            package = a1pen.package

            def other(program, path, params=None):
                return package(a1pen.plan(drawing(6), b.params), path, params)

            monkeypatch.setattr(a1pen, "package", other)
            await b.run.answer("board")
            await b.run.answer("empty")
            assert b.run.trouble == "The safety check failed" and b.printer.storage.files == {}

    go(main())


@pytest.mark.parametrize(
    "wrong, words",
    [
        ({"state": "RUNNING"}, "The printer is busy"),
        ({"nozzle": 190.0}, "Nozzle still hot"),
        ({"error": 0x0300_4000}, "Clear the printer’s fault"),
    ],
)
def test_a_printer_that_is_not_ready_is_refused(bench, wrong, words):
    async def main():
        async with bench(drawing()) as b:
            for name, value in wrong.items():
                setattr(b.machine, name, value)
            await b.until(lambda: b.run.refusal() == words)
            await b.run.answer("board")
            with pytest.raises(Refused, match=words):
                await b.run.answer("empty")
            assert b.run.step == "empty" and "project_file" not in b.printer.commands

    go(main())


def test_a_page_that_does_not_home_needs_one_before_it(bench):
    async def main():
        async with bench(drawing(), homed=True) as b:
            await b.run.answer("sheet")
            with pytest.raises(Refused, match="home first"):
                await b.run.answer("clear")
            assert b.printer.commands == [] and b.printer.storage.files == {}

    go(main())


def test_an_a1_mini_is_refused(bench):
    async def main():
        async with bench(drawing()) as b:
            b.link.serial = "030" + b.link.serial[3:]
            assert b.run.refusal() == "Not a full-size A1"

    go(main())


def test_another_job_is_never_stopped(bench):
    async def main():
        async with bench(drawing(60)) as b:
            await b.to_writing()
            b.machine.job = "someone else's"
            await b.until(lambda: b.run.step == "stopped")
            assert b.run.why == "Another job is on the printer"
            await asyncio.sleep(0.1)
            assert b.printer.commands.count("stop") == 0

    go(main())


def test_the_second_pen_waits_for_its_own_dot(bench):
    async def main():
        async with bench(drawing(24, pens=2)) as b:
            await b.to_writing()
            await b.step("swap")
            assert b.machine.at.z >= b.params.load_z - 0.01
            await b.run.answer("swap")
            await b.step("dot")
            await b.run.answer("dot")
            await b.until(lambda: b.run.step == "done")
            assert b.machine.damage == []

    go(main())


def test_resume_on_the_printers_own_screen_counts(bench):
    async def main():
        async with bench(drawing(), waits="button") as b:
            await b.run.answer("board")
            await b.run.answer("empty")
            await b.step("pen")
            b.machine.pen_in = True
            b.machine.resume()
            await b.step("dot")
            assert b.machine.damage == []

    go(main())


def test_pause_and_resume(bench):
    async def main():
        async with bench(drawing(60), waits="button") as b:
            await b.to_writing()
            await b.until(lambda: b.run.follower.at(b.clock.now()) > b.run.timeline.waits[-1].seconds + 5)
            await b.run.pause()
            await b.until(lambda: b.run.paused == "hand")
            at = b.run.follower.at(b.clock.now())
            await b.clock.sleep(20)
            assert b.run.follower.at(b.clock.now()) == at
            await b.run.resume()
            await b.until(lambda: not b.run.paused and not b.run.doing)
            await b.until(lambda: b.run.step == "done")
            assert b.machine.damage == []

    go(main())
