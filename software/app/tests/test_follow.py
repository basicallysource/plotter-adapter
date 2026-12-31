"""The picture on the screen keeps step with the machine, also when little is said."""

import numpy as np
import pytest
from conftest import drawing, go

from penapp.printer.report import Report


def place(b):
    """Where the machine really is in the program, in seconds."""
    return float(b.program.seconds_at[max(b.machine.line, 1) - 1])


@pytest.mark.parametrize("counts_lines", [False, True])
def test_keeps_step(bench, counts_lines):
    async def main():
        async with bench(drawing(90), counts_lines=counts_lines) as b:
            b.machine.slower = 1.15
            await b.to_writing()
            off = []
            while b.run.step == "writing":
                off.append(b.run.follower.at(b.clock.now()) - place(b))
                await b.clock.sleep(1)
            assert np.percentile(np.abs(off), 90) < 3

    go(main())


def test_goes_on_by_the_clock_without_a_link(bench):
    async def main():
        async with bench(drawing(600)) as b:
            await b.to_writing()
            await b.clock.sleep(10)
            b.printer.cut_link(25)
            await b.until(lambda: not b.link.online)
            assert not b.run.follower.linked
            gone = b.run.follower.at(b.clock.now())
            await b.clock.sleep(15)
            assert b.run.follower.at(b.clock.now()) > gone + 8
            assert abs(b.run.follower.at(b.clock.now()) - place(b)) < 5
            await b.until(lambda: b.link.online)
            await b.clock.sleep(20)
            assert b.run.follower.linked and abs(b.run.follower.at(b.clock.now()) - place(b)) < 4

    go(main())


def test_a_new_job_starts_from_nothing():
    r = Report()
    r.fold({"print": {"gcode_state": "FINISH", "layer_num": 80, "mc_percent": 100}})
    r.fold({"print": {"gcode_state": "PREPARE"}})
    assert (r.status.layer, r.status.percent) == (0, 0)


def test_who_paused_it():
    r = Report()
    r.fold({"print": {"gcode_state": "PAUSE", "stg_cur": 5, "print_error": 0x0300_8013}})
    assert r.status.paused_by == "file" and not r.status.fault
    r.fold({"print": {"stg_cur": 16, "print_error": 0x0300_8001}})
    assert r.status.paused_by == "hand" and not r.status.fault
    r.fold({"print": {"stg_cur": 0, "print_error": 0x0300_8015}})
    assert r.status.paused_by == "fault" and r.status.fault == "0300-8015"
