"""A practice printer, the app's own link to it, and a short page to write."""

import asyncio
import os
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from penapp.clock import Clock  # noqa: E402
from penapp.engine import SOFTWARE, a1pen  # noqa: E402
from penapp.practice import PracticePrinter  # noqa: E402
from penapp.practice.printer import CODE, SERIAL  # noqa: E402
from penapp.printer import PrinterLink  # noqa: E402
from penapp.run import Run  # noqa: E402

FAST = 100  # both ends of the link live this many times faster


# The waits for a person, as short as the safety check allows: nobody is slow here.
sys.modules["a1pen.plan"].WAIT_SECONDS.update({"empty holder": 15, "load pen": 25, "swap pen": 25, "check dot": 25})

# Fixed numbers, so that the app's tests do not move with the real holder.
os.environ["A1PEN_PARAMS"] = str(SOFTWARE / "a1pen" / "placeholder.json")
PARAMS = a1pen.params()
# The printer's own pause is only allowed with a holder that clears the wiper.
CLEAR = replace(PARAMS, wiper_clear=True)


def drawing(strokes=24, pens=1):
    """Rows of short lines: enough for a few progress marks, over in two minutes of printer time."""
    down = min(12, 1200 / strokes)
    marks = [a1pen.Stroke([(30 + i % 6 * 25, 40 + i // 6 * down), (50 + i % 6 * 25, 41 + i // 6 * down)], pen=i * pens // strokes)
             for i in range(strokes)]
    return a1pen.Job("test", marks, [a1pen.Pen(f"pen {n}") for n in range(pens)])


class Bench:
    """Everything on one table: the printer, the link, a run, and a person's hands."""

    def __init__(self, job, waits="timed", homed=False, **printer):
        self.clock = Clock(FAST)
        self.params = CLEAR if waits == "button" else PARAMS
        self.program = a1pen.plan(job, self.params, speed="careful", waits=waits, homed=homed)
        self.printer = PracticePrinter(self.clock, **printer)
        self.machine = self.printer.machine
        self.machine.wiper_clear = self.params.wiper_clear
        self.machine.touch_z = self.params.tip_z(0)
        self.run: Run | None = None

    async def __aenter__(self):
        await self.printer.open()
        self.link = PrinterLink("127.0.0.1", SERIAL, CODE, self.clock, port=self.printer.broker.port, files_port=self.printer.storage.port)
        self.run = Run(self.link, self.clock, self.program, self.params, lambda: None)
        self.link.on_change = self.run.heard
        self.link.open()
        await self.until(lambda: self.link.online)
        return self

    async def __aexit__(self, *_):
        await self.run.close()
        await self.link.close()
        await self.printer.close()

    async def until(self, happened, seconds=600):
        """Wait for something, at most so long on the printer's clock."""
        end = self.clock.now() + seconds
        while not happened():
            assert self.clock.now() < end, f"never happened: step {self.run and self.run.step}, printer {self.machine.state}"
            await asyncio.sleep(0.005)

    async def step(self, name):
        await self.until(lambda: self.run.step == name and not self.run.doing)

    async def to_writing(self):
        if self.run.step == "pens":
            await self.run.answer("pens")
        await self.run.answer("board")
        self.machine.pen_in = False
        await self.run.answer("empty")
        await self.step("pen")
        self.machine.pen_in = True
        await self.run.answer("pen")
        await self.step("dot")
        await self.run.answer("dot")
        await self.step("writing")


@pytest.fixture
def bench():
    return Bench


def go(coroutine):
    return asyncio.run(coroutine)
