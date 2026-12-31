// Three ways to look at the sheet, and the way from one to the next. A camera is
// the sheet's middle on the screen, how many pixels a millimeter has, and a turn.

const EASE = 0.7; // seconds from one view to another
const TOOLS = 58; // the row of buttons at the bottom

export class Camera {
  constructor(machine) {
    this.machine = machine;
    this.sheet = machine.sheet;
    this.view = "page";
    this.now = null;
    this.from = null;
    this.moved = 0;
    this.follow = null; // where the close-up looks, on the sheet
    this.top = 24; // kept free above the sheet
    this.writing = false; // the bed goes back and forth
    this.stands = null; // where the bed was seen last while it stood, mm from the nozzle
  }

  look(view) {
    if (view === this.view) return;
    this.view = view;
    this.go();
  }

  /** The bed begins to go back and forth, or stands again: the printer is seen from further away, or nearer. */
  write(writing) {
    if (writing === this.writing) return;
    this.writing = writing;
    if (this.view === "printer") this.go();
  }

  go() {
    this.from = this.now && { ...this.now };
    this.moved = 0;
    this.follow = null;
  }

  /** The camera for this frame. `pen` is where the pen is on the sheet. */
  frame(width, height, pen, dt) {
    const goal = this[this.view](width, height, pen, dt);
    if (!this.from) return (this.now = goal);
    this.moved = Math.min(this.moved + dt / EASE, 1);
    const t = this.moved < 0.5 ? 4 * this.moved ** 3 : 1 - (-2 * this.moved + 2) ** 3 / 2;
    const mix = (a, b) => a + (b - a) * t;
    this.now = {
      x: mix(this.from.x, goal.x), y: mix(this.from.y, goal.y), turn: mix(this.from.turn, goal.turn),
      k: this.from.k * (goal.k / this.from.k) ** t, machine: mix(this.from.machine, goal.machine),
    };
    if (this.moved === 1) this.from = null;
    return this.now;
  }

  page(width, height) {
    const [w, h] = this.sheet;
    const room = height - this.top - TOOLS;
    return { x: width / 2, y: this.top + room / 2, k: Math.min((width - 48) / w, room / h), turn: 0, machine: 0 };
  }

  close(width, height, pen, dt) {
    const [w, h] = this.sheet;
    const k = Math.max(this.page(width, height).k * 3.2, 7);
    this.follow ??= { x: pen.x, y: pen.y };
    // Glides after the pen, calmly: words move, letters do not. The nearer the
    // pen comes to the edge, the more it hurries.
    const far = Math.hypot(pen.x - this.follow.x, pen.y - this.follow.y) * k / Math.min(width, height);
    const pull = 1 - Math.exp(-dt * (1.2 + 14 * far * far));
    this.follow.x += (pen.x - this.follow.x) * pull;
    this.follow.y += (pen.y - this.follow.y) * pull;
    return { x: width / 2 - (this.follow.x - w / 2) * k, y: height / 2 - (this.follow.y - h / 2) * k, k, turn: 0, machine: 0 };
  }

  /**
   * From above, as the machine moves: the head left and right, the bed back and
   * forth under it. While it writes, all of the bed's way is in the picture and
   * the beam stands still; before that, the machine as it stands fills it.
   */
  printer(width, height, pen, dt) {
    const { lies: [x0, y0, x1, y1], upright, penFromNozzle, board, clamps } = this.machine;
    const nozzle = (upright ? y1 - pen.y : y0 + pen.x) - penFromNozzle[1]; // front to back
    this.stands = this.stands === null ? nozzle : this.stands + (nozzle - this.stands) * (1 - Math.exp(-dt * 6));
    const behind = Math.max(256, board[3], ...clamps.map((c) => c[3])), before = Math.min(0, board[1], ...clamps.map((c) => c[1]));
    // How far the picture reaches behind the beam and before it.
    const [back, front] = this.writing ? [behind, 256 - before] : [Math.max(behind - this.stands, 30), Math.max(this.stands - before, 30)];
    const room = height - this.top - TOOLS;
    const k = Math.min((width - 40) / 372, (room - 12) / (back + front));
    const beam = this.top + room / 2 + ((back - front) / 2) * k;
    return {
      x: width / 2 + ((x0 + x1) / 2 - 128) * k,
      y: beam - ((y0 + y1) / 2 - nozzle) * k,
      k, turn: upright ? 0 : -Math.PI / 2, machine: 1,
    };
  }

  /** Sheet mm to screen, as a, b, c, d, e, f of a canvas transform. */
  matrix(c = this.now) {
    const cos = Math.cos(c.turn) * c.k, sin = Math.sin(c.turn) * c.k;
    const mx = this.sheet[0] / 2, my = this.sheet[1] / 2;
    return [cos, sin, -sin, cos, c.x - cos * mx + sin * my, c.y - sin * mx - cos * my];
  }

  toSheet(x, y) {
    const [a, b, c, d, e, f] = this.matrix();
    const det = a * d - b * c;
    return [(d * (x - e) - c * (y - f)) / det, (a * (y - f) - b * (x - e)) / det];
  }

  toScreen(x, y) {
    const [a, b, c, d, e, f] = this.matrix();
    return [a * x + c * y + e, b * x + d * y + f];
  }
}
