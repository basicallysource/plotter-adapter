"""What could hurt the machine: every one of these programs must be refused, and the good ones must pass."""
import re
from dataclasses import replace
from pathlib import Path

import pytest

import a1pen
from a1pen.params import HERE, Box
from a1pen.params import params as read_params

SETUP = read_params(HERE / "placeholder.json")
SIDEWAYS = replace(SETUP, lies=(-11.7, 1.0, 267.7, 216.9), upright=False, load=(128.0, 0.0), nozzle=(-13.0, -0.5, 256.0, 262.5),
                   board_box=Box("board", 3, 0, 253, 218, 8.1),
                   clamps=(Box("left clamp", -20, 20, -8.7, 200, 10.6), Box("right clamp", 264.7, 20, 276, 200, 10.6)), parts=(Box("holder", -29, -80, 29, 0, 15),))
LINES = [[(30, 40), (180, 40)], [(30, 60), (180, 200)], [(100, 100), (105, 108), (112, 100)]]


def job(lines=LINES, pens=None):
    return a1pen.Job("test", [a1pen.Stroke(list(p), n if pens else 0) for n, p in enumerate(lines)], pens or [a1pen.Pen()])


def code(**k):
    return a1pen.plan(job(), SETUP, **k).gcode


def refused(text, words, setup=SETUP, **k):
    report = a1pen.check(text, setup, **k)
    assert not report.ok and any(words in p.what for p in report.problems), str(report)


@pytest.mark.parametrize("speed", a1pen.SPEEDS)
@pytest.mark.parametrize("pen", a1pen.PENS)
def test_good_program_passes(speed, pen):
    program = a1pen.plan(job(pens=None), SETUP, speed)
    program = a1pen.plan(replace(program.job, pens=[a1pen.PENS[pen]]), SETUP, speed)
    report = a1pen.check(program)
    assert report.ok, str(report)
    assert report.seconds == pytest.approx(program.seconds, abs=90)  # the reader does not count homing


def test_sideways_sheet():
    program = a1pen.plan(job(), SIDEWAYS)
    assert a1pen.check(program).ok, str(a1pen.check(program))


def test_sheet_and_bed_agree():
    for setup in (SETUP, SIDEWAYS):
        x, y = setup.bed_to_sheet(*setup.sheet_to_bed(33, 44))
        assert (x, y) == pytest.approx((33, 44))
        w, h = setup.sheet
        assert (w, h) == pytest.approx((215.9, 279.4))
    assert SETUP.sheet_to_bed(10, 10)[1] > SETUP.sheet_to_bed(10, 200)[1]  # upright: the top of the page is at the back
    assert SIDEWAYS.sheet_to_bed(10, 10)[0] < SIDEWAYS.sheet_to_bed(10, 200)[0]


@pytest.mark.parametrize("pen", a1pen.PENS)
def test_a_whole_letter_with_every_pen(pen):
    letter = a1pen.load(Path(__file__).parents[1] / "examples" / "letter.txt")
    report = a1pen.check(a1pen.plan(replace(letter, pens=[a1pen.PENS[pen]]), SETUP))
    assert report.ok, str(report)


def test_three_pens_and_going_on():
    pens = [a1pen.PENS[n] for n in ("ballpoint", "felt tip", "marker")]
    program = a1pen.plan(job(pens=pens), SETUP)
    assert a1pen.check(program).ok
    assert [s.kind for s in program.steps] == ["empty holder", "load pen", "check dot", "swap pen", "check dot", "swap pen", "check dot", "remove pen"]
    assert a1pen.check(a1pen.plan(job(), SETUP, start_at=2)).ok


def test_the_head_goes_up_before_anything_else():
    text = code()
    first = next(l for l in text.split("\n") if re.match(r"G0|G1|G28|G380", l))
    assert first.startswith("G380 S2 Z40")
    refused(text.replace("G380 S2 Z40 F1200", "; nothing"), "before the head was raised")


def test_no_homing_with_a_pen_in():
    text = code()
    wait = text.index("G4 S120")
    refused(text[:wait] + text[wait:].replace("G90\n", "G90\nG28 X\n", 1), "homes when a pen may be in")


@pytest.mark.parametrize("speed", a1pen.SPEEDS)
@pytest.mark.parametrize("pen", a1pen.PENS)
def test_a_page_that_goes_on_from_the_last_one(speed, pen):
    program = a1pen.plan(job(pens=[a1pen.PENS[pen], a1pen.PENS["gel"], a1pen.PENS["marker"]]), SETUP, speed, homed=True)
    report = a1pen.check(program)
    assert report.ok, str(report)
    assert a1pen.check(program.gcode, SETUP, homed=True).ok
    assert [s.kind for s in program.steps] == ["same pen", "swap pen", "check dot", "swap pen", "check dot", "remove pen"]
    assert re.findall(r"^(?:G0|G1) .*", program.gcode, re.M)[0].startswith(f"G1 Z{SETUP.load_z:g} ")
    last = a1pen.plan(job(), SETUP, speed)
    assert last.head(len(last.lines)) == program.head(1) or last.head(len(last.lines)) == (*SETUP.rest, SETUP.load_z), "it starts where every page ends"


@pytest.mark.parametrize("air", [0, 20])
def test_it_never_homes_and_never_moves_relative(air):
    codes = [line.split()[0] for line in code(homed=True, air=air).split("\n") if line and line[0] != ";"]
    assert not {"G28", "G380", "G29", "G91"} & set(codes)


@pytest.mark.parametrize("where", ["first", "in the middle", "last"])
@pytest.mark.parametrize("bad, words", [
    ("G28", "homes when"), ("G28 X", "homes when"), ("G28 Z P0 T300", "homes when"), ("G380 S2 Z40 F1200", "until something stops it"),
    ("G380 S3 Z-15 F1200", "until something stops it"), ("G91", "relative"), ("G29 A1", "does not use"), ("G29", "does not use")])
def test_a_page_with_the_pen_in_may_not_home(bad, words, where):
    lines = code(homed=True).split("\n")
    at = {"first": lines.index("G90"), "in the middle": len(lines) // 2, "last": len(lines) - 2}[where]
    refused("\n".join([*lines[:at], bad, *lines[at:]]), words, homed=True)


def test_it_goes_up_before_anything_else():
    text, up = code(homed=True), f"G1 Z{SETUP.load_z:g} F1200 ; no homing"
    assert up in text
    refused(text.replace(up, "; nothing"), "before the head went up", homed=True)
    refused(text.replace(up, f"G1 Z{SETUP.load_z - 5:g} F1200"), "before the head went up", homed=True)
    refused(text.replace(up, f"G1 X10 Z{SETUP.load_z - 5:g} F1200"), "before the head went up", homed=True)


MANY = [[(30 + 50 * (i % 3), 40 + 4 * (i // 3)), (70 + 50 * (i % 3), 40 + 4 * (i // 3))] for i in range(120)]


@pytest.mark.parametrize("homed", [False, True])
@pytest.mark.parametrize("speed", a1pen.SPEEDS)
def test_stops_for_pictures(speed, homed):
    """Between two strokes, evenly, always from the same place; first of all the empty sheet, and the finished page."""
    pens = [a1pen.PENS["felt tip"], a1pen.PENS["gel"]]
    page = replace(job(MANY), pens=pens, strokes=[replace(s, pen=n // 70) for n, s in enumerate(job(MANY).strokes)])
    plain, program = (a1pen.plan(page, SETUP, speed, homed=homed, photos=n) for n in (None, 6))
    report = a1pen.check(program)
    assert report.ok, str(report)
    assert plain.shots == [] and len(program.shots) == 8 and not re.search("picture", plain.gcode)
    layers = [s.layer for s in program.shots]
    for shot in program.shots:
        assert program.lines[shot.line - 1].startswith("G4 S4 ;") and program.head(shot.line) == (*SETUP.rest, SETUP.load_z)
        assert program.layer[shot.line - 1] == shot.layer and program.line_of_layer(shot.layer) <= shot.line < program.line_of_layer(shot.layer + 1)
    assert layers == sorted(set(layers))
    drawing = [i for i, phase in enumerate(program.phase) if phase == "draw"]
    assert program.shots[0].line < drawing[0] and program.shots[-1].line > drawing[-1]
    begun = [program.inked(s.line)[0] for s in program.shots[1:-1]]
    assert begun == pytest.approx([120 * k / 7 for k in range(1, 7)], abs=9)
    assert program.for_photos == pytest.approx(program.seconds - plain.seconds) and 6 * 6 < program.for_photos < 6 * 9 + 14


@pytest.mark.parametrize("copies", [1, 4, 30])
def test_how_many_stops_a_page_can_bear(copies):
    program = a1pen.plan(job(MANY * copies), SETUP, photos="auto")
    writing = program.seconds - program.for_photos
    assert program.for_photos <= 180 and (program.for_photos <= 0.25 * writing or len(program.shots) == 6)
    assert len(program.shots) == {1: 6, 4: 19, 30: 26}[copies], len(program.shots)
    assert len(a1pen.plan(job([[(30, 40), (180, 40)]]), SETUP, photos="auto").shots) == 2, "one stroke has no between"


@pytest.mark.parametrize("wait", ["G4 S4", "G4 S3", "G4 S8", "G4 P4000", "G4 S0"])
def test_it_stands_still_nowhere_else(wait):
    """Not with the pen low, not over the sheet, not at the front, and not for any other time."""
    program = a1pen.plan(job(MANY), SETUP, photos=3)
    low = next(i for i, phase in enumerate(program.phase) if phase == "draw") + 1
    between = next(i for i, phase in enumerate(program.phase) if phase == "up") + 1
    front = next(i for i, line in enumerate(program.lines) if "holder at the front" in line) + 1
    words = "stands still for a picture somewhere other" if wait == "G4 S4" else "does not use"
    for at in (low, between, front):
        refused("\n".join([*program.lines[:at], wait, *program.lines[at:]]), words)
    if wait != "G4 S4":
        refused(program.gcode.replace("G4 S4 ; stands", f"{wait} ; stands"), words)


def test_a_stop_for_a_picture_is_high_and_in_its_place():
    text = a1pen.plan(job(MANY), SETUP, photos=3).gcode
    stop = f"G1 X{SETUP.rest[0]:g} Y{SETUP.rest[1]:g} Z{SETUP.load_z:g}"
    assert text.count(stop) == 3
    for other in (f"G1 X{SETUP.rest[0]:g} Y{SETUP.rest[1]:g} Z{SETUP.load_z - 1:g}", f"G1 X{SETUP.rest[0]:g} Y{SETUP.rest[1] - 30:g} Z{SETUP.load_z:g}"):
        refused(text.replace(stop, other, 1), "stands still for a picture somewhere other")


def test_one_kind_of_page_never_passes_for_the_other():
    refused(code(homed=True), "never homes")
    refused(code(), "homes when", homed=True)


def test_the_motors_stay_on():
    """They hold the place that the next page may go on from."""
    for homed in (False, True):
        assert not re.search(r"^(M18|M84)", code(homed=homed), re.M)


def test_the_board_must_leave_room_for_homing():
    refused(code(), "hits the board", replace(SETUP, board_box=replace(SETUP.board_box, y1=240.0), parts=(*SETUP.parts, Box("air duct", -28, -21, 28, 20, 5.4))))


def test_homing_order_and_place():
    text = code()
    refused(text.replace("G28 X ;", "; ", 1), "before X and Y")
    refused(re.sub(r"G0 Y261 F3000", "G0 Y120 F3000", text), "homes Z somewhere other")


@pytest.mark.parametrize("bad, words", [
    ("M104 S200", "does not use"), ("M109 S140", "does not use"), ("M140 S60", "does not use"), ("G29 A1", "does not use"), ("G28", "homes when"),
    ("G1 E5 F300", "other than X, Y, Z and F"), ("G2 X5 Y5 I1 J1", "does not use"), ("M620 S0A", "does not use"), ("T0", "does not use"),
    ("G1 X-48 F9000", "leaves its safe area"), ("G1 X267 F9000", "leaves its safe area"), ("G1 Y300 F9000", "leaves its safe area"),
    ("G1 Z4 F600", "pushed further up"), ("M400 U1", "wiper"), ("M201 X90000", "does not use"),
    ("M18 X Y Z", "does not use"), ("G91", "relative")])
def test_bad_lines_are_refused(bad, words):
    text = code()
    at = text.index("; EXECUTABLE_BLOCK_END")
    at = text.rindex("M220 S100", 0, at)
    refused(text[:at] + bad + "\n" + text[at:], words)


def test_a_clamp_in_the_way():
    on_the_page = replace(SETUP, clamps=(Box("stray clamp", 60, 160, 80, 200, SETUP.board + 6),))
    refused(code(), "stray clamp", on_the_page)
    assert a1pen.check(a1pen.plan(job(), on_the_page)).problems  # drawn over it: refused, not driven around


def test_goes_over_a_clamp_that_is_only_on_the_way():
    between = replace(SETUP, clamps=(Box("small clamp", 78, 120, 92, 130, SETUP.board + 6),))
    x = 60
    lines = [[(x, 80), (x + 5, 80)], [(x, 130), (x + 5, 130)]]
    program = a1pen.plan(job(lines), between)
    assert a1pen.check(program).ok, str(a1pen.check(program))


def test_off_the_sheet_and_too_deep():
    assert not a1pen.check(a1pen.plan(job([[(-3, 50), (20, 50)]]), SETUP)).ok
    assert not a1pen.check(a1pen.plan(job([[(20, 278.9), (30, 278.9)]]), SETUP)).ok
    text = code()
    deep = re.sub(r"G1 Z(\d+\.\d+) F1800", lambda m: f"G1 Z{float(m[1]) - 5:.1f} F1800", text)
    assert not a1pen.check(deep, SETUP).ok


@pytest.mark.parametrize("lower", [-0.8, 0, 1.5])
def test_a_press_of_its_own(lower):
    """It is what the pen is pushed up, never more than its holder gives, and the check sees it by itself."""
    for press in (0.5, 2.8, 9.0):
        pen = replace(a1pen.PENS["felt tip"], press=press, lower=lower)
        program = a1pen.plan(replace(job(), pens=[pen]), SETUP)
        report = a1pen.check(program)
        assert report.ok, str(report)
        low = min(z for (_, _, z), phase in zip(program.xyz, program.phase) if phase == "draw")
        assert SETUP.tip_z(0) + lower - low == pytest.approx(min(press, SETUP.float_up - 0.6 + min(lower, 0)), abs=1e-3)
    program.lines = [re.sub(r" Z(\d+\.?\d*)", lambda m: f" Z{float(m[1]) - 0.2:g}", line) if line.startswith("G1") else line for line in program.lines]
    assert any("further up than it floats" in p.what for p in a1pen.check(program).problems)


def test_a_kinds_press_is_the_measured_one():
    real = read_params()
    assert real.press_of(a1pen.PENS["felt tip"]) == real.press_of(a1pen.PENS["marker"]) == 2.6
    assert real.press_of(replace(a1pen.PENS["felt tip"], press=2.8)) == 2.8


def test_the_two_mounts():
    flat, clip = read_params(mount="flat"), read_params(mount="clip-on")
    pen = a1pen.PENS["felt tip"]
    assert clip.for_pen(pen).pen_dy - flat.for_pen(pen).pen_dy == pytest.approx(5.5)
    assert clip.sheet_to_bed(50, 50)[1] - flat.sheet_to_bed(50, 50)[1] == pytest.approx(-5.5)
    assert [p.y0 for p in clip.parts if p.name != "air duct"] == [pytest.approx(p.y0 + 5.5) for p in flat.parts if p.name != "air duct"]
    for setup in (flat, clip):
        assert a1pen.check(a1pen.plan(job(), setup)).ok
    with pytest.raises(KeyError):
        read_params(mount="glued")


def test_a_page_to_the_edge_is_moved_and_shrunk():
    wide = job([[(1, 1), (214, 1), (214, 278), (1, 278)]])
    assert not a1pen.check(a1pen.plan(wide, SETUP)).ok
    page, scale = a1pen.fit(wide, SETUP)
    assert 0.9 < scale < 1 and a1pen.check(a1pen.plan(page, SETUP)).ok
    same, scale = a1pen.fit(job(), SETUP)
    assert scale == 1 and same.strokes == job().strokes


def test_no_line_between_strokes():
    program = a1pen.plan(job(), SETUP)
    up = f"G1 Z{SETUP.tip_z(0.8):g}"
    i = [n for n, l in enumerate(program.lines) if l.startswith(up)][2]
    program.lines[i] = "; the lift got lost"
    assert not a1pen.check(program).ok


def test_time_and_ink_follow_the_lines():
    program = a1pen.plan(job(), SETUP)
    assert (program.seconds_at[1:] >= program.seconds_at[:-1]).all()
    assert len(program.lines) == len(program.marks) == len(program.xyz)
    assert program.inked(1) == (0, 0.0)
    last, mm = program.inked(len(program.lines))
    assert last == 2 and mm == pytest.approx(program.job.strokes[2].length, abs=0.1)
    assert list(program.layer) == sorted(program.layer)


def test_the_file(tmp_path):
    import hashlib
    import zipfile
    program = a1pen.plan(job(), SETUP)
    with zipfile.ZipFile(a1pen.package(program, tmp_path / "page.gcode.3mf")) as z:
        body = z.read("Metadata/plate_1.gcode")
        assert z.read("Metadata/plate_1.gcode.md5").decode() == hashlib.md5(body).hexdigest().upper()
        assert b'value="N2S"' in z.read("Metadata/slice_info.config")
    program.lines.insert(60, "M104 S200")
    with pytest.raises(a1pen.Unsafe):
        a1pen.package(program, tmp_path / "hot.gcode.3mf")
    assert not Path(tmp_path / "hot.gcode.3mf").exists()
