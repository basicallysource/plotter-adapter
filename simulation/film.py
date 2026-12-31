"""A short silent film from above: the head writes a page, first at its real speed close up, then the whole page fast.

python simulation/film.py page.gcode.3mf film.mp4 [pen] [close seconds] [whole seconds]

For a page with one pen, written as in ink.py.
"""
import subprocess
import sys

import cv2
import numpy as np
from ink import paint, pen_of, touches
from machine import World, drive, gcode_of, params, tip

W, H, FPS = 1920, 1080, 30
PX = 12  # dots a millimeter in the finished picture of the page


def head_shape(setup):
    """What hides the paper, seen from above, around the pen's tip in sheet mm (page top is up): head, holder, pen."""
    dx, dy = setup.pen_dx, setup.pen_dy
    box = lambda x0, y0, x1, y1: np.array([[x0 - dx, dy - y0], [x1 - dx, dy - y0], [x1 - dx, dy - y1], [x0 - dx, dy - y1]], float)
    return [(box(-28, -12, 34, 72), (74, 70, 68), 0.80), (box(-26.5, -31, 26.5, -12), (232, 238, 240), 0.92),
            (box(dx - 13, dy - 14, dx + 13, -30), (222, 230, 233), 0.92)]


def rounded(img, pts, color, alpha):
    layer = img.copy()
    cv2.fillPoly(layer, [np.int32(np.round(pts * 16))], color, cv2.LINE_AA, 4)
    cv2.polylines(layer, [np.int32(np.round(pts * 16))], True, tuple(int(c * 0.75) for c in color), 2, cv2.LINE_AA, 4)
    cv2.addWeighted(layer, alpha, img, 1 - alpha, 0, img)


class Camera:
    """Looks straight down on the sheet: cx, cy in sheet mm, zoom in dots a millimeter."""

    def __init__(self, full, sheet, setup, pen):
        self.sheet, self.setup, self.pen = sheet, setup, pen
        self.small = {}
        self.full = full

    def look(self, inked, x, y, up, cx, cy, zoom):
        k = zoom / PX
        m = np.array([[k, 0, W / 2 - cx * zoom], [0, k, H / 2 - cy * zoom]], np.float32)
        out = cv2.warpAffine(inked, m, (W, H), flags=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=(214, 218, 219))
        to = lambda p: (np.asarray(p, float) - (cx, cy)) * zoom + (W / 2, H / 2)
        w, h = self.sheet
        cv2.rectangle(out, tuple(np.int32(to((0, 0)))), tuple(np.int32(to((w, h)))), (190, 194, 196), 1, cv2.LINE_AA)
        beam = -self.setup.pen_dy
        rounded(out, to([(-60, y - beam - 60), (w + 60, y - beam - 60), (w + 60, y - beam - 26), (-60, y - beam - 26)]), (120, 116, 112), 0.55)
        for shape, color, alpha in head_shape(self.setup):
            rounded(out, to(shape + (x, y)), color, alpha * 0.82)
        r = self.pen.barrel_mm / 2
        c = to((x, y))
        shadow = to((x + 1.2 + up, y + 1.2 + up))
        cv2.circle(out, tuple(np.int32(shadow * 16)), int(r * zoom * 0.9 * 16), (150, 152, 152), 2, cv2.LINE_AA, 4)
        body = tuple(int(self.pen.color[i : i + 2], 16) for i in (5, 3, 1))
        ring = out.copy()
        cv2.circle(ring, tuple(np.int32(c * 16)), int(r * zoom * 16), body, -1, cv2.LINE_AA, 4)
        cv2.addWeighted(ring, 0.38, out, 0.62, 0, out)
        cv2.circle(out, tuple(np.int32(c * 16)), int(r * zoom * 16), body, 2, cv2.LINE_AA, 4)
        cv2.circle(out, tuple(np.int32(c * 16)), int(max(self.pen.width_mm * 0.6 * zoom, 2) * 16), (20, 20, 20), -1, cv2.LINE_AA, 4)
        return out


def main():
    path, out = sys.argv[1:3]
    pen = pen_of(sys.argv[3] if len(sys.argv) > 3 else "ballpoint")
    near_s, far_s = (float(v) for v in (sys.argv[4:6] if len(sys.argv) > 5 else (8, 9)))
    setup = params().for_pen(pen)
    world = World()
    trace = drive(gcode_of(path), world)
    x, y, force, height = tip(trace, setup, world)
    # Leave out the test zigzag at the start and the way home at the end.
    spans = touches(x, y, force, trace.line)[1:]
    first, last = spans[0][0], spans[-1][1]
    white = paint([], setup.sheet, PX)
    full = paint([(pen, x, y, force, spans)], setup.sheet, PX)
    cam = Camera(full, setup.sheet, setup, pen)
    shown = white.copy()
    shown_to = first
    reach = int(np.ceil((pen.width_mm + 0.3) * PX))

    def ink_until(i):
        """Copy the finished ink onto the empty page along the way since the last picture."""
        nonlocal shown_to
        if i <= shown_to:
            return
        step = max(1, (i - shown_to) // 4000)
        part = slice(shown_to, i, step)
        on = force[part] > 0
        pts = np.stack([x[part], y[part]], 1) * PX
        mask = np.zeros(shown.shape[:2], np.uint8)
        for a, b in touches(None, None, on.astype(float), None):
            cv2.polylines(mask, [np.int32(np.round(pts[a : b + 1] * 16))], False, 255, reach, cv2.LINE_8, 4)
        ys, xs = np.nonzero(mask.any(1))[0], np.nonzero(mask.any(0))[0]
        if len(ys):
            box = np.s_[ys[0] : ys[-1] + 1, xs[0] : xs[-1] + 1]
            m = mask[box] > 0
            shown[box][m] = full[box][m]
        shown_to = i

    film = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                             "-an", "-c:v", "libx264", "-threads", "3", "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    w, h = setup.sheet
    near = int(near_s * FPS)
    turn = int(1.2 * FPS)
    far = int(far_s * FPS)
    whole = H / (h + 14)
    close = 11.0
    begin = first
    cx, cy = x[begin] + 30, y[begin] + 8
    for f in range(near + turn + far + FPS):
        if f < near:  # real speed
            i = begin + int(f / FPS * 1000)
            goal = (np.clip(x[min(i, last)], 60, w - 60), y[min(i, last)] - 6)
            cx, cy = cx + (goal[0] - cx) * 0.03, cy + (goal[1] - cy) * 0.03
            view = (cx, cy, close)
        else:
            t = f - near
            s = min(1.0, t / turn)
            s = s * s * (3 - 2 * s)
            start = begin + near * 1000 // FPS
            pace = min(1.0, max(0, t - turn * 0.4) / (far + turn * 0.6))
            i = start + int((last - start) * (pace**1.35))
            zoom = close * (whole / close) ** s
            view = (cx + (w / 2 - cx) * s, cy + (h / 2 - cy) * s, zoom)
        i = min(i, last)
        ink_until(i)
        end = i >= last
        px, py, up = (x[i], y[i], max(height[i], 0) * 0.6) if not end else (w + 60, -60, 3)
        film.stdin.write(cam.look(shown, px, py, up, *view).tobytes())
    film.stdin.close()
    film.wait()
    print(f"{(near + turn + far + FPS) / FPS:.1f} s -> {out}; the page itself takes {(last - first) / 60000:.1f} min")


if __name__ == "__main__":
    main()
