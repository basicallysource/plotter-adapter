"""The app itself: one page, one printer, at most one run. The web server only passes words on."""

from __future__ import annotations

import asyncio
import json
import logging
import pickle
import re
import shutil
import subprocess
import time
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from typing import Callable

import pymupdf

from . import picture
from .clock import Clock
from .engine import HANDS, a1pen, work
from .lapse import Lapse
from .page import Page, Source, Unreadable
from .pens import LEAST_PRESS, RealPen, measured, pens, read_off, save, written_down
from .practice import PracticePrinter
from .practice.printer import CODE as PRACTICE_CODE
from .practice.printer import SERIAL as PRACTICE_SERIAL
from .printer import Camera, PrinterLink
from .printers import Printer, Printers
from .run import Refused, Run, packed

log = logging.getLogger("penapp")

# The three that carry a pen in the holder, and how thick a barrel each takes, mm.
ADAPTERS = [["Thin", 7.0, 10.5], ["Medium", 10.0, 14.5], ["Thick", 14.0, 18.5]]
KINDS = {".pdf": "pdf", ".svg": "svg", ".txt": "text", ".md": "text", ".text": "text"}


class App:
    def __init__(self, local: Path, *, practice: PracticePrinter | None = None):
        """`local` is the folder with all that is this computer's own: printers, pens, the page under way."""
        self.local = local
        (local / "pages").mkdir(parents=True, exist_ok=True)
        self.printers = Printers(local)
        self.printer: Printer | None = self.printers.chosen  # None: the practice printer
        self.params = self._params()
        self.clock = Clock()
        self.practice = practice
        self.link: PrinterLink | None = None
        self.run: Run | None = None
        self.last: tuple[Run, str] | None = None  # the page before, while the printer still knows where it is, and the pen it left in
        self.lapse: Lapse | None = None  # of the page under way, or the one before
        self._remembered = 0.0
        self.listeners: set[Callable[[], None]] = set()
        self.page = Page(self.params, pens(local), self.changed)
        self.page.film = not self._no_film.exists()

    async def open(self) -> None:
        await self._connect()
        await self._find_run()
        for folder in self._lapses.glob("*"):  # what an app that ended in between has left
            if time.time() - folder.stat().st_mtime > 86400:
                shutil.rmtree(folder, ignore_errors=True)

    async def _connect(self) -> None:
        self.printer = p = self.printers.chosen
        self._refit()
        if p:
            self.clock = Clock()
            self.link = PrinterLink(p.host, p.serial, p.code, self.clock, port=p.port, files_port=p.files_port)
            self.camera = Camera(p.host, p.code, self.clock, port=p.camera_port)
        else:
            self.practice = self.practice or PracticePrinter(self.clock)
            self.clock = self.practice.clock
            self.practice.machine.touch_z = self.params.tip_z(0)
            self.practice.machine.wiper_clear = self.params.wiper_clear
            await self.practice.open()
            self.link = PrinterLink(
                "127.0.0.1", PRACTICE_SERIAL, PRACTICE_CODE, self.clock,
                port=self.practice.broker.port, files_port=self.practice.storage.port,
            )
            self.camera = Camera("127.0.0.1", PRACTICE_CODE, self.clock, port=self.practice.camera.port)
        self.link.on_change = self._heard
        self.link.open()

    def _params(self):
        """Where everything is, with the holder on the plate that this printer has."""
        return a1pen.params(mount=self.printers.mounts()[self.printer.serial if self.printer else ""])

    def _refit(self) -> None:
        self.last = None
        self.params = self._params()
        self.page.refit(self.params)

    async def close(self) -> None:
        if self.run:
            await self.run.close()
        if self.lapse:
            self.lapse.close()
        await self._disconnect()

    async def _disconnect(self) -> None:
        await self.link.close()
        if self.practice:
            await self.practice.close()
            self.practice = None

    async def choose(self, serial: str, host: str = "", code: str = "") -> None:
        """Another printer, or the same one anew with another address or code. "" is the practice printer.

        While a page is written only the printer that writes it can be linked anew.
        """
        if not (self.printer and serial == self.printer.serial):
            self._free()
        self.printers.choose(serial)
        if serial:
            self.printers.change(serial, host.strip(), code.strip())
        await self._disconnect()
        await self._connect()
        if self.run:
            self.run.relink(self.link)
            if self.lapse:
                self.lapse.close()
                self.lapse.look_at(self.camera)
        self.changed()

    def mount_on(self, serial: str, mount: str) -> None:
        """What the holder of a printer is screwed to. Someone took it off for that, so the printer homes again."""
        if self.printers.mounts().get(serial) == mount:
            return
        self._free()
        self.printers.mount_on(serial, mount)
        self._refit()
        self.changed()

    def changed(self) -> None:
        for listener in list(self.listeners):
            listener()

    def _heard(self) -> None:
        if self.last:
            self.last[0].heard()
        if self.run:
            self.run.heard()
            self._remember()
            s = self.link.status
            if self.lapse and self.run.sent and s.job == self.run.job and s.state == "RUNNING":
                self.lapse.hear(s.layer)
        self.changed()

    def _ran(self) -> None:
        """Something changed about the run, or the pictures of it."""
        run, lapse = self.run, self.lapse
        if run and lapse:
            if run.over and run.sent:
                lapse.end(run.step == "done")
            elif run.over:
                lapse.drop()
            elif lapse.absent and not run.sent:
                lapse.end(True)
                self._without = asyncio.create_task(self._without_stops())
        self.changed()

    async def _without_stops(self) -> None:
        """There is no camera: the page need not stand still for it."""
        run = self.run
        program, _ = await work(self.page.make, run.program.homed, False)
        if program and run is self.run and not (run.sent or run.doing or run.over):
            self.page.follow(program)
            run.rewrite(program)
            self.changed()

    # -- the page -----------------------------------------------------------------

    @property
    def locked(self) -> bool:
        """A run holds the page: it may not change under it."""
        return self.run is not None

    async def open_file(self, name: str, data: bytes) -> None:
        self._free()
        name = Path(name).name or "Page"
        kind = KINDS.get(Path(name).suffix.lower())
        if not kind:
            raise Unreadable("Only PDF, SVG and text")
        path = self._keep(name, data)
        sheets = 1
        if kind == "pdf":
            try:
                with pymupdf.open(path) as document:
                    sheets = document.page_count
            except Exception as error:
                raise Unreadable() from error
        await self.page.open(Source(path, name, kind, {"page": 0} if kind == "pdf" else {}, sheets))

    async def write_letter(self, text: str, options: dict) -> None:
        self._free()
        if not text.strip():
            self.page.clear()
            return
        path = self._keep("Letter.txt", text.encode())
        try:
            await self.page.open(Source(path, "Letter", "text", options))
        except Unreadable as error:
            self.page.refuse(str(error))

    async def fill(self, answers: dict) -> None:
        """What a person wrote in the blanks of a form."""
        self._free()
        source = self.page.source
        if source and source.kind == "pdf":
            kept = {k: v for k, v in answers.items() if v not in ("", None, False)}
            await self.page.open(replace(source, options={**source.options, "answers": kept}))

    def blanks(self) -> list[dict]:
        """The blanks of a form, in the order its maker gave them, which is the one people know
        from every PDF reader: down a column of names, not across into the next one."""
        source = self.page.source
        if not source or source.kind != "pdf":
            return []
        sheet = source.options.get("page", 0)
        with pymupdf.open(source.path) as document:
            order = {name: i for i, name in reversed([*enumerate(w.field_name for w in document[sheet].widgets())])}
        return sorted(a1pen.blanks(str(source.path), sheet), key=lambda b: order.get(b["name"], len(order)))

    async def turn_to(self, sheet: int) -> None:
        self._free()
        source = self.page.source
        if source and source.kind == "pdf" and 0 <= sheet < source.sheets:
            await self.page.open(replace(source, options={"page": sheet}))

    def _free(self) -> None:
        if self.locked:
            raise Refused("A page is being written")

    def _keep(self, name: str, data: bytes) -> Path:
        folder = self.local / "pages"
        path = folder / f"page{Path(name).suffix.lower()}"
        path.write_bytes(data)
        return path

    # -- pens ---------------------------------------------------------------------

    async def open_test(self, which: str, pens: list[str]) -> None:
        """A page that measures: "corners" or "heights" for where one pen's tip is, "pens" for how up to six of them write."""
        self._free()
        if which not in ("corners", "heights", "pens") or not 1 <= len(set(pens)) == len(pens) <= (6 if which == "pens" else 1):
            raise ValueError(which)
        await self.page.open(Source(Path(which), "Pen test" if which == "pens" else f"{which.capitalize()} page", "test", {"pens": pens}))
        if which == "pens":  # to be read once it is written, today or later
            self._last_test.write_text(json.dumps({"date": date.today().isoformat(), "pens": pens}))

    @property
    def _last_test(self) -> Path:
        return self.local / "pen-test.json"

    def test_to_read(self) -> dict | None:
        """The last pen test: what to look at on it, and that piece of the page as lines."""
        if not self._last_test.exists():
            return None
        kept = json.loads(self._last_test.read_text())
        by_id = {p.id: p for p in self.page.choice}
        if not all(p in by_id for p in kept["pens"]):
            return None  # one of them is gone
        job = a1pen.load("pens", "test", pens=[by_id[p].for_engine() for p in kept["pens"]])
        lines = [(s.pen, [(round(float(x), 2), round(float(y), 2)) for x, y in s.points]) for s in job.strokes]

        def seen(reading) -> list:
            x0, y0, x1, y1 = reading["box"]
            return [(pen == reading["pen"], p) for pen, p in lines  # the numbers beside them are the finest pen's
                    if min(x for x, _ in p) < x1 and max(x for x, _ in p) > x0 and min(y for _, y in p) < y1 and max(y for _, y in p) > y0]

        return {**kept, "readings": [{**r, "pen": kept["pens"][r["pen"]], "lines": seen(r)} for r in a1pen.readings(job)]}

    def read_test(self, answers: dict[str, dict]) -> None:
        """What a person saw on the pen test: for each pen, the choice made at each reading."""
        self._new_pens([read_off(p, answers.get(p.id) or {}) for p in self.page.choice])

    def write_down(self, pen: str, **told) -> str:
        """A pen of their own, or a change to one; says which it is."""
        choice = written_down(self.page.choice, pen, self.params, **told)
        self._new_pens(choice)
        return pen or choice[0].id

    def remove_pen(self, pen: str) -> None:
        choice = [p for p in self.page.choice if p.id != pen]
        if not choice:
            raise Refused("One pen has to stay")
        self._new_pens(choice)

    def measure(self, pen: str, **numbers: float) -> None:
        """Keep what a person measured on a pen's corners and heights pages."""
        self._new_pens([measured(p, **numbers) if p.id == pen else p for p in self.page.choice])

    def _new_pens(self, choice: list[RealPen]) -> None:
        self._free()
        save(self.local, choice)
        self.page.rechoose(choice)
        self.changed()

    # -- the run ---------------------------------------------------------------------

    @property
    def goes_on(self) -> bool:
        """The page can follow the last one with the pen that is in: the printer still knows where it is."""
        return bool(self.last and self.last[0].still_there and [p.id for p in self.page.order[:1]] == [self.last[1]])

    def _ready(self) -> None:
        self._free()
        if self.page.planning or not self.page.program:
            raise Refused(self.page.problem or "Nothing to write")

    def begin(self) -> None:
        self._ready()
        self._begin()

    async def begin_next(self) -> None:
        """With the pen that is still in, and without homing."""
        self._ready()
        program, problem = await work(self.page.make, True)
        self._ready()  # it took a moment
        if not self.goes_on:
            raise Refused("Take the pen out: it has to home first")
        if not program:
            raise Refused(problem)
        self.page.follow(program)
        self._begin(after=self.last[0])

    def _begin(self, after: Run | None = None, lapse: str = "") -> None:
        self.run = Run(self.link, self.clock, self.page.program, self.params, self._ran, after)
        self._remembered = -5.0  # seconds of the program that are on record for this run
        self.lapse = None
        if self.page.program.shots:
            name = re.sub(r"[^\w ().-]+", " ", Path(self.page.source.name).stem)[:60].strip()
            name = lapse or f"{datetime.now():%Y-%m-%d %-I.%M.%S %p} {name}".strip()
            self.lapse = Lapse(self.camera, self.clock, self.page.program, self._lapses / name, self._films / f"{name}.mp4", self._ran)
        self.changed()

    async def home_first(self) -> None:
        """Someone is not sure that nothing was pushed: the same page from the top, with the pen out."""
        run = self._run()
        if run.sent or not run.program.homed:
            raise Refused("A page is being written")
        await self.stop()
        self.last = None
        await self.page.planned()
        self.begin()

    async def answer(self, step: str) -> None:
        if self.practice and self.run and self.run.step == step:
            # The person's hands, for the printer that is not there.
            machine = self.practice.machine
            machine.pen_in = {"empty": False, "pen": True, "swap": True}.get(step, machine.pen_in)
            if step in ("board", "sheet") and not self.page.start_at:
                machine.drawn.clear()
        await self._run().answer(step)
        self._remember()

    @property
    def _under_way(self) -> Path:
        return self.local / "run.json"

    @property
    def _under_way_program(self) -> Path:
        return self.local / "run.pickle"

    def _remember(self) -> None:
        """Keep what is under way and how far it is, in case the app is closed."""
        run = self.run
        if not run or not run.sent or run.over or run.follower.known < self._remembered + 5:
            return
        if self._remembered < 0:
            for path in (self._under_way, self._under_way_program):
                path.touch(mode=0o600)  # what was written in a form is in them
            # The program itself, not only how to make it: the printer has this one.
            self._under_way_program.write_bytes(pickle.dumps(run.program))
        self._remembered = run.follower.known
        lapse = self.lapse.folder.name if self.lapse else ""
        self._under_way.write_text(json.dumps({"at": self._remembered, "page": self.page.recipe(), "lapse": lapse}))

    async def _find_run(self) -> None:
        """Take up a run again that was under way when the app was closed."""
        if not self._under_way.exists():
            return
        try:
            kept = json.loads(self._under_way.read_text())
            program = pickle.loads(self._under_way_program.read_bytes())  # written by this app, on this computer
            await self.page.make_again(kept["page"])
            self.page.follow(program)
            self._begin(lapse=kept.get("lapse", ""))
            self.run.find(float(kept["at"]))
        except Exception as error:  # whatever is wrong with it, the app must open
            log.warning("the last run cannot be followed again: %s", error)
            self.run = None
            self._forget()

    def _forget(self) -> None:
        for path in (self._under_way, self._under_way_program):
            path.unlink(missing_ok=True)

    def _run(self) -> Run:
        if not self.run:
            raise Refused("No page is being written")
        return self.run

    async def pause(self) -> None:
        await self._run().pause()

    async def resume(self) -> None:
        await self._run().resume()

    async def stop(self, why: str = "") -> None:
        run = self._run()
        await run.stop({"dry": "The pen left no solid line"}.get(why, ""))
        if run.over and not run.sent:
            await self.leave()

    async def leave(self) -> None:
        """Back to the page, once a run is over, or cannot be stopped from here."""
        run = self._run()
        if not (run.over or run.lost):
            raise Refused("A page is being written")
        await run.close()
        await run.off_the_card()
        if run.sent:
            self.last = (run, self.page.order[run.pens()[0]].id) if run.still_there else None
        self.run = None
        self._forget()
        self.page.let_go()

    async def again(self, start_at: int) -> None:
        """Go on from a stroke, on the same sheet: get ready anew, from the top."""
        await self.leave()
        self.page.set(start_at=start_at)
        await self.page.planned()
        self.begin()

    def file(self) -> tuple[str, bytes]:
        """The page as the file the printer runs, to carry over on a card. It homes, whenever it is started, and stops for no camera."""
        self._ready()
        program, problem = self.page.make(film=False)
        if not program:
            raise Refused(problem)
        return Path(self.page.source.name).stem, packed(program, self.params)

    # -- time-lapses --------------------------------------------------------------------

    @property
    def _lapses(self) -> Path:
        return self.local / "pages" / "lapse"

    @property
    def _films(self) -> Path:
        return self.local / "pages" / "films"

    @property
    def _no_film(self) -> Path:
        """There while the switch is off."""
        return self.local / "no-time-lapse"

    def film_on(self, on: bool) -> None:
        self._free()
        if on:
            self._no_film.unlink(missing_ok=True)
        else:
            self._no_film.touch()
        self.page.film = on
        self.page.replan()
        self.changed()

    def films(self) -> list[Path]:
        """All of them, the newest last."""
        return sorted((p for p in self._films.glob("*.mp4") if not p.name.endswith(".new.mp4")), key=lambda p: p.stat().st_mtime)

    def show_film(self) -> None:
        """The newest one, in the Finder."""
        if films := self.films():
            self.reveal(films[-1])

    @staticmethod
    def reveal(path: Path) -> None:
        subprocess.Popen(["/usr/bin/open", "-R", str(path)])

    # -- for the screen -----------------------------------------------------------------

    def drawing(self) -> bytes:
        return picture.drawing(self.page.drawn) if self.page.drawn else picture.drawing(a1pen.Job("", []))

    def program(self) -> bytes | None:
        return picture.timed(self.page.program, self.params, self.page.start_at) if self.page.program else None

    def machine(self) -> dict:
        """What never changes: the sheet, the bed and what stands on it."""
        p = self.params
        return {
            "sheet": p.sheet,
            "lies": p.lies,  # the sheet on the bed, and which way up
            "upright": p.upright,
            "penFromNozzle": [p.pen_dx, p.pen_dy],
            "board": [p.board_box.x0, p.board_box.y0, p.board_box.x1, p.board_box.y1],
            "clamps": [[c.x0, c.y0, c.x1, c.y1] for c in p.clamps],
            "pens": [x.shown() for x in self.page.choice],
            "adapters": ADAPTERS,
            "press": {"kinds": p.press, "least": LEAST_PRESS, "most": round(p.most_press, 2)},
            "frame": a1pen.FRAME,
            "hands": list(HANDS),
        }

    def snapshot(self) -> dict:
        link = self.link
        return {
            "printer": {
                "practice": self.printer is None,
                "serial": self.printer.serial if self.printer else "",
                "name": self.printer.name if self.printer else "Practice printer",
                "all": [{"serial": p.serial, "name": p.name, "host": p.host, "coded": bool(p.code)} for p in self.printers.all()],
                "mounts": self.printers.mounts(),
                "online": link.online,
                "trouble": link.trouble,
                "state": link.status.state,
                "pace": self.clock.speed,
            },
            "page": self.page.snapshot(),
            "run": self.run.snapshot() if self.run else None,
            "goesOn": self.goes_on,
            "lapse": {"on": self.page.film, "films": len(self.films()), **(self.lapse.snapshot() if self.lapse else {})},
        }
