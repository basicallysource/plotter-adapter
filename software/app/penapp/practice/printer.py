"""The practice printer as a whole: its reports, its answers, its faults."""

from __future__ import annotations

import asyncio
import functools
import io
import json
import ssl
import subprocess
import tempfile
import zipfile
from pathlib import Path

from ..clock import Clock
from .broker import Broker
from .camera import PracticeCamera
from .machine import Machine
from .storage import Storage

SERIAL = "039PRACTICE0001"
CODE = "letmein1"
PLATE = "Metadata/plate_1.gcode"


class PracticePrinter:
    """An A1 that is not there.

    `counts_lines`: whether it reports the line of the file it is on. The real
    one is said to leave that at 0, so this one does too unless told.
    `counts_layers`: whether it reports the layers the file announces.
    """

    def __init__(self, clock: Clock, *, report_every: float = 1.0, counts_lines: bool = False, counts_layers: bool = True):
        self.clock = clock
        self.machine = Machine(clock)
        self.report_every, self.counts_lines, self.counts_layers = report_every, counts_lines, counts_layers
        self.broker = Broker("bblp", CODE, self._take)
        self.storage = Storage("bblp", CODE)
        self.camera = PracticeCamera(clock, self.machine, CODE)
        self._said: dict = {}
        self._talk: asyncio.Task | None = None
        self._ticks = 0
        self._cut: asyncio.Task | None = None
        self.commands: list[str] = []  # every command it was sent, in order

    async def open(self) -> None:
        context = _certificate()
        await self.broker.open(context)
        self.storage.open(context)
        await self.camera.open(context)
        self._talk = asyncio.create_task(self._report())

    async def close(self) -> None:
        for task in (self._talk, self._cut, self.machine._run):
            if task:
                task.cancel()
        await self.broker.close()
        await self.camera.close()
        await asyncio.to_thread(self.storage.close)

    # -- what may go wrong --------------------------------------------------

    def cut_link(self, seconds: float) -> None:
        """The network is gone for so long; the machine goes on by itself."""
        self.broker.answers = self.storage.answers = self.camera.answers = False
        self.broker.cut()
        self.camera.cut()

        async def back() -> None:
            await self.clock.sleep(seconds)
            self.broker.answers = self.storage.answers = self.camera.answers = True

        self._cut = asyncio.create_task(back())

    def switch_off(self, seconds: float) -> None:
        """Off, and on again after so long: it has forgotten its job and where it is."""
        self.machine.off()
        self.cut_link(seconds)

    # -- talking ------------------------------------------------------------

    def _state(self) -> dict:
        m = self.machine
        self._ticks += 1
        return {
            "gcode_state": m.state,
            "subtask_name": m.job,
            "gcode_file": m.file,
            "mc_percent": m.percent,
            "mc_remaining_time": m.minutes,
            "layer_num": m.layer if self.counts_layers else 0,
            "mc_print_line_number": str(m.line if self.counts_lines else 0),
            "stg_cur": m.stage,
            "print_error": m.error,
            "nozzle_temper": round(m.warmth() + (self._ticks % 5) * 0.03125, 5),
            "nozzle_target_temper": m.nozzle_target,
            "spd_lvl": 2,
            "home_flag": 0x100 | (7 if m.homed else 0),  # its other bits tell of the card and more
            "sdcard": True,
            "fun": "0",
            "wifi_signal": f"-{44 + self._ticks % 3}dBm",
        }

    async def _report(self) -> None:
        while True:
            state = self._state()
            anew = state["gcode_state"] != self._said.get("gcode_state")  # then it tells everything, as the real one has been seen to
            changed = state if anew else {k: v for k, v in state.items() if self._said.get(k) != v}
            if changed:
                self._said = state
                self._say({"print": {**changed, "command": "push_status", "msg": 1}})
            await self.clock.sleep(self.report_every)

    def _say(self, message: dict) -> None:
        self.broker.publish(f"device/{SERIAL}/report", json.dumps(message).encode())

    def _take(self, topic: str, payload: bytes) -> None:
        if topic != f"device/{SERIAL}/request":
            return
        message = json.loads(payload)
        if "pushing" in message:
            self._say({"print": {**self._state(), "command": "push_status", "msg": 0}})
            return
        body = message.get("print")
        if not body:
            return
        self.commands.append(body["command"])
        why = self._obey(body)
        answer = {"command": body["command"], "sequence_id": body["sequence_id"], "result": "failed" if why else "success"}
        if why:
            answer["reason"] = why
        self._say({"print": answer})

    def _obey(self, body: dict) -> str:
        m, command = self.machine, body["command"]
        if command == "pause":
            m.pause()
        elif command == "resume":
            m.resume()
        elif command == "stop":
            m.stop()
        elif command == "gcode_line":
            m.gcode(body["param"])
        elif command == "project_file":
            data = self.storage.files.get(body["file"])
            if data is None or body["url"] != f"file:///sdcard/{body['file']}":
                return "no such file"
            with zipfile.ZipFile(io.BytesIO(data)) as plate:
                lines = plate.read(body["param"]).decode().splitlines()
            return m.start(lines, body["subtask_name"], body["file"])
        elif command not in ("print_speed", "clean_print_error"):
            return "unknown command"
        return ""


@functools.lru_cache(maxsize=1)
def _certificate() -> ssl.SSLContext:
    """A certificate signed by itself, as the printer's is, made fresh for each start of the app."""
    with tempfile.TemporaryDirectory() as folder:
        key, cert = Path(folder, "key.pem"), Path(folder, "cert.pem")
        subprocess.run(
            ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2"]
            + ["-subj", "/CN=practice", "-keyout", str(key), "-out", str(cert)],
            check=True,
            capture_output=True,
        )
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        # The real one speaks 1.2; there a data connection can carry on the
        # control connection's session.
        context.maximum_version = ssl.TLSVersion.TLSv1_2
        return context
