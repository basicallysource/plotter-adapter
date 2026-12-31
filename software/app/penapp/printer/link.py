"""One printer's connection: its reports as they come, and commands to it.

MQTT inside TLS on port 8883, user "bblp", the access code as the password.
The printer takes commands only with LAN Only and Developer Mode on.
"""

from __future__ import annotations

import asyncio
import json
import logging
import ssl
import sys
import uuid
from typing import Callable

import paho.mqtt.client as mqtt

from ..clock import Clock
from . import files
from ..printers import FULL_SIZE_A1
from .report import Answer, Report, Status

log = logging.getLogger("penapp.printer")

# Silence this long is as good as no link. A busy A1 says something every
# second or two; a quiet one is asked for everything after ASK_AFTER.
SILENT_AFTER = 20.0
ASK_AFTER = 10.0
ANSWER_WITHIN = 6.0
WRONG_CODE = {"Bad user name or password", "Not authorized"}

class NoAnswer(Exception):
    """The printer did not answer a command in time, or there is no link."""


class PrinterLink:
    def __init__(self, host: str, serial: str, code: str, clock: Clock, *, port: int = 8883, files_port: int = 990):
        self.host, self.serial, self._code = host, serial, code
        self.port, self.files_port = port, files_port
        self.clock = clock
        self.on_change: Callable[[], None] = lambda: None
        self._report = Report()
        self._heard = float("-inf")
        self._asked = float("-inf")
        self._connected = False
        self._trouble = ""
        self._sequence = 1000
        self._waiting: dict[tuple[str, str, str], asyncio.Future[Answer]] = {}
        self._loop: asyncio.AbstractEventLoop | None = None
        self._watch: asyncio.Task | None = None
        self._was_online = False
        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"a1pen-{uuid.uuid4().hex[:8]}")
        self._client.username_pw_set("bblp", code)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        self._client.tls_set_context(context)
        self._client.reconnect_delay_set(1, 8)
        self._client.on_connect = self._on_connect
        self._client.on_connect_fail = self._on_connect_fail
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message

    # -- what is known ----------------------------------------------------

    @property
    def status(self) -> Status:
        return self._report.status

    @property
    def online(self) -> bool:
        return self._connected and self.clock.now() - self._heard < SILENT_AFTER

    @property
    def trouble(self) -> str:
        """Why there is no link: "code" turned away, "full" (it is there but takes no
        connection, as when too many are open), "unreachable", or "" when it is not known."""
        return self._trouble

    @property
    def right_model(self) -> bool:
        return self.serial.startswith(FULL_SIZE_A1)

    # -- connection -------------------------------------------------------

    def open(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._client.connect_async(self.host, self.port, keepalive=10)
        self._client.loop_start()
        self._watch = self._loop.create_task(self._keep_watch())

    async def close(self) -> None:
        self.on_change = lambda: None
        if self._watch:
            self._watch.cancel()
        self._client.disconnect()  # its thread ends by itself

    async def _keep_watch(self) -> None:
        """Ask a quiet printer for everything, and say when it comes or goes."""
        while True:
            now = self.clock.now()
            quiet = now - max(self._heard, self._asked)
            if self._connected and quiet > ASK_AFTER:
                self.ask_everything()
            self._say_if_changed()
            await asyncio.sleep(0.25)

    def _say_if_changed(self) -> None:
        if self.online != self._was_online:
            self._was_online = self.online
            self.on_change()

    def ask_everything(self) -> None:
        self._asked = self.clock.now()
        self._publish({"pushing": {"sequence_id": self._next(), "command": "pushall"}})

    # These four run on the MQTT thread and hand over to the loop.

    def _on_connect(self, client, _userdata, _flags, reason, _properties) -> None:
        if reason.is_failure:
            self._loop.call_soon_threadsafe(self._set_trouble, "code" if str(reason) in WRONG_CODE else "full")
            return
        client.subscribe(f"device/{self.serial}/report", 0)
        self._loop.call_soon_threadsafe(self._came_up)

    def _on_connect_fail(self, _client, _userdata) -> None:
        # Called while the error is being handled. An answer of any kind means that something is there.
        there = isinstance(sys.exception(), (ConnectionError, ssl.SSLError)) and not isinstance(sys.exception(), TimeoutError)
        self._loop.call_soon_threadsafe(self._set_trouble, "full" if there else "unreachable")

    def _on_disconnect(self, _client, _userdata, _flags, _reason, _properties) -> None:
        self._loop.call_soon_threadsafe(self._went_down)

    def _on_message(self, _client, _userdata, message) -> None:
        try:
            body = json.loads(message.payload)
        except ValueError:
            return
        if isinstance(body, dict):
            self._loop.call_soon_threadsafe(self._take, body)

    def _set_trouble(self, trouble: str) -> None:
        if trouble != self._trouble:
            self._trouble = trouble
            self.on_change()

    def _came_up(self) -> None:
        self._connected, self._trouble = True, ""
        self.ask_everything()

    def _went_down(self) -> None:
        if not self._connected and not self._trouble:
            self._set_trouble("full")  # it let us in and hung up before a word
        self._connected = False
        self._say_if_changed()

    def _take(self, body: dict) -> None:
        self._heard = self.clock.now()
        self._was_online = self.online
        answer = self._report.fold(body)
        if answer:
            waiting = self._waiting.pop((answer.section, answer.command, answer.sequence), None)
            if waiting and not waiting.done():
                waiting.set_result(answer)
        self.on_change()

    # -- commands ---------------------------------------------------------

    def _next(self) -> str:
        self._sequence += 1
        return str(self._sequence)

    def _publish(self, message: dict) -> None:
        if not self._connected:
            raise NoAnswer("no link to the printer")
        self._client.publish(f"device/{self.serial}/request", json.dumps(message), qos=0)

    async def command(self, name: str, wait: float = ANSWER_WITHIN, **params) -> Answer:
        """Send one print command and wait for the printer's answer to it."""
        sequence = self._next()
        future: asyncio.Future[Answer] = asyncio.get_running_loop().create_future()
        key = ("print", name, sequence)
        self._waiting[key] = future
        try:
            self._publish({"print": {"sequence_id": sequence, "command": name, **params}})
            return await asyncio.wait_for(future, wait)
        except asyncio.TimeoutError:
            raise NoAnswer(f"no answer to {name}") from None
        finally:
            self._waiting.pop(key, None)

    async def gcode(self, line: str, wait: float = ANSWER_WITHIN) -> Answer:
        return await self.command("gcode_line", wait=wait, param=line + "\n")

    async def upload(self, name: str, data: bytes) -> None:
        await asyncio.to_thread(files.upload, self.host, self.files_port, self._code, name, data)

    async def remove(self, name: str) -> None:
        await asyncio.to_thread(files.remove, self.host, self.files_port, self._code, name)

    async def start(self, file: str, job: str) -> Answer:
        """Start a file that is on the card already."""
        return await self.command(
            "project_file",
            wait=15,
            param="Metadata/plate_1.gcode",
            url=f"file:///sdcard/{file}",
            file=file,
            subtask_name=job,
            project_id="0",
            profile_id="0",
            task_id="0",
            subtask_id="0",
            bed_type="auto",
            # Everything the printer would like to do by itself first is off:
            # a sheet of paper is on the bed.
            bed_leveling=False,
            bed_levelling=False,
            flow_cali=False,
            vibration_cali=False,
            layer_inspect=False,
            timelapse=False,
            use_ams=False,
            ams_mapping=[],
        )
