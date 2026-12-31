"""What can be said of the window without opening one."""

import re
from collections import Counter
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"


def test_every_name_in_the_page_is_there_once():
    names = Counter(re.findall(r'\bid="([^"]+)"', (WEB / "index.html").read_text()))
    assert [n for n, times in names.items() if times > 1] == []
    script = "".join(f.read_text() for f in (WEB / "js").glob("*.js"))
    asked = set(re.findall(r'(?:\$|setText|check|open|turn)\("([\w-]+)"', script))
    assert asked - set(names) == set()


def test_every_color_and_size_has_a_name():
    css = (WEB / "css" / "app.css").read_text() + "".join(f.read_text() for f in (WEB / "js").glob("*.js"))
    named = set(re.findall(r"(--[\w-]+):", (WEB / "css" / "tokens.css").read_text())) | {"--ink"}  # a pen's own
    assert set(re.findall(r"var\((--[\w-]+)\)", css)) - named == set()
