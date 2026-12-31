// The drawing and its program as the server sends them: every piece of ink with
// the second it is written, and the way of the pen. See penapp/picture.py.

export const SEGMENT = 7; // x0 y0 x1 y1 (mm on the sheet), begins, ends (s), stroke
const STEP = 4; // seconds, pen x y on the sheet, nozzle height

export class Drawing {
  constructor(buffer) {
    const size = new DataView(buffer).getUint32(0, true);
    Object.assign(this, JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, size))));
    const floats = new Float32Array(buffer, 4 + size);
    this.ink = floats.subarray(0, this.segments * SEGMENT);
    this.strokes = strokesOf(this.ink, this.segments);
    this.way = floats.subarray(this.ink.length, this.ink.length + this.steps * STEP);
  }

  /** How many pieces have begun by this second. They are in order of time. */
  begun(seconds) {
    return firstAfter(this.ink, SEGMENT, 4, this.segments, seconds);
  }

  /** Where the pen is: its place on the sheet, the nozzle's height. */
  pen(seconds) {
    const { way, steps } = this;
    if (!steps) return { x: this.rest?.[0] ?? 0, y: this.rest?.[1] ?? 0, z: this.rest?.[2] ?? 99 };
    const i = firstAfter(way, STEP, 0, steps, seconds);
    const b = Math.min(i, steps - 1) * STEP;
    const a = Math.max(i - 1, 0) * STEP;
    const span = way[b] - way[a];
    const part = span > 0 ? Math.min(Math.max((seconds - way[a]) / span, 0), 1) : 1;
    const at = (k) => way[a + k] + (way[b + k] - way[a + k]) * part;
    return { x: at(1), y: at(2), z: at(3) };
  }

  /** The second at which a stroke begins. */
  begins(stroke) {
    const i = firstAfter(this.strokes, 1, 0, this.segments, stroke - 0.5);
    return i < this.segments ? this.ink[i * SEGMENT + 4] : Infinity;
  }
}

/** The stroke of each piece; a test line belongs to the stroke before it. */
function strokesOf(ink, segments) {
  const strokes = new Float32Array(segments);
  for (let i = 0, last = -1; i < segments; i++) strokes[i] = last = Math.max(ink[i * SEGMENT + 6], last);
  return strokes;
}

function firstAfter(array, stride, offset, count, value) {
  let low = 0, high = count;
  while (low < high) {
    const mid = (low + high) >> 1;
    if (array[mid * stride + offset] <= value) low = mid + 1;
    else high = mid;
  }
  return low;
}

/** Runs the pen between two words from the server: never back, never past the limit. */
export class Playhead {
  constructor() {
    this.seconds = 0;
    this.told = { at: 0, limit: 0, pace: 0, when: 0 };
    this.fresh = true;
  }

  tell(run) {
    this.told = { at: run.at, limit: run.limit, pace: run.running ? run.pace : 0, when: performance.now() / 1000 };
    if (this.fresh) this.seconds = run.at;
    this.fresh = false;
  }

  tick(dt) {
    const { at, limit, pace, when } = this.told;
    const want = Math.min(at + (performance.now() / 1000 - when) * pace, limit);
    const off = want - this.seconds;
    if (Math.abs(off) > 12 * Math.max(pace, 1)) this.seconds = want;
    // Hurry or hang back a little instead of jumping.
    else if (pace) this.seconds += dt * pace * Math.min(Math.max(1 + off / (1.5 * pace), 0.15), 4);
    else if (off > 0) this.seconds += Math.min(off, off * dt * 4 + dt * 0.2);
    this.seconds = Math.min(this.seconds, Math.max(limit, at));
    return this.seconds;
  }
}
