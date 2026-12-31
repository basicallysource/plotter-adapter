"""A practice printer in a process of its own: the app can be closed and opened again while it writes.

    python tests/alone.py FOLDER [--speed 20]

It puts itself on FOLDER's list of printers, without its access code ("letmein1").
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from penapp.clock import Clock  # noqa: E402
from penapp.engine import a1pen  # noqa: E402
from penapp.practice import PracticePrinter  # noqa: E402
from penapp.practice.printer import SERIAL  # noqa: E402


async def main(folder: Path, speed: float) -> None:
    printer, params = PracticePrinter(Clock(speed)), a1pen.params()
    printer.machine.touch_z, printer.machine.wiper_clear = params.tip_z(0), params.wiper_clear
    await printer.open()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "printers.json").write_text(json.dumps([
        {"name": "Alone", "serial": SERIAL, "host": "127.0.0.1", "port": printer.broker.port, "files_port": printer.storage.port},
        {"name": "Nowhere", "serial": "039NOWHERE00001", "host": "192.0.2.10", "access_code": "madeup12"},
    ]))
    print("ready", flush=True)
    said = None
    while True:
        m = printer.machine
        if (now := (m.state, m.layer, len(m.damage), len(printer.commands))) != said:
            said = now
            print(*now, *printer.commands[-1:], *m.damage[-1:], flush=True)
        await asyncio.sleep(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--speed", type=float, default=1.0)
    options = parser.parse_args()
    asyncio.run(main(options.folder, options.speed))
