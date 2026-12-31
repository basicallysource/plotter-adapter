"""A practice printer: speaks to the app exactly as an A1 does, and moves nothing.

It is a real MQTT broker and a real FTP server inside TLS on this computer,
with a machine behind them that runs the file line by line. The app cannot
tell the difference, which is the point: every wait, lost link and fault is
met here first.
"""

from .printer import PracticePrinter

__all__ = ["PracticePrinter"]
