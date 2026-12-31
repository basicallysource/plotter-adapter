"""Documents to strokes: a text file as a handwritten letter, a PDF as single pen strokes, an SVG as it is, or a test page."""
from pathlib import Path

from .letter import TooLong
from .strips import measured, readings
from .tests import FRAME

__all__ = ["FRAME", "TooLong", "blanks", "load", "measured", "readings"]
KINDS = {".txt": "text", ".md": "text", ".pdf": "pdf", ".svg": "svg"}


def blanks(source, page=0):
    from .form import blanks as find
    return find(source, page)


def load(source, kind=None, **options):
    source = str(source)
    kind = kind or KINDS.get(Path(source).suffix.lower()) or ("test" if source in ("cross", "heights", "corners", "pens") else None)
    if kind == "text":
        from .letter import letter
        return letter(source, **options)
    if kind == "pdf":
        from .form import form
        return form(source, **options)
    if kind == "svg":
        from .drawing import drawing
        return drawing(source, **options)
    if kind == "test":
        from .tests import test_page
        return test_page(source, **options)
    raise ValueError(f"{source}: only text, PDF and SVG files can be drawn")
