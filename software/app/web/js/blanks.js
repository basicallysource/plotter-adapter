// Filling in a form on the sheet itself: point at a blank, click, type. A box to
// tick is ticked by the click. Enter and Tab go on to the next, in the form's own order.

import { Arrange } from "./arrange.js";

export class Blanks {
  constructor(stage, fill) {
    this.stage = stage;
    this.fill = fill; // sends all answers to the server
    this.list = [];
    this.answers = {};
    this.over = null;
    this.at = null; // the blank being written in
    this.input = document.createElement("input");
    this.input.className = "blank";
    this.input.hidden = true;
    this.input.spellcheck = false;
    stage.element.append(this.input);
    this.input.addEventListener("input", () => this.write());
    this.input.addEventListener("blur", () => this.leave());
    this.input.addEventListener("keydown", (e) => this.key(e));
    // Before the stage's own: a blank is written in, not moved.
    stage.front.addEventListener("pointermove", (e) => this.move(e), true);
    stage.front.addEventListener("pointerdown", (e) => this.down(e), true);
  }

  set(list, answers) {
    this.list = list;
    this.answers = { ...answers };
    this.over = null;
    if (this.at) this.at = list.find((b) => b.name === this.at.name) ?? null;
    if (!this.at) this.input.hidden = true;
  }

  get open() {
    const { stage } = this;
    return this.list.length > 0 && !stage.running && stage.preview === null && stage.camera.view === "page";
  }

  find(e) {
    if (!this.open || this.stage.arrange.drag) return null;
    const { stage } = this, r = stage.front.getBoundingClientRect();
    const [x, y] = stage.camera.toSheet(e.clientX - r.left, e.clientY - r.top);
    const [a, b, c, d, f, g] = Arrange.place(stage.page), det = a * d - b * c;
    const px = (d * (x - f) - c * (y - g)) / det, py = (a * (y - g) - b * (x - f)) / det;
    for (const blank of this.list) {
      const box = blank.boxes.findIndex(([x0, y0, x1, y1]) => px >= x0 && px <= x1 && py >= y0 && py <= y1);
      if (box >= 0) return { blank, box };
    }
    return null;
  }

  move(e) {
    this.over = this.find(e);
    this.stage.front.title = this.over ? this.over.blank.name : "";
    if (!this.over) return;
    e.stopImmediatePropagation();
    this.stage.arrange.over = "";
    this.stage.front.style.cursor = this.over.blank.kind === "choice" ? "pointer" : "text";
  }

  down(e) {
    const hit = this.find(e);
    if (!hit) return;
    e.stopImmediatePropagation();
    e.preventDefault();
    this.stage.arrange.drop();
    const { blank, box } = hit;
    if (blank.kind === "choice") {
      const value = blank.values[box];
      if (this.answers[blank.name] === value) delete this.answers[blank.name];
      else this.answers[blank.name] = value;
      this.fill(this.answers, 0);
    } else this.enter(blank);
  }

  enter(blank) {
    this.at = blank;
    this.input.value = this.answers[blank.name] ?? "";
    this.input.maxLength = blank.length || 500;
    this.input.hidden = false;
    this.follow();
    this.input.focus();
  }

  write() {
    if (!this.at) return;
    this.answers[this.at.name] = this.input.value;
    this.fill(this.answers, 700);
  }

  leave() {
    if (this.at) this.fill(this.answers, 0);
    this.at = null;
    this.input.hidden = true;
  }

  key(e) {
    if (e.key === "Escape") return this.input.blur();
    if (e.key !== "Enter" && e.key !== "Tab") return;
    e.preventDefault();
    const words = this.list.filter((b) => b.kind === "words");
    const next = words[(words.indexOf(this.at) + (e.shiftKey ? words.length - 1 : 1)) % words.length];
    this.write();
    this.enter(next);
  }

  /** Keep the input over its blank while the window or the sheet changes. */
  follow() {
    if (this.input.hidden || !this.at) return;
    if (!this.open) return this.input.blur();
    const { stage } = this, [a, b, c, d, e, f] = Arrange.place(stage.page), [x0, y0, x1, y1] = this.at.boxes[0];
    const at = (x, y) => stage.camera.toScreen(a * x + c * y + e, b * x + d * y + f);
    const [px, py] = at(x0, y0), [qx, qy] = at(x1, y1);
    const height = Math.max(Math.abs(qy - py), 22), width = Math.max(Math.abs(qx - px), 60);
    Object.assign(this.input.style, { left: `${Math.min(px, qx)}px`, top: `${(py + qy) / 2 - height / 2}px`, width: `${width}px`, height: `${height}px` });
  }
}
