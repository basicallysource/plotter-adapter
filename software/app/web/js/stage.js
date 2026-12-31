// The drawing on its sheet, sixty times a second: what is asked of it is set
// with plain fields, and each frame draws whatever they say.

import { Arrange } from "./arrange.js";
import { Camera } from "./camera.js";
import { Ink } from "./ink.js";
import { color, drawBack, drawBlanks, drawFront, rgb } from "./scene.js";
import { Playhead } from "./timeline.js";

const ALL = 1e9; // a second by which everything is written
const PREVIEW = 14; // a preview takes about this long, in seconds

export class Stage {
  constructor(element, machine) {
    this.element = element;
    this.machine = machine;
    [this.back, this.inkCanvas, this.front] = ["back", "ink", "front"].map((id) => document.getElementById(id));
    this.ink = new Ink(this.inkCanvas);
    this.camera = new Camera(machine);
    this.playhead = new Playhead();
    this.page = null; // the page as the server has it, with a layout that may be ahead of it
    this.drawing = null; // as the file has it
    this.program = null; // as the machine writes it
    this.running = false; // the program is shown, not the drawing
    this.writing = false; // and the page itself has begun
    this.preview = null; // seconds of the program, while it is previewed
    this.upTo = null; // a second to show instead of the machine's, to say how far it got
    this.lit = "";
    this.holderEmpty = false;
    this.dropping = false;
    this.pens = []; // of the drawing's colors
    this.held = []; // as they come into the holder; two colors may share one
    this.frames = [];
    this.blanks = null; // the form's blanks, see blanks.js
    this.onLayout = () => {};
    this.onPreviewEnd = () => {};
    this.arrange = new Arrange(this.front, {
      page: () => this.page,
      camera: () => this.camera,
      free: () => !this.running && this.preview === null && this.camera.view === "page" && !!this.drawing && this.page?.kind !== "test",
      change: (layout, done) => {
        this.page = { ...this.page, layout };
        this.onLayout(layout, !!done);
      },
    });
    this.recolor();
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => this.recolor());
    new ResizeObserver(() => this.resize()).observe(element);
    this.resize();
    this.last = performance.now();
    requestAnimationFrame(() => this.frame());
  }

  recolor() {
    this.colors = { warn: rgb(color("warn")), unwritten: rgb(color("unwritten")) };
  }

  resize() {
    this.width = this.element.clientWidth;
    this.height = this.element.clientHeight;
    this.dpr = Math.min(devicePixelRatio || 1, 2);
    for (const canvas of [this.back, this.inkCanvas, this.front]) {
      canvas.width = Math.round(this.width * this.dpr);
      canvas.height = Math.round(this.height * this.dpr);
    }
  }

  setDrawing(drawing) {
    this.ink.forget(this.drawing);
    this.drawing = drawing?.segments ? drawing : null;
    if (!this.drawing) this.arrange.drop();
  }

  setProgram(program) {
    this.ink.forget(this.program);
    this.program = program;
  }

  setPens(pens, held) {
    const inks = (list) => list.map((p) => ({ ...p, rgb: rgb(p.color) }));
    [this.pens, this.held] = [inks(pens), inks(held)];
  }

  startPreview() {
    if (!this.program) return;
    this.arrange.drop();
    this.preview = this.program.waits.at(-1)?.at ?? 0;
    this.previewPace = Math.max((this.program.total - this.preview) / PREVIEW, 1);
  }

  frame() {
    requestAnimationFrame(() => this.frame());
    const start = performance.now(), dt = Math.min((start - this.last) / 1000, 0.1);
    this.last = start;

    const { program } = this;
    let now = ALL;
    if (this.preview !== null) {
      now = this.preview = Math.min(this.preview + dt * this.previewPace, program?.total ?? 0);
      if (!program || now >= program.total) {
        this.preview = null;
        this.onPreviewEnd();
      }
    } else if (this.running) {
      now = this.upTo ?? this.playhead.tick(dt);
    }
    const timed = program && now !== ALL;
    const pen = timed ? this.penAt(now) : null;
    const at = pen ?? this.idle();
    this.camera.write(this.preview !== null || this.writing);
    this.camera.frame(this.width, this.height, at, dt);

    const placing = !timed && !!this.drawing;
    const look = {
      dpr: this.dpr, lit: this.lit, at, pen: this.upTo === null && !this.holderEmpty ? pen : null,
      shade: placing ? this.page : null, dropping: this.dropping, handles: placing ? this.arrange.handles() : null,
    };
    drawBack(this.back.getContext("2d"), this.width, this.height, this.camera, this.machine, look);
    this.drawInk(timed ? program : this.drawing, now, placing);
    drawFront(this.front.getContext("2d"), this.width, this.height, this.camera, this.machine, look);
    if (placing && this.blanks?.list.length) drawBlanks(this.back.getContext("2d"), this.camera, Arrange.place(this.page), this.blanks.list, this.blanks.over);
    this.blanks?.follow();
    this.frames.push(performance.now() - start);
    if (this.frames.length > 240) this.frames.shift();
  }

  drawInk(drawing, now, placing) {
    this.ink.clear();
    if (!drawing || !this.pens.length) return;
    const [a, b, c, d, e, f] = this.camera.matrix(), w = this.width / 2, h = this.height / 2;
    const place = placing && this.page ? Arrange.place(this.page) : [1, 0, 0, 1, 0, 0];
    this.ink.draw(drawing, {
      view: [a / w, -b / h, 0, c / w, -d / h, 0, e / w - 1, 1 - f / h, 1],
      place: [place[0], place[1], 0, place[2], place[3], 0, place[4], place[5], 1],
      scale: this.camera.now.k * this.dpr,
      pens: placing ? this.pens : this.held,
      warn: this.colors.warn,
      reach: placing && this.page ? this.page.reach : null,
      blocked: this.page?.blocked ?? [],
      unwritten: placing ? null : this.colors.unwritten,
    }, now);
  }

  penAt(seconds) {
    const { x, y, z } = this.program.pen(seconds);
    const run = this.program.runs.findLast((r) => r.from <= this.program.begun(seconds)) ?? this.program.runs[0];
    const pen = this.held[this.penInHolder ?? run?.pen ?? 0] ?? this.held[0];
    return { x, y, up: Math.max(z - this.program.up, 0), color: pen?.color ?? "#000" };
  }

  /** Where the pen would be with nothing under way: the head at the front, for the printer's view. */
  idle() {
    const { lies: [x0, y0, , y1], upright, penFromNozzle: [dx, dy] } = this.machine;
    const px = 128 + dx, py = 60 + dy;
    return upright ? { x: px - x0, y: y1 - py } : { x: py - y0, y: px - x0 };
  }
}
