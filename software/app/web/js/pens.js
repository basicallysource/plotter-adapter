// The person's pens: the list, one pen, a page that tries up to six of them, and
// what is read off that page, one question at a time.

import { $, adapterOf, check, make, sample, setText, tested } from "./panel.js";

const KINDS = { ballpoint: "Ballpoint", gel: "Gel", "felt tip": "Felt tip", marker: "Marker" };
const COLORS = ["#22232a", "#1f3a93", "#2f7fd1", "#1f7a4d", "#c0272d", "#e8742c", "#e2b007", "#7a3fa0", "#d94f8c", "#7b4a2b"];
const AT_MOST = 6;

export class Pens {
  constructor({ machine, send, open, changed, drew }) {
    Object.assign(this, { machine, send, open, changed, drew });
    this.pen = null; // the one that is open; its id is "" while it is new
    this.tried = new Set();
    this.test = null; // the last page written with several pens, to be read
    this.at = 0; // the reading asked about
    this.answers = {};

    $("kinds").replaceChildren(...Object.entries(KINDS).map(([kind, name]) => make("button", { textContent: name, dataset: { kind }, onclick: () => this.edit({ kind, press: null }) })));
    $("adapters").replaceChildren(...machine.adapters.map(([name, a, b]) =>
      make("button", { textContent: `${a} to ${b}`, title: `${name} adapter`, dataset: { adapter: name }, onclick: () => this.edit({ barrel: Math.round((a + b) / 2) }) })));
    $("inks").replaceChildren(...COLORS.map((color) => make("button", { ariaLabel: color, dataset: { ink: color }, style: `--ink: ${color}`, onclick: () => this.edit({ color }) })),
      $("own-color"));
    $("own-color").oninput = () => this.edit({ color: $("own-color").value });
    $("pen-name").oninput = () => this.edit({ name: $("pen-name").value });
    $("barrel").onchange = () => this.edit({ barrel: Math.min(Math.max(Number($("barrel").value) || 8, 7), 18.5) });

    const { least, most } = machine.press;
    Object.assign($("press"), { min: least, max: most, onchange: () => this.edit({ press: Number($("press").value) ? Math.min(Math.max(Number($("press").value), least), most) : null }) });

    $("mine").onclick = () => this.list();
    $("pen-add").onclick = () => this.show({ id: "", name: "", kind: "felt tip", color: COLORS[0], barrel: 9, press: null });
    $("pen-save").onclick = () => this.save();
    $("pen-remove").onclick = () => this.remove();
    $("pen-back").onclick = () => this.list();
    $("tests").onclick = () => this.choose();
    $("tests-back").onclick = () => this.list();
    $("tests-go").onclick = () => this.write("pens", [...this.tried]);
    $("tests-read").onclick = () => this.read();
    $("read-back").onclick = () => (this.at ? this.ask(this.at - 1) : this.choose());
    $("read-next").onclick = () => (this.at + 1 < this.test.readings.length ? this.ask(this.at + 1) : this.keep());
    $("measure").onclick = () => this.measure();
    $("measure-back").onclick = () => this.show(this.pen);
    $("measure-save").onclick = () => this.place();
    for (const b of document.querySelectorAll("[data-test]")) b.onclick = () => this.write(b.dataset.test, [this.pen.id]);
  }

  /** One sheet takes the place of another. */
  turn(id) {
    for (const sheet of document.querySelectorAll("dialog[open]")) sheet.close();
    this.open(id);
  }

  // -- all of them ------------------------------------------------------------------

  list() {
    this.turn("pens-sheet");
    $("all-pens").replaceChildren(...this.machine.pens.map((pen) => make("button", { className: "pen", onclick: () => this.show(pen) },
      sample(pen), make("span", { textContent: pen.name }), make("small", { textContent: tested(pen) }), make("span", { className: "more", textContent: "›" }))));
  }

  // -- one ----------------------------------------------------------------------------

  show(pen) {
    this.turn("pen-sheet");
    this.pen = { ...pen };
    $("pen-name").value = pen.name;
    this.draw();
    if (!pen.id) $("pen-name").focus();
  }

  edit(change) {
    Object.assign(this.pen, change);
    this.draw();
  }

  draw() {
    const { pen } = this, known = this.machine.pens.find((p) => p.id === pen.id && p.kind === pen.kind);
    setText("pen-title", pen.id ? "Pen" : "New pen");
    check("kinds", "kind", pen.kind);
    check("inks", "ink", pen.color);
    check("adapters", "adapter", adapterOf(this.machine, pen)[0]);
    $("own-color").value = pen.color;
    $("own-color").ariaChecked = String(!COLORS.includes(pen.color));
    if (document.activeElement !== $("barrel")) $("barrel").value = pen.barrel;
    if (document.activeElement !== $("press")) $("press").value = pen.press ?? "";
    $("press").placeholder = this.machine.press.kinds[pen.kind];
    // What is known of it, or how its kind usually is.
    const like = known ?? { width: { ballpoint: 0.35, gel: 0.5, "felt tip": 0.5, marker: 1 }[pen.kind], speed: { ballpoint: 110, gel: 65, "felt tip": 120, marker: 200 }[pen.kind] };
    setText("fact-width", `${like.width} mm`);
    setText("fact-speed", `${Math.round(like.speed)} mm/s`);
    setText("fact-letters", `${(like.smallest ?? 3 * like.width).toFixed(1)} mm`);
    setText("fact-from", known?.tested ? tested(known) : "Guessed from its kind. A pen test shows what it does.");
    $("pen-remove").style.visibility = $("tip-line").style.visibility = pen.id ? "visible" : "hidden";
    $("pen-save").disabled = !pen.name.trim();
  }

  async save() {
    const { id, name, kind, color, barrel, press } = this.pen;
    if (!(await this.send("pen/write", { id, name, kind, color, barrel, press }))) return;
    await this.changed();
    this.list();
  }

  async remove() {
    if (!(await this.send("pen/remove", { id: this.pen.id }))) return;
    this.tried.delete(this.pen.id);
    await this.changed();
    this.list();
  }

  // -- where its tip is -------------------------------------------------------------------

  measure() {
    this.turn("measure-sheet");
    setText("measure-name", this.pen.name);
    $("left").value = $("top").value = this.machine.frame;
    $("highest").value = 0;
  }

  async place() {
    const numbers = Object.fromEntries(["left", "top", "highest"].map((id) => [id, Number($(id).value)]));
    if (!(await this.send("pen/measure", { id: this.pen.id, barrel: this.pen.barrel, ...numbers }))) return;
    await this.changed();
    this.show(this.machine.pens.find((p) => p.id === this.pen.id));
  }

  // -- a page that tries them ----------------------------------------------------------------

  async choose() {
    this.test = await (await fetch("/api/pen/test")).json();
    this.turn("tests-sheet");
    $("tests-read").hidden = !this.test;
    this.drawTried();
  }

  drawTried() {
    $("tried").replaceChildren(...this.machine.pens.map((pen) => {
      const on = this.tried.has(pen.id);
      return make("button", {
        className: "pen", role: "checkbox", ariaChecked: String(on), disabled: !on && this.tried.size >= AT_MOST,
        onclick: () => { on ? this.tried.delete(pen.id) : this.tried.add(pen.id); this.drawTried(); },
      }, sample(pen), make("span", { textContent: pen.name }), make("small", { textContent: tested(pen) }), make("span", { className: "tick", textContent: "✓" }));
    }));
    const n = this.tried.size;
    setText("tests-go", n > 1 ? `Page for ${n} pens` : n ? "Page for 1 pen" : "Choose up to 6");
    $("tests-go").disabled = !n;
  }

  async write(which, pens) {
    this.drew();
    if (await this.send("page/test", { which, pens })) for (const sheet of document.querySelectorAll("dialog[open]")) sheet.close();
  }

  // -- what is seen on it ------------------------------------------------------------------------

  async read() {
    this.test = await (await fetch("/api/pen/test")).json();
    if (!this.test) return;
    this.answers = {};
    this.turn("read-sheet");
    this.ask(0);
  }

  ask(at) {
    this.at = at;
    const { readings } = this.test, reading = readings[at], pen = this.machine.pens.find((p) => p.id === reading.pen);
    $("read-pen").replaceChildren(sample(pen), make("span", { textContent: pen.name }), make("small", { textContent: `${at + 1} of ${readings.length}` }));
    setText("read-question", reading.question);
    const places = reading.choices.filter((c) => c.box), [x0, y0, x1, y1] = reading.box, svg = (tag, props) => {
      const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
      for (const [k, v] of Object.entries(props)) e.setAttribute(k, v);
      return e;
    };
    // The lines as they are meant, thin: how thick they came out is what the paper tells.
    const picture = svg("svg", { viewBox: `${x0 - 1} ${y0 - 1} ${x1 - x0 + 2} ${y1 - y0 + 2}` });
    for (const [own, line] of reading.lines) picture.append(svg("polyline", { points: line.map((p) => p.join(",")).join(" "), stroke: own ? pen.color : "#858a94" }));
    for (const choice of places) {
      const [a, b, c, d] = choice.box, place = svg("rect", { x: a, y: b, width: c - a, height: d - b, rx: 0.8, "data-choice": String(choice.value) });
      place.addEventListener("click", () => this.pick(choice));
      picture.append(place);
    }
    $("read-picture").replaceChildren(picture);
    $("read-choices").replaceChildren(...reading.choices.map((choice) => make("button", {
      textContent: choice.box ? choice.label : { none: "None", missing: "Missing in both" }[choice.value] ?? choice.label,
      dataset: { choice: String(choice.value) }, role: "radio", onclick: () => this.pick(choice),
    })));
    this.drawPick();
  }

  pick(choice) {
    const { pen, reading } = this.test.readings[this.at], mine = (this.answers[pen] ??= {});
    if (mine[reading] === choice.value) delete mine[reading];
    else mine[reading] = choice.value;
    this.drawPick();
  }

  drawPick() {
    const { pen, reading, choices } = this.test.readings[this.at], value = this.answers[pen]?.[reading], last = this.at + 1 === this.test.readings.length;
    check("read-choices", "choice", value);
    check("read-picture", "choice", value);
    setText("read-means", value === undefined ? "" : sentence(choices.find((c) => c.value === value).means));
    setText("read-next", last ? "Save" : value === undefined ? "Skip" : "Next");
    setText("read-back", this.at ? "Back" : "Cancel");
    $("read-next").disabled = last && !Object.values(this.answers).some((a) => Object.keys(a).length);
  }

  async keep() {
    if (!(await this.send("pen/read", { answers: this.answers }))) return;
    await this.changed();
    this.list();
  }
}

const sentence = (words) => `${words[0].toUpperCase()}${words.slice(1)}.`;
