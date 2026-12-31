"""The one place that reaches the engine, the package `a1pen` beside this app."""

from __future__ import annotations

import asyncio
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SOFTWARE = Path(__file__).resolve().parents[2]
if str(SOFTWARE) not in sys.path:
    sys.path.insert(0, str(SOFTWARE))

import a1pen  # noqa: E402
from a1pen.sources.letter import HANDS  # noqa: E402

__all__ = ["HANDS", "SOFTWARE", "a1pen", "work"]

# Reading a PDF is not safe from two threads at once, so the engine works in one.
_bench = ThreadPoolExecutor(1, "engine")


async def work(task, *args):
    """Run something of the engine's without holding up the window."""
    return await asyncio.get_running_loop().run_in_executor(_bench, task, *args)
