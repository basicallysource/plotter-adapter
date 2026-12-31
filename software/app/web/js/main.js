// The window: listens to the server, tells the stage and the panel what to show,
// and sends what the person does.

import { $, check, clock, drawLayout, drawPens, drawPrinter, drawPrinters, drawRun, drawSave, drawSetup, setText } from "./panel.js";
import { Blanks } from "./blanks.js";
import { Pens } from "./pens.js";
import { Stage } from "./stage.js";
import { Drawing } from "./timeline.js";

// In its own window: room for the Mac's buttons, and a menu that reaches in here.
const shell = window.shell;
document.documentElement.classList.toggle("window", !!shell);

const machine = await (await fetch("/api/machine")).json();
const stage = new Stage($("stage"), machine);
if (shell) stage.camera.top = 44;
let state = null;
const shown = { version: -1, plan: -1, job: null, step: null, form: "", at: "" }; // what the stage has
let asked = 0; // changes of the page on their way to the server
let viewChosen = false; // the person picked a view during this run
let holding = null; // the "written up to here" slider, in strokes

// -- talking to the server --------------------------------------------------

async function send(path, body = {}) {
  const form = body instanceof FormData;
  const answer = await fetch(`/api/${path}`, {
    method: "POST", body: form ? body : JSON.stringify(body), headers: form ? {} : { "Content-Type": "application/json" },
  }).catch(() => null);
  if (!answer) say("The app isn’t running");
  else if (!answer.ok) {
    const { words } = await answer.json().catch(() => ({ words: "That didn’t work" }));
    if (words) say(words);
  }
  return !!answer?.ok;
}

function say(words) {
  setText("toast", words);
  $("toast").hidden = false;
  clearTimeout(say.timer);
  say.timer = setTimeout(() => ($("toast").hidden = true), 3500);
}

const byId = (ids) => ids.map((id) => machine.pens.find((p) => p.id === id)).filter(Boolean);

async function set(change) {
  asked++;
  await send("page/set", change);
  asked--;
}

const blob = async (path) => {
  const answer = await fetch(`/api/${path}`);
  return answer.ok ? new Drawing(await answer.arrayBuffer()) : null;
};

/** The app says how things stand at least once a second; silence means that it is gone. */
function listen() {
  const socket = new WebSocket(`ws://${location.host}/api/live`);
  const gone = () => {
    // The printer writes on; only this window no longer hears of it.
    const printer = { ...state?.printer, closed: true };
    if (state) take({ ...state, printer });
    else drawPrinter({ printer });
  };
  let silence = setTimeout(gone, 4000);
  socket.onmessage = (e) => {
    clearTimeout(silence);
    silence = setTimeout(gone, 4000);
    take(JSON.parse(e.data));
  };
  socket.onclose = () => {
    clearTimeout(silence);
    gone();
    setTimeout(listen, 1000);
  };
}

async function take(news) {
  state = news;
  if (state.run) stage.playhead.tell(state.run);
  if (take.busy) return; // the one under way shows the newest state when it is done
  take.busy = true;
  // What cannot be fetched now is tried again with the next word from the app.
  const all = await fetchWhatChanged().then(() => true, () => false);
  take.busy = false;
  if (all) show();
  else drawPrinter(state);
}

/** The numbers behind the newest state, all of them, before anything of it is shown. */
async function fetchWhatChanged() {
  for (;;) {
    const { page, printer } = state;
    if (printer.closed) return;
    const at = `${printer.serial} ${printer.mounts[printer.serial]}`; // the holder sits elsewhere on another plate
    if (at !== shown.at) {
      Object.assign(machine, await (await fetch("/api/machine")).json());
      shown.at = at;
    } else if (page.version !== shown.version) {
      const form = page.kind === "pdf" ? `${page.name} ${page.options.page ?? 0}` : "";
      const [drawing, blanks] = await Promise.all([blob("drawing"), form && form !== shown.form ? (await fetch("/api/blanks")).json() : []]);
      stage.page = page;
      stage.setDrawing(drawing);
      if (form !== shown.form) stage.blanks.set(blanks, page.options.answers ?? {});
      Object.assign(shown, { version: page.version, form });
    } else if (page.plan !== shown.plan && !page.planning) {
      stage.setProgram(page.seconds === null ? null : await blob("program"));
      shown.plan = page.plan;
    } else return;
  }
}

function show() {
  const { page, run } = state;
  document.body.classList.remove("waiting");
  if (!asked && !stage.arrange.drag) stage.page = page;
  stage.writing = run?.step === "writing";
  stage.setPens(byId(page.pens), byId(page.order));
  if ((run?.job ?? null) !== shown.job) began(run);
  if (run && shown.step !== run.step) stepped(run);
  shown.step = run?.step ?? null;
  // The holder is shown empty until someone said that the pen is in it.
  if (run) stage.holderEmpty = run.homed ? run.step === "done" : ["pens", "board", "empty", "done"].includes(run.step) || (run.step === "pen" && !["going on", "to the corner"].includes(run.doing));
  draw();
}

function began(run) {
  shown.job = run?.job ?? null;
  stage.running = !!run;
  stage.playhead.fresh = true;
  if (run) stage.playhead.tell(run);
  stage.preview = null;
  stage.upTo = holding = null;
  stage.arrange.drop();
  viewChosen = false;
  if (!run) {
    look("page");
    film(false);
  }
}

function stepped(run) {
  // The step's own things are lit in the printer's view; the page takes over to write.
  stage.lit = { pens: "", board: "board", empty: "holder", sheet: "board", clear: "holder", pen: "holder", swap: "holder" }[run.step] ?? "";
  stage.penInHolder = ["sheet", "clear", "pen", "swap", "dot"].includes(run.step) ? run.pen : null;
  if (!viewChosen) look(["writing", "done", "stopped"].includes(run.step) ? "page" : "printer");
  if (run.step === "stopped" && run.stroke > 0) {
    $("written").max = state.page.strokes;
    $("written").value = run.stroke;
    written();
  } else {
    holding = stage.upTo = null;
  }
}

/** The drawing up to where the slider is: what is on the paper already. */
function written() {
  holding = Number($("written").value);
  stage.upTo = stage.program ? Math.min(stage.program.begins(holding), stage.program.total) : null;
}

function look(view) {
  stage.camera.look(view);
  check("views", "view", view);
}

// -- drawing the words --------------------------------------------------------

function draw() {
  if (!state) return;
  const { page, run } = state;
  const empty = !page.strokes && !run && !drawSetup.writing;
  $("empty").hidden = !empty;
  $("tools").hidden = empty;
  $("setup").hidden = !!run;
  $("run").hidden = !run;
  $("preview").disabled = !stage.program || !!page.problem;
  $("preview").hidden = !!run;
  setText("preview", stage.preview === null ? "Preview" : "Stop");
  drawPrinter(state);
  if ($("printer-sheet").open) drawPrinters(state, picked, pick, !!shell, (performance.now() - connected) / 1000);
  if (run) drawRun({ ...state, run: now(run) }, byId(page.order), machine);
  else {
    drawSetup(state);
    drawPens(machine, page, (pens) => page.pens.length && set({ pens }));
    if (stage.page) drawLayout(stage.page.layout);
  }
}

/** The run with the numbers that move by themselves, as of this moment. */
function now(run) {
  const gone = (performance.now() / 1000 - stage.playhead.told.when) * state.printer.pace;
  return {
    ...run,
    left: run.running ? ((run.total - stage.playhead.seconds) / run.pace) * state.printer.pace + run.ahead : run.left,
    countdown: run.countdown === null ? null : Math.max(run.countdown - gone, 0),
    stroke: holding ?? run.stroke,
  };
}

setInterval(() => {
  if (!state?.run) return;
  const run = now(state.run), part = Math.min(stage.playhead.seconds / run.total, 1);
  drawRun({ ...state, run }, stage.held, machine);
  $("bar").firstElementChild.style.width = $("film-bar").style.width = `${(part * 100).toFixed(2)}%`;
  setText("film-time", run.step === "writing" && !run.paused ? clock(run.left) : $("now-title").textContent);
}, 200);

// -- the page --------------------------------------------------------------------

async function openFile(file) {
  if (!file) return;
  if (state?.run) return say("A page is being written");
  drawSetup.writing = false;
  const form = new FormData();
  form.append("file", file);
  shown.form = null; // the same name may be another file
  await send("page/file", form);
  if (/\.(txt|md|text)$/i.test(file.name)) $("text").value = await file.text();
}

$("choose").onclick = $("replace").onclick = () => $("file").click();
$("file").onchange = () => { openFile($("file").files[0]); $("file").value = ""; };
$("remove").onclick = () => { drawSetup.writing = false; $("text").value = ""; send("page/clear"); };

const over = (on) => (e) => {
  e.preventDefault();
  stage.dropping = on && !state?.run;
};
addEventListener("dragover", over(true));
addEventListener("dragleave", (e) => !e.relatedTarget && over(false)(e));
addEventListener("drop", (e) => { over(false)(e); openFile(e.dataTransfer.files[0]); });

const HANDS = { script: "Script", print: "Print", round: "Round", slanted: "Slanted", tech: "Drafting", bird: "Bird", society: "Formal", plain: "Plain" };
$("hand").replaceChildren(...machine.hands.map((h) => new Option(HANDS[h] ?? h, h)));
if (machine.hands.includes("script")) $("hand").value = "script";
$("letter-size").value = 2.3;

$("write").onclick = () => {
  drawSetup.writing = true;
  draw();
  $("text").focus();
};
function letter() {
  setText("letter-size-out", `${Number($("letter-size").value).toFixed(1)} mm`);
  clearTimeout(letter.timer);
  letter.timer = setTimeout(
    () => send("page/letter", { text: $("text").value, options: { hand: $("hand").value, size_mm: Number($("letter-size").value) } }), 220);
}
for (const id of ["text", "hand", "letter-size"]) $(id).addEventListener("input", letter);
setText("letter-size-out", "2.3 mm");

function change(layout, done = true) {
  stage.page = { ...stage.page, layout };
  drawLayout(layout);
  clearTimeout(change.timer);
  if (done) set({ layout });
  else change.timer = setTimeout(() => set({ layout }), 250);
}
stage.onLayout = change;
$("size").oninput = () => {
  const scale = 2 ** Number($("size").value);
  change({ ...stage.page.layout, scale: Math.abs(scale - 1) < 0.02 ? 1 : scale }, false);
};
const turned = (by) => () => change({ ...stage.page.layout, turn: (Math.round((stage.page.layout.turn + by) / 90) * 90 + 360) % 360 });
$("turn-left").onclick = turned(-90);
$("turn-right").onclick = turned(90);
$("reset").onclick = () => change({ ...state.page.home });
$("fit").onclick = () => {
  // As large as it goes in the middle of what the pen can reach.
  const { box, layout, safe: [x0, y0, x1, y1] } = stage.page, side = layout.turn % 180 !== 0;
  const w = box[2] - box[0] || 1, h = box[3] - box[1] || 1, room = 2;
  const scale = Math.min((x1 - x0 - room) / (side ? h : w), (y1 - y0 - room) / (side ? w : h));
  change({ ...layout, scale, dx: (x0 + x1) / 2 - (box[0] + box[2]) / 2, dy: (y0 + y1) / 2 - (box[1] + box[3]) / 2 });
};
$("sheet-back").onclick = () => set({ sheet: (state.page.options.page ?? 0) - 1 });
$("sheet-on").onclick = () => set({ sheet: (state.page.options.page ?? 0) + 1 });
for (const b of $("speeds").children) b.onclick = () => set({ speed: b.dataset.speed });
$("rehearsal").onchange = () => set({ rehearsal: $("rehearsal").checked });

// -- pens ---------------------------------------------------------------------

const pens = new Pens({
  machine, send, open,
  changed: async () => {
    machine.pens = (await (await fetch("/api/machine")).json()).pens;
    if (!machine.pens.some((p) => p.id === drawPens.first)) drawPens.first = undefined;
    show();
  },
  drew: () => (drawSetup.writing = false),
});

async function leaveAndRead() {
  const { penTest } = state.page;
  if (await send("run/leave") && penTest) pens.read();
}

// -- a form's blanks ----------------------------------------------------------

stage.blanks = new Blanks(stage, (answers, after) => {
  clearTimeout(stage.blanks.timer);
  stage.blanks.timer = setTimeout(() => send("page/fill", { answers }), after);
});

// -- the run -------------------------------------------------------------------------

$("begin").onclick = () => send("run/begin");
$("next").onclick = () => send("run/next");
$("first").onclick = () => {
  const { run } = state;
  if (run.step === "done") return leaveAndRead();
  if (run.step === "stopped") return send("run/again", { stroke: holding ?? run.stroke });
  if (run.paused) return send("run/resume");
  if (run.step === "writing") return run.mayPause ? send("run/pause") : open("pause-sheet");
  send("run/answer", { step: run.step });
};
$("second").onclick = () => {
  const { step, doing } = state.run;
  if (step === "clear" && !doing) send("run/home");
  else if (["stopped", "done"].includes(step) || doing === "stopping") send("run/leave");
  else send("run/stop", step === "dot" ? { why: "dry" } : {});
};
$("pause-go").onclick = () => send("run/pause");
$("pause-stop").onclick = () => send("run/stop");
$("written").oninput = written;

// -- looking ----------------------------------------------------------------------------

for (const b of $("views").children) b.onclick = () => { viewChosen = true; look(b.dataset.view); };
$("preview").onclick = () => {
  if (stage.preview === null) stage.startPreview();
  else stage.preview = null;
  draw();
};
stage.onPreviewEnd = draw;

function film(on) {
  document.body.classList.toggle("filming", on);
  $("film-words").hidden = !on;
}
$("film").onclick = () => film(true);
$("film-close").onclick = () => film(false);
addEventListener("pointermove", () => {
  document.body.classList.remove("still");
  clearTimeout(film.timer);
  film.timer = setTimeout(() => document.body.classList.add("still"), 2500);
});
addEventListener("keydown", (e) => {
  if (e.target.matches("textarea, select, input") || document.querySelector("dialog[open]")) return;
  if (e.key === "Escape" && document.body.classList.contains("filming")) return film(false);
  if (stage.arrange.key(e)) return e.preventDefault();
  if (e.key === "f" && !e.metaKey && !e.ctrlKey) film(!document.body.classList.contains("filming"));
});

/** Open a sheet with nothing in it chosen: the browser would put its ring on the first field. */
function open(id) {
  $(id).showModal();
  document.activeElement.blur();
}

// -- printers -------------------------------------------------------------------------------

let picked = "", connected = -Infinity;
function pick(serial) {
  picked = serial;
  $("host").value = state.printer.all.find((p) => p.serial === serial)?.host ?? "";
  $("code").value = "";
  draw();
}
$("options").onclick = () => { open("printer-sheet"); pick(state.printer.serial); };
for (const id of ["host", "code"]) $(id).oninput = draw;
$("connect").onclick = async () => {
  connected = performance.now();
  await send("printer", { serial: picked, host: $("host").value, code: $("code").value });
  $("code").value = "";
  draw();
};
for (const b of $("paces").children) b.onclick = () => send("practice", { speed: Number(b.dataset.pace) });
$("try-cut").onclick = () => { send("practice", { cut: 30 }); $("printer-sheet").close(); };
$("try-off").onclick = () => { send("practice", { off: 30 }); $("printer-sheet").close(); };
for (const b of $("mounts").children) b.onclick = () => send("mount", { serial: picked, mount: b.dataset.mount });
$("filming").onchange = () => send(`film/${$("filming").checked ? "on" : "off"}`);
$("films").onclick = $("lapse-show").onclick = () => send("film/show");
$("try-fault").onclick = () => { send("practice", { fault: true }); $("printer-sheet").close(); };

// -- a file for a card ------------------------------------------------------------------------

$("save").onclick = () => { drawSave(state); open("save-sheet"); };
$("save-go").onclick = () => $("save-sheet").close();

// -- its own window ---------------------------------------------------------------------------

shell?.on((what, file) => {
  if (document.querySelector("dialog[open]")) return;
  if (what === "file") openFile(new File([file.bytes], file.name));
  else if (what === "save" && !state?.run) $("save").click();
  else if (what === "film") film(!document.body.classList.contains("filming"));
  else if (!$("tools").hidden) $("views").querySelector(`[data-view="${what}"]`)?.click();
});

// A page that still waits for a person is stopped by this window if nobody comes:
// so the window does not go without a word. One that only writes on may be left alone.
let leaving = false;
if (shell) addEventListener("beforeunload", (e) => {
  const { run, printer } = state ?? {};
  if (leaving || printer?.closed || !run?.sent || run.doing === "stopping" || ["done", "stopped"].includes(run.step) || !run.ahead) return;
  e.preventDefault();
  for (const sheet of document.querySelectorAll("dialog[open]")) sheet.close();
  open("quit-sheet");
});
const quit = () => { leaving = true; close(); };
$("quit-go").onclick = quit;
$("quit-stop").onclick = async () => {
  await send("run/stop");
  const over = setInterval(() => {
    if (state.run && !["done", "stopped"].includes(state.run.step)) return;
    clearInterval(over);
    if (state.run && !state.run.stroke) send("run/leave").then(quit); // nothing is on the paper: nothing to go on with
    else quit();
  }, 200);
};

window.stage = stage; // for looking at it from outside
listen();
