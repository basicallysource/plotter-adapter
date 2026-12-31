"""Several pens on a page: the page that measures them, what the readings change, the notes, and the swaps."""
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw
from scipy.ndimage import label

import a1pen
from a1pen import PENS, Job, Pen, Stroke
from a1pen.params import params as read_params

SETUP = read_params()
FLAIR = Pen("Magenta Flair", "#c2187f", 0.7, 10.0, 80, "felt tip", 1.8, 2.8, right=2.1, down=2.1)  # the one that wrote on the real printer
EXAMPLES = Path(__file__).parents[1] / "examples"
SIX = [PENS["gel"], PENS["ballpoint"], PENS["felt tip"], PENS["marker"], replace(PENS["marker"], name="Thick green chisel marker", width_mm=2.2),
       Pen("Édding 3000; G28 (n°1) ✎", "#7a3fa0", 0.3, 8.0, 100, "felt tip", soaks=True)]


def page(pens):
    return a1pen.load("pens", pens=pens)


def inside(box, stroke, room=0.0):
    x0, y0, x1, y1 = box
    return all(x0 - room <= x <= x1 + room and y0 - room <= y <= y1 + room for x, y in stroke.points)


@pytest.mark.parametrize("speed", a1pen.SPEEDS)
@pytest.mark.parametrize("pens", [SIX[:1], SIX[3:4], SIX], ids=["one", "a marker", "six"])
def test_the_pens_page_is_safe_and_not_moved(pens, speed):
    job, scale = a1pen.fit(page(pens), SETUP)
    assert scale == 1 and [s.points for s in job.strokes] == [s.points for s in page(pens).strokes]
    program = a1pen.plan(job, SETUP, speed)
    assert a1pen.check(program).ok, str(a1pen.check(program))
    assert a1pen.notes(job) == []


@pytest.mark.parametrize("count", [0, 7])
def test_too_few_or_too_many_pens(count):
    with pytest.raises(ValueError, match="1 to 6"):
        page([PENS["gel"]] * count)


def test_the_page_is_never_scaled():
    with pytest.raises(ValueError):
        a1pen.fit(replace(page(SIX), strokes=[replace(s, points=[(x, y + 40) for x, y in s.points]) for s in page(SIX).strokes]), SETUP)


def test_every_choice_is_where_the_page_says():
    job = page(SIX)
    found = a1pen.readings(job)
    assert [(r["pen"], r["reading"]) for r in found] == [(k, n) for k in range(6) for n in ("width", "speed", "letters", "landing")]
    for r in found:
        mine = [s for s in job.strokes if s.pen == r["pen"]]
        placed = [c for c in r["choices"] if c["box"]]
        assert r["choices"][-1]["box"] is None
        for c in placed:
            here = [s for s in mine if inside(c["box"], s)]
            assert inside(r["box"], Stroke([tuple(c["box"][:2]), tuple(c["box"][2:])]))
            if r["reading"] == "width":
                xs = sorted(s.points[0][0] for s in here if s.length == pytest.approx(7))
                assert [b - a for a, b in zip(xs, xs[1:])] == pytest.approx([c["value"]] * 2)
            if r["reading"] == "speed":
                assert [s.speed for s in here if s.speed] == [c["value"]]
            if r["reading"] == "landing":
                rows = [s for s in here if s.soaks is not None]
                assert len(rows) == 11 and {s.soaks for s in rows} == {c["value"] == "moving"}
        for a, b in zip(placed, placed[1:]):  # no box lies on the next one
            assert a["box"][2] <= b["box"][0] + 0.01 or a["box"][3] <= b["box"][1] + 0.01 or a["box"][0] > b["box"][2]


def spots(job, x0, y0, x1, y1, k=20):
    """How many separate spots of ink there are in this piece of the page, every line as wide as its pen."""
    sheet = Image.new("L", (round((x1 - x0) * k), round((y1 - y0) * k)))
    draw = ImageDraw.Draw(sheet)
    for s in job.strokes:
        r, points = job.pens[s.pen].width_mm * k / 2, [((x - x0) * k, (y - y0) * k) for x, y in s.points]
        draw.line(points, 255, round(2 * r))
        for x, y in points:
            draw.ellipse((x - r, y - r, x + r, y + r), 255)
    return label(np.array(sheet) > 0)[1]


@pytest.mark.parametrize("pen", [*PENS.values(), FLAIR], ids=lambda p: p.name)
def test_figures_do_not_run_into_each_other(pen):
    """Nor into the lines they stand beside: every figure is a spot of its own."""
    job, top = page([pen]), 26
    assert spots(job, 38, top + 7.8, 206, top + 12.7) == len("2.4" "2" "1.6" "1.3" "1" "0.8" "0.7" "0.6" "0.5" "0.4" "0.3" "0.2")
    assert spots(job, 34, top + 12.9, 44.8, top + 27) == len("40" "80" "120")
    assert spots(job, 121, top + 12.9, 131.8, top + 27) == len("160" "200" "250")
    assert spots(job, 38, top + 34.2, 110, top + 40) == len("3.2" "2.4" "1.8" "1.3" "0.9")
    assert spots(job, 117, top + 27.5, 123, top + 39) == len("A" "B")


@pytest.mark.parametrize("mount", a1pen.MOUNTS)
@pytest.mark.parametrize("which", ["corners", "heights", "pens"])
def test_the_test_pages_take_every_pen_the_holder_takes(which, mount):
    setup = read_params(mount=mount)
    for barrel in (7, 12.5, 18.5):
        for off in (0, 2.1):
            pens = [replace(FLAIR, barrel_mm=barrel, right=off, down=off)] * (6 if which == "pens" else 1)
            job, scale = a1pen.fit(a1pen.load(which, pens=pens), setup)
            report = a1pen.check(a1pen.plan(job, setup))
            assert scale == 1 and report.ok, f"{barrel} thick, {off} off: {report}"


def test_the_corners_page_says_where_its_frame_is():
    frame = max(a1pen.load("corners").strokes, key=lambda s: s.length)
    assert min(x for x, _ in frame.points) == min(y for _, y in frame.points) == a1pen.FRAME


def test_only_the_pens_page_has_readings():
    with pytest.raises(ValueError, match="not the page"):
        a1pen.readings(a1pen.load("heights"))


def test_the_fast_lines_are_fast():
    """At every named speed each line of the speed row is commanded at its own speed, well over what the pen is set to."""
    pen = replace(PENS["ballpoint"], top_speed=30)
    for name in a1pen.SPEEDS:
        program = a1pen.plan(page([pen]), SETUP, name)
        asked, f = {}, 0.0
        for line, phase, stroke in zip(program.gcode.split("\n"), program.phase, program.stroke):
            for word in line.split(";")[0].split():
                f = float(word[1:]) / 60 if word[0] == "F" else f
            if phase == "draw":
                asked[stroke] = max(asked.get(stroke, 0), f)
        for i, s in enumerate(program.job.strokes):
            assert asked[i] == pytest.approx(s.speed, abs=0.1) if s.speed else asked[i] <= 30.1


def test_no_line_is_faster_than_the_machine_may():
    job = Job("t", [Stroke([(30, 40), (180, 40)], speed=900.0)], [PENS["marker"]])
    program = a1pen.plan(job, SETUP, "careful")
    assert a1pen.check(program).ok
    assert max(float(l.split(" F")[1]) for l, p in zip(program.gcode.split("\n"), program.phase) if p == "draw" and " F" in l) <= a1pen.MAX_DRAW * 60 + 1
    bad = program.gcode.replace(f" F{a1pen.MAX_DRAW * 60:g}", " F21000")
    assert bad != program.gcode
    assert any("faster than" in p.what for p in a1pen.check(bad, SETUP).problems)


def test_answers_become_the_pens_numbers():
    pen = PENS["marker"]
    new = a1pen.measured(pen, {"width": 0.8, "speed": 160, "letters": 1.8, "landing": "standing"})
    assert (new.width_mm, new.top_speed, new.smallest_mm, new.soaks) == (0.9, 120, 1.8, False)
    assert replace(new, width_mm=pen.width_mm, top_speed=pen.top_speed, smallest_mm=None, soaks=True) == pen
    assert a1pen.measured(pen, {"speed": "none"}).top_speed == a1pen.MAX_DRAW
    assert a1pen.measured(pen, {"width": "2.4", "letters": "none", "landing": "missing"}) == replace(pen, width_mm=2.8, smallest_mm=4.5)
    assert a1pen.measured(pen, {}) == pen
    for wrong in ({"width": 0.75}, {"weight": 1}, {"landing": "none"}):
        with pytest.raises(ValueError):
            a1pen.measured(pen, wrong)


@pytest.mark.parametrize("width", [0.3, 0.5, 0.7, 1.0, 1.5, 2.2])
def test_reading_the_page_right_gives_the_width_back(width):
    """The first group whose lines touch, for a pen of known width, gives that width to a tenth or so."""
    choices = next(r for r in a1pen.readings(page([PENS["gel"]])) if r["reading"] == "width")["choices"]
    first = next(c["value"] for c in choices if c["value"] == "none" or c["value"] <= width)
    assert a1pen.measured(PENS["gel"], {"width": first}).width_mm == pytest.approx(width, rel=0.2)


def lines(gap, back_and_forth):
    rows = [[(30, 40 + i * gap), (80, 40 + i * gap)][:: -1 if back_and_forth and i % 2 else 1] for i in range(30)]
    return [Stroke([p for row in rows for p in row])] if back_and_forth else [Stroke(row) for row in rows]


@pytest.mark.parametrize("one_line", [False, True])
@pytest.mark.parametrize("gap", [0.3, 0.45, 0.6, 1.1])
def test_lines_closer_than_the_pen_is_wide(gap, one_line):
    for pen in PENS.values():
        found = a1pen.notes(Job("t", lines(gap, one_line), [pen]))
        assert bool(found) == (gap < pen.width_mm)
        if found:
            assert found[0]["kind"] == "lines" and found[0]["limit_mm"] == pytest.approx(gap) and f"under {gap:g} mm" in found[0]["text"]


def test_letters_too_small_for_the_pen():
    small = lambda pen: [n["kind"] for n in a1pen.notes(a1pen.load(EXAMPLES / "letter.txt", pen=pen))]
    assert small(PENS["ballpoint"]) == [] and small(PENS["marker"]) == ["letters"]
    assert small(replace(PENS["marker"], smallest_mm=1.8)) == []  # as read off the page


def test_the_same_line_twice_is_no_note():
    assert a1pen.notes(Job("t", [Stroke([(30, 40), (80, 40)]), Stroke([(80, 40.02), (30, 40.02)])], [PENS["marker"]])) == []


def test_three_colors():
    job, _ = a1pen.fit(a1pen.load(EXAMPLES / "hills.svg"), SETUP)
    assert [p.called for p in job.pens] == ["orange felt tip", "blue felt tip", "green felt tip"] and a1pen.notes(job) == []
    program = a1pen.plan(job, SETUP)
    report = a1pen.check(program)
    assert report.ok, str(report)
    assert 4 * 60 < report.seconds < 6 * 60


@pytest.mark.parametrize("pens", [3, 6])
def test_swaps(pens):
    program = a1pen.plan(page(SIX[:pens]), SETUP)
    assert [(s.kind, s.pen) for s in program.steps] == [("empty holder", None), ("load pen", 0), ("check dot", 0)] + [
        x for k in range(1, pens) for x in (("swap pen", k), ("check dot", k))] + [("remove pen", pens - 1)]
    code = program.gcode.split("\n")
    first = program.steps[1].line
    assert not any(l.startswith(("G28", "G380", "G29")) for l in code[first:])  # never again once a pen is in
    for s in program.steps[:-1]:
        assert code[s.line - 1].startswith(f"G4 S{s.seconds}") and s.seconds >= (100 if "pen" in s.kind else 20)
        assert s.text.endswith(f"It goes on by itself after {s.seconds} seconds.")
    layers = [s.layer for s in program.steps]
    assert layers == sorted(set(layers))


def test_each_test_line_has_a_place_of_its_own():
    job = page(SIX)
    program = a1pen.plan(job, SETUP)
    middle = [(sum(x for x, _ in t) / len(t), sum(y for _, y in t) / len(t)) for t in program.ticks]
    assert len(middle) == 6
    assert min(math.dist(a, b) for i, a in enumerate(middle) for b in middle[:i]) > 8
    ink = [p for s in job.strokes for p in s.points]
    assert min(math.dist(m, p) for m in middle for p in ink) > 4


def test_going_on_with_the_second_pen():
    job, _ = a1pen.fit(a1pen.load(EXAMPLES / "hills.svg"), SETUP)
    at = next(i for i, s in enumerate(job.strokes) if s.pen == 1) + 5
    program = a1pen.plan(job, SETUP, start_at=at)
    assert a1pen.check(program).ok
    assert [(s.kind, s.pen) for s in program.steps][:5] == [("empty holder", None), ("load pen", 1), ("check dot", 1), ("swap pen", 2), ("check dot", 2)]
    assert min(s for s in program.stroke if s is not None and s >= 0) == at


def test_a_pens_name_is_no_command():
    pen = Pen("G28 Z\nG1 X0 Z-5 ; {go} {0}", "#111111")
    program = a1pen.plan(Job("t", [Stroke([(30, 40), (80, 40)])], [pen]), SETUP)
    assert a1pen.check(program).ok
    assert not any(l.startswith("G1 X0 Z-5") for l in program.gcode.split("\n"))
