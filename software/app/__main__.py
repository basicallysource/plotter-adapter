"""Start the app: `python software/app`, then open the address it prints.

`--window` is for the program that shows it in a window of its own. It hands
over a key as the first line, is told the port in the first line that comes
back, and everything ends when it closes that line or is gone.
"""

import argparse
import asyncio
import importlib.util
import json
import logging
import signal
import socket
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
# What has to be there, and the name it is installed by.
NEEDS = {"aiohttp": "aiohttp", "paho.mqtt": "paho-mqtt", "numpy": "numpy", "pymupdf": "pymupdf", "scipy": "scipy", "svgelements": "svgelements", "PIL": "pillow", "skimage": "scikit-image", "av": "av"}


def missing() -> list[str]:
    return [package for module, package in NEEDS.items() if not importlib.util.find_spec(module.partition(".")[0])]


def tell(**words) -> None:
    print(json.dumps(words), flush=True)


def end_with_the_window() -> None:
    """The window's end of the line closes when it quits, however it quits."""

    def wait() -> None:
        while sys.stdin.readline():
            pass
        signal.raise_signal(signal.SIGTERM)

    threading.Thread(target=wait, daemon=True).start()


def main() -> None:
    parser = argparse.ArgumentParser(description="Write a page with the pen on the printer.")
    parser.add_argument("--port", type=int, default=4270)
    parser.add_argument("--folder", type=Path, default=HERE / "local", help="where this computer's own things are: printers, pens, the page under way")
    parser.add_argument("--window", action="store_true", help="started by its own window")
    options = parser.parse_args()
    key = sys.stdin.readline().strip() if options.window else ""
    if options.window and not key:
        raise SystemExit("no key")
    if packages := missing():
        if options.window:
            tell(missing=packages)
        raise SystemExit(f"Missing: {' '.join(packages)}. See requirements.txt.")

    from aiohttp import web

    from penapp.app import App
    from penapp.server import serve

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", datefmt="%I:%M:%S %p")
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)

    listening = socket.socket()
    listening.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        listening.bind(("127.0.0.1", 0 if options.window else options.port))
    except OSError:
        raise SystemExit(f"Port {options.port} is taken: the app may be running already. --port picks another.") from None
    port = listening.getsockname()[1]
    site = serve(App(options.folder), key)
    if options.window:
        end_with_the_window()
        tell(port=port)
    else:
        print(f"\n  http://127.0.0.1:{port}\n", flush=True)
    asyncio.set_event_loop(asyncio.new_event_loop())
    web.run_app(site, sock=listening, print=None, shutdown_timeout=1)


if __name__ == "__main__":
    main()
