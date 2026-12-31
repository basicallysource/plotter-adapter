// Moving, scaling and turning the drawing with the pointer, on the sheet itself.

const REACH = 12; // how close to a handle counts as on it, in pixels

export class Arrange {
  /** `ask`: { page, camera, change(layout, done) } from the stage. */
  constructor(element, ask) {
    this.ask = ask;
    this.chosen = false;
    this.over = "";
    this.drag = null;
    element.addEventListener("pointerdown", (e) => this.down(e));
    element.addEventListener("pointermove", (e) => this.move(e));
    element.addEventListener("pointerup", (e) => this.up(e));
    element.addEventListener("pointercancel", (e) => this.up(e));
    this.element = element;
  }

  drop() {
    this.chosen = false;
    this.drag = null;
    this.over = "";
    this.element.style.cursor = "";
  }

  /** Drawing mm to sheet mm for a layout: the matrix the graphics card uses too. */
  static place(page) {
    const { dx, dy, scale, turn } = page.layout, [x0, y0, x1, y1] = page.box;
    const mx = (x0 + x1) / 2, my = (y0 + y1) / 2, a = (turn * Math.PI) / 180;
    const cos = Math.cos(a) * scale, sin = Math.sin(a) * scale;
    return [cos, sin, -sin, cos, mx + dx - cos * mx + sin * my, my + dy - sin * mx - cos * my];
  }

  middle() {
    const { layout, box } = this.ask.page();
    return [(box[0] + box[2]) / 2 + layout.dx, (box[1] + box[3]) / 2 + layout.dy];
  }

  /** The corners and the turning knob on the screen; null when there is nothing to hold. */
  handles() {
    const page = this.ask.page(), camera = this.ask.camera();
    if (!this.chosen || !page?.strokes) return null;
    const [a, b, c, d, e, f] = Arrange.place(page), [x0, y0, x1, y1] = page.box;
    const pad = 2.5 / page.layout.scale;
    const at = (x, y) => camera.toScreen(a * x + c * y + e, b * x + d * y + f);
    const corners = [at(x0 - pad, y0 - pad), at(x1 + pad, y0 - pad), at(x1 + pad, y1 + pad), at(x0 - pad, y1 + pad)];
    const top = [(corners[0][0] + corners[1][0]) / 2, (corners[0][1] + corners[1][1]) / 2];
    const foot = [(corners[2][0] + corners[3][0]) / 2, (corners[2][1] + corners[3][1]) / 2];
    const long = Math.hypot(top[0] - foot[0], top[1] - foot[1]) || 1;
    const turn = [top[0] + ((top[0] - foot[0]) / long) * 24, top[1] + ((top[1] - foot[1]) / long) * 24];
    return { corners, turn, over: this.over };
  }

  under(x, y) {
    const handles = this.handles();
    if (handles) {
      const near = ([a, b]) => Math.hypot(a - x, b - y) < REACH;
      if (near(handles.turn)) return "turn";
      const corner = handles.corners.findIndex(near);
      if (corner >= 0) return `corner${corner}`;
    }
    const page = this.ask.page();
    if (!page?.strokes) return "";
    // Back through the layout, to the drawing's own box.
    const [a, b, c, d, e, f] = Arrange.place(page), [sx, sy] = this.ask.camera().toSheet(x, y);
    const det = a * d - b * c;
    const px = (d * (sx - e) - c * (sy - f)) / det, py = (a * (sy - f) - b * (sx - e)) / det;
    const [x0, y0, x1, y1] = page.box, pad = 3 / page.layout.scale;
    return px > x0 - pad && px < x1 + pad && py > y0 - pad && py < y1 + pad ? "body" : "";
  }

  point(e) {
    const r = this.element.getBoundingClientRect();
    return [e.clientX - r.left, e.clientY - r.top];
  }

  down(e) {
    if (!this.ask.free() || e.button) return;
    const [x, y] = this.point(e), what = this.under(x, y);
    this.chosen = !!what;
    if (!what) return;
    this.element.setPointerCapture(e.pointerId);
    this.drag = { what, from: this.ask.camera().toSheet(x, y), layout: { ...this.ask.page().layout }, middle: this.middle() };
  }

  move(e) {
    if (!this.ask.free()) return;
    const [x, y] = this.point(e);
    if (!this.drag) {
      this.over = this.under(x, y);
      this.element.style.cursor = { "": "", body: "move", turn: "grab" }[this.over] ?? "nwse-resize";
      if (this.over === "corner1" || this.over === "corner3") this.element.style.cursor = "nesw-resize";
      return;
    }
    const { what, from, layout, middle } = this.drag, to = this.ask.camera().toSheet(x, y);
    if (what === "body") {
      this.ask.change({ ...layout, dx: layout.dx + to[0] - from[0], dy: layout.dy + to[1] - from[1] });
    } else if (what === "turn") {
      const angle = (p) => (Math.atan2(p[1] - middle[1], p[0] - middle[0]) * 180) / Math.PI;
      let turn = layout.turn + angle(to) - angle(from);
      const square = Math.round(turn / 90) * 90;
      if (Math.abs(turn - square) < 3) turn = square;
      this.ask.change({ ...layout, turn: ((turn % 360) + 360) % 360 });
    } else {
      const far = (p) => Math.hypot(p[0] - middle[0], p[1] - middle[1]);
      const scale = Math.min(Math.max((layout.scale * far(to)) / Math.max(far(from), 0.1), 0.05), 20);
      this.ask.change({ ...layout, scale });
    }
  }

  up() {
    if (!this.drag) return;
    const before = this.drag.layout, now = this.ask.page().layout;
    this.drag = null;
    if (["dx", "dy", "scale", "turn"].some((k) => before[k] !== now[k])) this.ask.change(now, true);
  }

  key(e) {
    const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (!this.chosen || !this.ask.free()) return false;
    if (e.key === "Escape") return this.drop(), true;
    if (!step) return false;
    const { layout } = this.ask.page(), by = e.shiftKey ? 10 : 1;
    this.ask.change({ ...layout, dx: layout.dx + step[0] * by, dy: layout.dy + step[1] * by }, true);
    return true;
  }
}
