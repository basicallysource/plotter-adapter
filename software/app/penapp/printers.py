"""The printers this computer knows, by name, and the one that is chosen.

`printers.json` in the app's folder, readable by its owner only:

    [{ "name": "...", "serial": "039...", "host": "...", "access_code": "..." }]

The codes are never shown, never logged and never reach the window. A list
without codes works too: the window asks for one, once.

`mounts.json` beside it says what the holder of each is screwed to.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from .engine import a1pen

# Serial numbers begin with the model.
FULL_SIZE_A1 = "039"


@dataclass(frozen=True)
class Printer:
    name: str
    serial: str
    host: str = field(repr=False)
    code: str = field(default="", repr=False)
    port: int = 8883
    files_port: int = 990
    camera_port: int = 6000


class Printers:
    def __init__(self, folder: Path):
        self._list, self._choice, self._mounts = folder / "printers.json", folder / "printer-chosen.json", folder / "mounts.json"

    def all(self) -> list[Printer]:
        """The full-size A1s among them; nothing else can carry this holder."""
        found = [
            Printer(str(p.get("name") or "A1"), str(p.get("serial", "")).upper(), str(p.get("host", "")), str(p.get("access_code", "")),
                    int(p.get("port", 8883)), int(p.get("files_port", 990)), int(p.get("camera_port", 6000)))
            for p in self._read(self._list, [])
        ]
        return [p for p in found if p.serial.startswith(FULL_SIZE_A1)]

    @property
    def chosen(self) -> Printer | None:
        """None is the practice printer."""
        serial = self._read(self._choice, {}).get("serial")
        return next((p for p in self.all() if p.serial == serial), None)

    def choose(self, serial: str) -> None:
        if serial and serial not in [p.serial for p in self.all()]:
            raise ValueError("printer")
        self._write(self._choice, {"serial": serial})

    def change(self, serial: str, host: str, code: str) -> None:
        """A new address or a new access code; an empty one leaves what there is."""
        kept = self._read(self._list, [])
        for p in kept:
            if str(p.get("serial", "")).upper() == serial:
                p.update({k: v for k, v in (("host", host), ("access_code", code)) if v and v != p.get(k)})
        self._write(self._list, kept)

    def mounts(self) -> dict[str, str]:
        """One of a1pen.MOUNTS for each serial; "" is the practice printer. The plate that clips on came first: a printer has it until told."""
        kept = self._read(self._mounts, {})
        return {serial: kept.get(serial, "clip-on") for serial in ("", *(p.serial for p in self.all()))}

    def mount_on(self, serial: str, mount: str) -> None:
        mounts = self.mounts()
        if serial not in mounts or mount not in a1pen.MOUNTS:
            raise ValueError("mount")
        self._write(self._mounts, {**mounts, serial: mount})

    @staticmethod
    def _read(path: Path, otherwise):
        try:
            return json.loads(path.read_text())
        except (FileNotFoundError, ValueError):  # and never the text itself in an error
            return otherwise

    @staticmethod
    def _write(path: Path, what) -> None:
        """All of it or none: a list with codes in it is not to be lost half way."""
        new = path.with_suffix(".new")
        new.unlink(missing_ok=True)
        with os.fdopen(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as file:
            json.dump(what, file, indent=2)
        new.replace(path)
