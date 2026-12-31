"""One page on its way onto the paper: the steps, in the only order there is.

The order is what keeps the pen and the machine whole. The printer finds its
height by pressing its nozzle on the plate, so no pen may be in the holder
until that is over, and the page may not begin until a person has seen a dot.
Every answer names the step it answers; one that names another is refused.

A page that follows another with the same pen may leave all of that out: the
motors have held the place since. That is only so while nothing else happened
to the printer, which the run before it goes on watching once it is done, and
while nobody pushed the head or the bed, which only a person can say.

The whole page is one file on the printer's card, with the waits inside it. So
nothing here has to be alive for the pen to be safe: a lost link leaves the
machine writing, or standing at a wait with the pen up. A wait is one of two
kinds. One lasts until Resume. The other lasts a fixed time and then the file
goes on by itself: if nobody has answered by then, the job is stopped here.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import tempfile
import zipfile
from pathlib import Path
from typing import Callable

from .clock import Clock
from .engine import a1pen, work
from .follow import Follower
from .printer import NoAnswer, PrinterLink, Status
from .timeline import Timeline, Wait

log = logging.getLogger("penapp.run")

PLATE = "Metadata/plate_1.gcode"
COOL = 50.0  # a nozzle warmer than this may drip on the paper
STARTS_WITHIN = 40.0
GOES_ON_WITHIN = 15.0
LIFT_TAKES = 2.5
STOP_BEFORE = 6.0  # an unanswered wait is stopped this long before it ends
COOL_AGAIN_EVERY = 5.0
WARM_FOR = 30.0  # a warm nozzle that is no cooler after this long ends the page

# The step a person takes at each kind of wait. The first wait of a file is only
# its own moment of grace: before it went, a person said that all is ready.
AT_WAIT = {"load pen": "pen", "check dot": "dot", "swap pen": "swap"}
PEN_GOES_IN = ("same pen", "load pen", "swap pen")


class OutOfOrder(Exception):
    """An answer to a step that is not the one waiting."""


class Refused(Exception):
    """The printer or the page is not ready; the words say what to do."""


def packed(program, params) -> bytes:
    """The file for the printer, checked just before it goes, and read back."""
    if not a1pen.check(program, params).ok:
        raise Refused("The safety check failed")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "page.gcode.3mf")
        a1pen.package(program, str(path), params)
        data = path.read_bytes()
    with zipfile.ZipFile(io.BytesIO(data)) as plate:
        if plate.read(PLATE).decode().splitlines() != list(program.lines):
            raise Refused("The safety check failed")
    return data


class Run:
    def __init__(self, link: PrinterLink, clock: Clock, program, params, on_change: Callable[[], None], after: Run | None = None):
        """`after`: the run that left the printer knowing where it is, for a program that does not home."""
        self.link, self.clock, self.params, self.after = link, clock, params, after
        self.on_change = on_change
        self.rewrite(program)
        # The steps before anything is sent: pens (each into its adapter, if there
        # are several), then board and empty, or sheet and clear if it does not home.
        self.before = [*(["pens"] if len(program.job.pens) > 1 else []), *(["sheet", "clear"] if program.homed else ["board", "empty"])]
        # Where the person is: one of those, pen, dot, writing, swap, done or
        # stopped. And what goes on meanwhile, while nobody is needed: sending,
        # homing, to the corner, going on, pausing, resuming, stopping.
        self.step = self.before[0]
        self.doing = ""
        self.paused = ""  # "hand" or "fault"
        self.why = ""  # why it stopped, for the person
        self.trouble = ""  # what went wrong with the last answer; it can be tried again
        self.sent = False  # the printer has the page and was told to start
        self._sent_at = float("-inf")
        self._found = False  # it was under way already when the app opened
        self._seen = False  # the printer has reported this job as its own
        self._on_card = False  # its file is on the printer's card
        self._steady = True  # nothing has happened that may have cost the printer its place
        self._stands = False  # at a wait that lasts until Resume
        self._ends: float | None = None  # when the wait it is in is over by itself
        self._answered = False  # that wait
        self._cooled = float("-inf")  # when the heaters were last told to be off
        self._warm: tuple[float, float] | None = None  # since when, and how warm
        self._stop: asyncio.Task | None = None
        self._late: asyncio.Task | None = None
        self._unanswered: asyncio.Task | None = None

    def rewrite(self, program) -> None:
        """What it writes: until it is sent, the same page may still be planned another way."""
        self.program = program
        self.timeline = Timeline(program)
        self.follower = Follower(self.timeline)
        digest = hashlib.sha256("\n".join(program.lines).encode()).hexdigest()
        self.job = f"a1pen-{digest[:10]}"
        self.file = f"{self.job}.gcode.3mf"

    # -- what the person says -------------------------------------------------

    @property
    def over(self) -> bool:
        return self.step in ("done", "stopped")

    @property
    def lost(self) -> bool:
        """It is to stop, and there is no link to say so: only the printer's own screen can."""
        return self._stop is not None and not self.link.online

    async def answer(self, step: str) -> None:
        """The person did what this step asks. Only the step that waits can be answered."""
        if step != self.step or self.doing or self._stop:
            raise OutOfOrder(step)
        self.trouble = ""
        if step in self.before[:-1]:
            self._to(self.before[self.before.index(step) + 1])
        elif step in self.before:
            await self._start()
        elif step in AT_WAIT.values() and self._ends is not None:
            self._answered = True
            self.doing = "going on"
            self.on_change()
        elif step in AT_WAIT.values() and self._stands:
            await self._go_on()
        else:
            raise OutOfOrder(step)

    async def pause(self) -> None:
        if self.step != "writing" or self.paused or self.doing or self._stop:
            raise OutOfOrder("pause")
        await self._send("pause", "pausing")

    async def resume(self) -> None:
        if not self.paused or self.doing or self._stop:
            raise OutOfOrder("resume")
        await self._send("resume", "resuming")

    async def stop(self, why: str = "") -> None:
        """Pen up, then stop. Before the file is sent there is nothing to stop."""
        if self.over or self._stop:
            return
        if not self.sent:
            self._to("stopped", why=why)
            return
        self.why = why
        self.doing = "stopping"
        self._stop = asyncio.create_task(self._lift_and_stop())
        self.on_change()

    def relink(self, link: PrinterLink) -> None:
        """The same printer, under another address or code."""
        self.link, self._steady = link, False

    def find(self, at: float) -> None:
        """The printer was told to run this before the app was closed, and had got this far: follow it again."""
        self.sent = self._found = self._on_card = True
        self._steady = False
        self.doing = "homing"
        self.follower.stand(self.clock.now(), min(at, self.timeline.total))

    # -- what stands in the way -------------------------------------------------

    def refusal(self) -> str:
        """Why the printer cannot begin now, in words for the person; "" when it can."""
        link, s = self.link, self.link.status
        if link.trouble == "code":
            return "Wrong access code"
        if link.trouble == "full":
            return "It takes no more connections"
        if not link.online:
            return "Can’t reach the printer"
        if not link.right_model:
            return "Not a full-size A1"
        if s.signed_only:
            return "Turn on Developer Mode"
        if s.busy:
            return "The printer is busy"
        if s.fault:
            return "Clear the printer’s fault"
        if not s.card:
            return "No card in the printer"
        if s.nozzle > COOL or s.nozzle_target > 0:
            return "Nozzle still hot"
        if self.program.homed and not (self.after and self.after.still_there):
            return "It may have lost its place: home first"
        return ""

    @property
    def still_there(self) -> bool:
        """The page is done and the printer still knows where it is: the next one need not home. Whatever leaves a doubt ends
        that for good: a stop, a pause (it parks the head past the wiper), a fault, another job, motors let go of, and a
        link that was lost, since it is also what a printer switched off and on looks like."""
        return self.step == "done" and self._steady

    # -- starting -----------------------------------------------------------------

    async def _start(self) -> None:
        if why := self.refusal():
            raise Refused(why)
        self.doing = "sending"
        self.on_change()
        try:
            plate = await work(packed, self.program, self.params)
            await self.link.upload(self.file, plate)
            self._on_card = True
            # Its own speed setting would scale every move.
            await self._try("print_speed", param="2")
            if self.over:  # called off while it was sent
                await self.off_the_card()
                return
            if why := self.refusal():  # someone else may have begun meanwhile
                raise Refused(why)
            # From here on the printer may begin at any moment, answer or not.
            self.sent, self._sent_at = True, self.clock.now()
            if not (await self.link.start(self.file, self.job)).ok:
                raise Refused("The printer refused the page")
        except (NoAnswer, OSError, EOFError) as error:
            log.warning("could not start: %s", error)
            self._not_started("Couldn’t send the page")
        except Refused as refused:
            self._not_started(str(refused))
        else:
            self._expect(STARTS_WITHIN, lambda: self._seen, "The printer didn’t start")
            self.on_change()

    async def off_the_card(self) -> None:
        """A page that does not home must not lie on the card for someone to start from the printer's own screen, when it may
        have lost its place."""
        if not (self.program.homed and self._on_card and self.link.online):
            return
        self._on_card = False
        try:
            await self.link.remove(self.file)
        except (OSError, EOFError) as error:
            log.warning("could not take %s off the card: %s", self.file, error)

    # -- telling the printer --------------------------------------------------------

    async def _go_on(self) -> None:
        passed = self.follower.passed
        self.doing = self._doing_next() or "resuming"
        self.on_change()
        try:
            if not (await self.link.command("resume", param="")).ok:
                raise NoAnswer("refused")
        except NoAnswer:
            if self.follower.passed == passed:
                self._failed("The printer didn’t answer")
            return
        self._expect(GOES_ON_WITHIN, lambda: self.follower.passed > passed, "The printer didn’t go on")

    async def _send(self, command: str, doing: str) -> None:
        was = self.paused
        self.doing, self.trouble = doing, ""
        self.on_change()
        try:
            if not (await self.link.command(command, param="")).ok:
                raise NoAnswer("refused")
        except NoAnswer:
            self._failed("The printer didn’t answer")
            return
        self._expect(GOES_ON_WITHIN, lambda: self.paused != was or self.over, "The printer didn’t answer")

    def _not_started(self, trouble: str) -> None:
        if not self._stop and not self.over:
            self.sent = self._seen
            self._failed(trouble)

    def _failed(self, trouble: str) -> None:
        self.doing, self.trouble = "", trouble
        self.on_change()

    def _expect(self, seconds: float, happened: Callable[[], bool], trouble: str) -> None:
        """If the printer does not follow in time, say so and let the person try again."""

        async def late() -> None:
            await self.clock.sleep(seconds)
            if not happened() and not self._stop and not self.over and self.link.online:
                self.sent = self._seen
                self._failed(trouble)

        self._late = _anew(self._late, late())

    async def _lift_and_stop(self) -> None:
        """Pen up, then stop, then pen up again once it has. Until it is so.

        The lift goes in between two lines of the file, with a rest behind it:
        without the rest the next stroke could bring the pen down again before
        the stop arrives. The printer's own pause is not used here. It parks
        the head at the far left, past the wiper.
        """
        while True:
            s = self.link.status
            if self.link.online and s.job == self.job and s.busy:
                self._seen = True
                if self._may_lift:
                    await self._lift(rest=0 if s.state == "PAUSE" else LIFT_TAKES * 3)
                    await self.clock.sleep(LIFT_TAKES)
                await self._try("stop", param="")
                await self._until(lambda: not self.link.status.busy, 8)
            elif self.link.online and (self._seen or self.clock.now() > self._sent_at + STARTS_WITHIN):
                break  # it stands, or it never began
            else:
                await asyncio.sleep(0.1)
        if s.job == self.job and self._may_lift:
            await self._lift()
        self._stop = None
        self._to("stopped", why=self.why)

    @property
    def _may_lift(self) -> bool:
        """It is homed, so a height means something. Before that no pen is in the holder either."""
        return self.program.homed or self.step not in self.before or self.follower.came_to("load pen")

    async def _lift(self, rest: float = 0) -> None:
        lines = ["G90", f"G1 Z{self.params.load_z:.1f} F1800", *([f"G4 S{rest:.0f}"] if rest else []), "M104 S0"]
        await self._try("gcode_line", param="\n".join(lines) + "\n")

    async def _try(self, command: str, **params) -> None:
        try:
            await self.link.command(command, wait=2, **params)
        except NoAnswer:
            log.warning("no answer to %s", command)

    async def _until(self, happened: Callable[[], bool], seconds: float) -> None:
        end = self.clock.now() + seconds
        while not happened() and self.clock.now() < end:
            await asyncio.sleep(0.05)

    # -- what the printer says --------------------------------------------------------

    def heard(self) -> None:
        """The link has something new: a report, or it came or went."""
        if not self.sent:
            return
        if not self.over:
            self._follow()
        s = self.link.status
        if not self.link.online or self.step == "done" and not (s.job == self.job and s.state == "FINISH" and s.homed and not s.fault):
            self._steady = False

    def _follow(self) -> None:
        now, s = self.clock.now(), self.link.status
        self.follower.link(self.link.online, now)
        if not self.link.online:
            return
        if self._found and s.state and not (s.job == self.job and s.busy):
            self._to("done" if s.job == self.job and s.state == "FINISH" else "stopped", why="It ended while the app was closed")
            return
        if s.job != self.job:
            if self._seen and s.busy and not self._stop:
                # Never ours to stop: only say so and let go.
                self._to("stopped", why="Another job is on the printer")
            return
        if s.busy:
            self._seen = True
        elif not self._seen:
            return  # still telling of the last time this page ran
        self.follower.hear(s, now)
        self._keep_cool(s, now)
        if self._stop:
            self.follower.stand(now)
        elif s.state == "RUNNING":
            self._moves(now)
        elif s.state == "PAUSE":
            self._pauses(s, now)
        elif s.state == "FINISH":
            self._to("done")
            self.follower.stand(now, self.timeline.total)
        elif s.state in ("FAILED", "IDLE"):
            self._to("stopped", why="The printer reported a fault" if s.fault else "Stopped at the printer")

    def _moves(self, now: float) -> None:
        f = self.follower
        if self._stands:
            # Told to go on, here or with the button on the printer's own screen.
            self._pass(now)
        while f.past_wait:
            wait, answered = f.wait, self._answered or self._found
            self._pass(now)
            if wait.kind in AT_WAIT and not answered:
                self._stop_soon("Nobody answered" if wait.lasts else "The printer didn’t wait")
                return
        self._found = False
        if f.wait and f.wait.lasts and f.at_wait:
            if self._ends is None:
                self._waits(f.wait, now)
        else:
            f.go(now)
        if self.paused:
            self.paused = self.doing = ""
            self.on_change()

    def _waits(self, wait: Wait, now: float) -> None:
        """It began a wait that ends by itself."""
        self.follower.stand(now, wait.seconds)
        self._ends = now + wait.lasts
        step = AT_WAIT.get(wait.kind)
        if not step:
            self.doing = "going on" if wait.kind == "same pen" else "homing"
            return
        self._to(step)

        async def unanswered() -> None:
            await self.clock.sleep(wait.lasts - STOP_BEFORE)
            if not self._answered:
                await self.stop("Nobody answered")

        self._unanswered = _anew(self._unanswered, unanswered())

    def _pass(self, now: float) -> None:
        """The next wait is over."""
        doing = self._doing_next()
        self._stands, self._ends, self._answered = False, None, False
        self.follower.pass_wait(now)
        self._to(self.step if doing else "writing", doing=doing)

    def _doing_next(self) -> str:
        """What the machine does after the next wait; "" for writing the page."""
        here, *after = self.timeline.waits[self.follower.passed :]
        if here.kind == "empty holder":
            return "homing"
        return "to the corner" if after and after[0].kind == "check dot" else ""

    def _pauses(self, s: Status, now: float) -> None:
        f, wait = self.follower, self.follower.wait
        until_resume = bool(wait) and not wait.lasts
        by = s.paused_by
        if not by:
            # It does not say who paused it: the file, if it was about there.
            by = "file" if until_resume and self.doing != "pausing" and f.at(now) > wait.seconds - 8 else "hand"
        if by == "file" and until_resume:
            f.stand(now, wait.seconds)
            if not self._stands:
                self._stands = True
                self._to(AT_WAIT[wait.kind])
        elif not self.paused:
            f.stand(now)
            self.paused, self.doing, self._steady = by, "", False
            self.on_change()

    def _keep_cool(self, s: Status, now: float) -> None:
        """The printer's own pause warms the nozzle, and paper lies under it."""
        if s.nozzle_target > 0 and now - self._cooled > COOL_AGAIN_EVERY:
            self._cooled = now
            asyncio.ensure_future(self._try("gcode_line", param="M104 S0\nM140 S0\n"))
        if s.nozzle <= COOL or s.state != "RUNNING":
            self._warm = None
        elif self._warm is None or s.nozzle < self._warm[1] - 1:
            self._warm = (now, s.nozzle)
        elif now - self._warm[0] > WARM_FOR and not self._stop:
            self._stop_soon("The nozzle stays warm")

    def _stop_soon(self, why: str) -> None:
        asyncio.ensure_future(self.stop(why))

    def _to(self, step: str, *, why: str = "", doing: str = "") -> None:
        self.step, self.doing, self.why, self.trouble = step, doing, why, ""
        if self.over:
            self.paused, self._stands, self._ends = "", False, None
            self.follower.stand(self.clock.now())
        self.on_change()

    async def close(self) -> None:
        self.after = None  # or every page would keep all the pages before it
        for task in (self._late, self._stop, self._unanswered):
            if task:
                task.cancel()

    # -- for the screen ------------------------------------------------------------------

    def pens(self) -> tuple[int | None, int | None]:
        """The pen this is about, in the holder or asked for now, and the one that was in before it."""
        waits, passed = self.timeline.waits, self.follower.passed
        been = [w.pen for w in waits[:passed] if w.kind in PEN_GOES_IN]
        if self.step == "swap" and self.doing != "to the corner" and self.follower.wait and self.follower.wait.kind == "swap pen":
            been.append(self.follower.wait.pen)
        if not been:
            return next((w.pen for w in waits if w.kind in PEN_GOES_IN), None), None
        return been[-1], been[-2] if len(been) > 1 else None

    def snapshot(self) -> dict:
        now, f = self.clock.now(), self.follower
        at = f.at(now)
        pen, out = self.pens()
        ahead = sum(w.lasts for w in self.timeline.waits[f.passed :])
        stroke, _ = self.program.inked(self.program.at(at))
        return {
            "job": self.job,
            "step": self.step,
            "before": self.before,
            "homed": self.program.homed,
            "stillThere": self.still_there,
            "doing": self.doing,
            "sent": self.sent,
            "paused": self.paused,
            "why": self.why,
            "trouble": self.trouble,
            "fault": self.link.status.fault if self.paused == "fault" or self.step == "stopped" else "",
            "refusal": "" if self.sent else self.refusal(),
            "pen": pen,
            "out": out,
            "steps": [AT_WAIT[w.kind] for w in self.timeline.waits if w.kind in AT_WAIT],
            "passed": sum(w.kind in AT_WAIT for w in self.timeline.waits[: f.passed]),
            "countdown": None if self._ends is None else round(max(self._ends - now, 0), 1),
            "linked": self.link.online,
            "at": round(at, 3),
            "limit": round(f.limit, 3),
            "pace": round(f.pace * self.clock.speed, 4),
            "running": f.running,
            "total": round(self.timeline.total, 1),
            "ahead": ahead,  # seconds of standing still that are still to come
            "left": round((self.timeline.total - at) / f.pace + ahead, 1),
            "stroke": int(stroke),
            # Whether the holder was seen to fit where the printer's own pause parks it.
            "mayPause": self.params.wiper_clear,
        }


def _anew(old: asyncio.Task | None, work) -> asyncio.Task:
    if old:
        old.cancel()
    return asyncio.create_task(work)
