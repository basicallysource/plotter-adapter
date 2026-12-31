// The column on the right: the words and the buttons. Every place in it is fixed
// in the page, so nothing moves when a number or a word arrives.

export const $ = (id) => document.getElementById(id);

const STEPS = { pens: "Pens in adapters", board: "Board on", empty: "Pen out", sheet: "New sheet in", clear: "Hands clear", pen: "Pen in", dot: "Test line", swap: "Next pen", writing: "Write" };

export const minutes = (seconds) => {
  const m = Math.max(Math.round(seconds / 60), 1);
  return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60} min`;
};
export const clock = (seconds) => {
  const s = Math.max(Math.ceil(seconds), 0), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, two = (n) => String(n).padStart(2, "0");
  return h ? `${h}:${two(m)}:${two(s % 60)}` : `${m}:${two(s % 60)}`;
};
const hour = (date) => date.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });

export function setText(id, text) {
  const e = $(id);
  if (e.textContent !== text) e.textContent = text;
}
export function check(group, name, value) {
  for (const b of $(group).querySelectorAll(`[data-${name}]`)) b.setAttribute("aria-checked", String(b.dataset[name] === String(value)));
}

export function make(tag, { dataset, style, ...props } = {}, ...children) {
  const e = Object.assign(document.createElement(tag), props);
  Object.assign(e.dataset, dataset);
  if (style) e.style.cssText = style;
  e.append(...children);
  return e;
}

/** A stroke of a pen as it writes: its color and its width, true to size at 4 pixels a mm. */
export function sample(pen) {
  const box = document.createElement("i");
  box.className = "sample";
  box.innerHTML = `<svg width="56" height="20" viewBox="0 0 56 20"><path d="M8 13c4-9 8-9 7-2s4 4 7-1 6-4 6 0 4 3 7-1 6-3 13 0" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  const line = box.querySelector("path");
  line.setAttribute("stroke", pen.color);
  line.setAttribute("stroke-width", Math.max(pen.width * 4, 1.2));
  return box;
}

/** The adapter a pen sits in, by its thickness: [name, from, to]. */
export const adapterOf = (machine, pen) => machine.adapters.find(([, a, b]) => pen.barrel >= a && pen.barrel <= b) ?? machine.adapters.at(-1);

export const tested = (pen) => pen.tested ? `Tested ${new Date(`${pen.tested}T12:00`).toLocaleDateString("en-US", { month: "short", day: "numeric" })}` : "Guessed";

const NOTES = { lines: "Lines too fine", letters: "Letters too small" };
/** What a pen will not do well on this page: a few words, and all of it for the pointer. */
function noteOf(page, id) {
  const notes = page.notes.filter((n) => n.pen === id);
  return notes.length ? make("small", { className: "bad", textContent: NOTES[notes[0].kind], title: notes.map((n) => n.text).join("\n") }) : null;
}

/** The pens to choose from; a page with several colors shows each with the pen that draws it, in their order. */
export function drawPens(machine, page, choose) {
  const list = $("pens"), chosen = page.pens.length ? page.pens : [drawPens.first ?? machine.pens[0].id];
  const key = JSON.stringify([chosen, page.colors, page.notes, page.penTest, machine.pens]);
  if (list.dataset.key === key) return;
  list.dataset.key = key;
  const byId = (id) => machine.pens.find((p) => p.id === id) ?? machine.pens[0];
  if (page.pens.length > 1 || page.penTest) {
    list.replaceChildren(...page.pens.map((id, i) => {
      const pen = byId(id), select = make("select", { disabled: page.penTest, ariaLabel: `Pen for color ${i + 1}` }, ...machine.pens.map((p) => new Option(p.name, p.id, false, p.id === id)));
      select.addEventListener("change", () => choose(page.pens.map((old, n) => (n === i ? select.value : old))));
      return make("div", { className: "color" }, make("b", { textContent: i + 1, style: `--ink: ${page.colors[i]}` }), sample(pen), select,
        noteOf(page, id) ?? make("small", { textContent: `${adapterOf(machine, pen)[0]} adapter` }));
    }));
    return;
  }
  list.replaceChildren(...machine.pens.map((pen) => {
    const on = pen.id === chosen[0];
    return make("button", { className: "pen", role: "radio", ariaChecked: String(on), onclick: () => { drawPens.first = pen.id; choose([pen.id]); } },
      sample(pen), make("span", { textContent: pen.name }), ...(on ? [noteOf(page, pen.id)].filter(Boolean) : []), make("span", { className: "tick", textContent: "✓" }));
  }));
}

export function drawSetup(state) {
  const { page } = state, has = page.strokes > 0;
  setText("name", has ? page.name : "New page");
  $("replace").hidden = $("remove").hidden = !has;
  setText("pens-title", page.pens.length > 1 ? "Pens" : "Pen");
  $("letter").hidden = page.kind !== "text" && !drawSetup.writing;
  $("place").hidden = page.kind === "test"; // moved or scaled, it would measure nothing
  $("sheet-line").hidden = page.sheets < 2;
  setText("sheet-out", `${(page.options.page ?? 0) + 1} of ${page.sheets}`);
  $("sheet-back").disabled = !page.options.page;
  $("sheet-on").disabled = (page.options.page ?? 0) + 1 >= page.sheets;
  for (const id of ["size", "turn-left", "turn-right", "fit", "reset"]) $(id).disabled = !has;
  check("speeds", "speed", page.speed);
  $("rehearsal").checked = page.rehearsal;
  if (page.seconds !== null) {
    const waits = page.waits.reduce((sum, [, seconds]) => sum + seconds, 0), swaps = page.waits.filter(([kind]) => kind === "swap pen").length;
    const all = Math.max(Math.round((page.seconds + waits) / 60), 2), writing = Math.min(Math.max(Math.round(page.seconds / 60), 1), all - 1);
    setText("time", minutes(all * 60));
    setText("swaps", swaps ? `${swaps} ${swaps > 1 ? "swaps" : "swap"}` : "");
    const film = page.forFilm ? Math.max(Math.round(page.forFilm / 60), 1) : 0;
    drawSetup.times = film && writing > film ? `${writing - film} min of writing, ${all - writing} for the ${swaps ? "pens" : "pen"}, ${film} for the film`
      : `${minutes(writing * 60)} of writing, ${minutes((all - writing) * 60)} for the ${swaps ? "pens" : "pen"}`;
    drawSetup.of = page.name;
  } else if (!has || page.problem || page.name !== drawSetup.of) {
    setText("time", "–");
    setText("swaps", "");
    drawSetup.times = "";
  }
  setText("setup-note", page.problem || (page.startAt ? "Goes on where it stopped" : drawSetup.times ?? ""));
  $("setup-note").classList.toggle("bad", !!page.problem);
  $("begin").disabled = $("save").disabled = $("next").disabled = !has || page.planning || !!page.problem || !!state.printer.closed;
  $("next").hidden = !state.goesOn;
  $("begin").classList.toggle("primary", !state.goesOn);
}

export function drawLayout(layout) {
  if (document.activeElement !== $("size") || !$("size").matches(":active")) $("size").value = Math.log2(layout.scale);
  setText("size-out", `${Math.round(layout.scale * 100)}%`);
  setText("turn-out", `${Math.round(layout.turn) % 360}°`);
}

export function drawPrinter({ printer }) {
  const [words, kind] = printer.closed ? ["The app isn’t running", "bad"]
    : printer.online ? [{ RUNNING: "Running", PREPARE: "Running", PAUSE: "Waiting" }[printer.state] ?? "Ready", "good"]
      : [{ code: "Wrong access code", full: "Takes no connection", unreachable: "Can’t reach it" }[printer.trouble] ?? "No link", "bad"];
  setText("printer-name", printer.closed ? "" : printer.name);
  setText("printer-state", words);
  $("printer-dot").className = `dot ${kind}`;
  $("options").hidden = !!printer.closed;
  check("paces", "pace", printer.pace);
}

/** The sheet with every printer; `picked` is the one looked at, which may not be the chosen one yet. */
export function drawPrinters({ printer, run, lapse }, picked, pick, asksForNetwork, tried) {
  const all = [{ serial: "", name: "Practice printer", coded: true }, ...printer.all], p = all.find((x) => x.serial === picked) ?? all[0];
  const key = JSON.stringify([all, picked, printer.serial, !!run]);
  if ($("printers").dataset.key !== key) {
    $("printers").dataset.key = key;
    $("printers").replaceChildren(...all.map((x) => {
      const row = document.createElement("button");
      row.className = "pen";
      row.type = "button";
      row.disabled = !!run && x.serial !== printer.serial;
      row.setAttribute("role", "radio");
      row.setAttribute("aria-checked", String(x.serial === picked));
      row.append(Object.assign(document.createElement("span"), { textContent: x.name }), Object.assign(document.createElement("span"), { className: "tick", textContent: "✓" }));
      row.addEventListener("click", () => pick(x.serial));
      return row;
    }));
  }
  const chosen = p.serial === printer.serial, linked = chosen && printer.online;
  $("about-practice").hidden = p.serial !== "";
  $("about-printer").hidden = p.serial === "";
  for (const b of $("about-practice").querySelectorAll("button")) b.disabled = !chosen;
  check("mounts", "mount", printer.mounts[p.serial]);
  for (const b of $("mounts").children) b.disabled = !!run;
  $("filming").checked = lapse.on;
  $("filming").disabled = !!run;
  $("films").style.visibility = lapse.films ? "visible" : "hidden";
  $("code").placeholder = p.coded ? "Saved" : "8 characters";
  for (const id of ["host", "code"]) $(id).disabled = !!run && !chosen;
  // While macOS has its question up, every try fails at once: that is no trouble yet.
  const asked = asksForNetwork && chosen && !linked && printer.trouble === "unreachable" && tried < 12;
  const wrong = chosen && !linked && !asked ? printer.trouble : "";
  setText("about-text", linked ? "Linked."
    : wrong === "code" ? "Wrong access code. It is on the printer’s own screen: Settings, LAN Only."
      : wrong === "full" ? "It is there but takes no connection. Too many may be open: close Bambu Studio, or use Save file."
        : wrong === "unreachable" ? `Can’t reach it. Is it on, and on this Wi-Fi?${asksForNetwork ? " If you pressed Don’t Allow: System Settings, Privacy & Security, Local Network, turn on Plotter Slicer." : ""}`
          : !p.coded && !$("code").value ? "The access code is on the printer’s own screen: Settings, LAN Only. It is asked once."
            : asked ? "If macOS asks about “devices on local networks”, press Allow, the button on the right. It links by itself then."
              : chosen ? "Connecting…"
                : asksForNetwork ? "macOS may ask to “find devices on local networks”. Press Allow, the button on the right: the printer is one of them." : "");
  $("about-text").classList.toggle("bad", !!wrong);
  const changed = chosen && p.serial !== "" && ($("host").value !== p.host || $("code").value !== "");
  $("connect").style.visibility = (run && !chosen) || (chosen && !wrong && !changed) ? "hidden" : "visible";
  $("connect").disabled = p.serial !== "" && !p.coded && !$("code").value;
  setText("connect", p.serial === "" ? "Practice" : chosen ? "Try again" : "Connect");
}

/** What happens when the file is started from a card, with its own times. */
export function drawSave({ page }) {
  const asks = { "load pen": (s) => `It comes to the front. ${clock(s)} to slot the pen in.`, "check dot": (s) => `A test line, then ${clock(s)} to look at it.` };
  const swaps = page.waits.filter(([kind]) => kind === "swap pen");
  const steps = [
    ...(swaps.length ? ["Each pen in an adapter of its own."] : []),
    "Board on, pen out, then start it on the printer’s screen, with bed leveling, flow calibration and timelapse off.",
    ...page.waits.slice(0, 3).filter(([kind]) => asks[kind]).map(([kind, seconds]) => asks[kind](seconds)),
    ...(swaps.length ? [`It comes to the front again for each other pen: ${clock(swaps[0][1])} to swap it, then its own test line.`] : []),
  ];
  $("save-steps").replaceChildren(...steps.map((words) => Object.assign(document.createElement("li"), { textContent: words })));
}

/** What the foot of the panel says at each step: title, words, the big number, the two buttons. */
function words(run, pens, page) {
  const many = pens.length > 1, pen = pens[run.pen ?? 0]?.name ?? "pen";
  const left = run.countdown === null ? "" : clock(run.countdown);
  if (run.doing === "stopping") {
    return run.linked ? ["Stopping", "Pen up first."] : ["Stopping", "No link. Press Stop on the printer’s own screen.", "", "", "Let it go"];
  }
  if (run.doing === "sending") return ["Sending the page", run.homed ? "Hands clear: it moves as soon as it has it." : ""];
  if (run.doing === "homing") return ["Homing", "Hands away. It finds its place and comes to the front.", "", "", "Stop"];
  if (run.doing === "to the corner") return ["Test line", "Hands away. It draws a small zigzag near the edge.", "", "", "Stop"];
  if (run.doing === "going on") return ["Hands away", "It goes on by itself.", left, "", "Stop"];
  if (run.paused === "fault") return ["The printer paused", "See its own screen, then go on.", clock(run.left), "Go on", "Stop"];
  if (run.paused || run.doing === "resuming") return ["Paused", "", clock(run.left), "Go on", "Stop"];
  switch (run.step) {
    case "pens": return ["Pens in their adapters", `Each pen in an adapter of its own, before the start: a swap has only ${clock(page.waits.find(([kind]) => kind === "swap pen")?.[1] ?? 120)}.`, "", "All are in", "Cancel"];
    case "board": return ["Put the board on", "Clamp the sheet in the board, then drop it on the printer.", "", "Board is on", "Cancel"];
    case "empty": return ["Take the pen out", "The nozzle presses on the plate to find its height. A pen would hit first.", "", "Holder is empty", "Cancel"];
    case "sheet": return ["New sheet in", `${pen} in the holder, a new sheet in the board. Do not push the head or the bed.`, "", "Both are in", "Cancel"];
    case "clear": return ["Hands clear", "It writes without homing first. Only if nobody pushed the head or the bed since the last page.", "", "Nobody did, write", "Not sure"];
    case "pen": return ["Slot the pen in", many ? "" : `${pen}, tip down, until it stops.`, left, "Pen is in", "Stop"];
    case "swap": return ["Swap the pen", "", left, "Pen is in", "Stop"];
    case "dot": return ["Is the line solid?", `The ${run.out === null ? "small" : "newest"} zigzag near the edge of the sheet.`, left, "Yes, write", "No"];
    case "done": {
      const text = run.stillThere ? "Take the pen out and cap it, or leave it in for another page and do not push the head or the bed." : "Take the pen out and cap it, then lift the board off.";
      return page.penTest ? ["Written", `${text} Then look at the sheet.`, "", "Read the page", "Later"] : ["Written", text, "", "Done", ""];
    }
    case "stopped": return ["Stopped", run.why, "", run.stroke ? "Go on from here" : "Start over", "Back to the page"];
    default: return ["Writing", "", clock(run.left), "", ""];
  }
}

/** The film of the page, once it is written or stopped: being made, there, or why there is none. */
function drawLapse({ run, lapse }) {
  const over = ["done", "stopped"].includes(run.step), making = over && ["taking", "making"].includes(lapse.state), film = over ? lapse.film : "";
  const words = making ? "Making the time-lapse…" : film ? lapse.words || "Time-lapse" : over ? lapse.words : "";
  $("lapse").hidden = !words;
  $("steps").hidden = !!words;
  $("lapse-film").hidden = !making && !film;
  $("lapse-show").style.visibility = film ? "visible" : "hidden";
  setText("lapse-words", words ?? "");
  if ($("lapse-film").dataset.film !== (film ?? "")) {
    $("lapse-film").dataset.film = film ?? "";
    if (film) $("lapse-film").src = `/api/film?${encodeURIComponent(film)}`;
    else $("lapse-film").removeAttribute("src");
  }
}

export function drawRun(state, pens, machine) {
  drawLapse(state);
  const { run, page } = state, many = pens.length > 1;
  setText("run-name", page.name);
  // One pen has its steps; several stand in the list themselves, each from its swap to its last line.
  const { before } = run, list = [...before, ...(many ? pens : run.homed ? ["writing"] : ["pen", "dot", "writing"])], last = list.length - 1;
  const at = run.step === "done" ? list.length
    : !run.sent ? Math.max(before.indexOf(run.step), 0)
      : many ? before.length + (run.pen ?? 0)
        : run.step === "stopped" && run.stroke ? last : Math.min(before.length + run.passed, last);
  const key = JSON.stringify([at, pens.map((p) => p.id)]);
  if ($("steps").dataset.key !== key) {
    $("steps").dataset.key = key;
    $("steps").replaceChildren(...list.map((step, i) => make("li", { className: i < at ? "done" : i === at ? "now" : "" }, make("i", { textContent: i < at ? "✓" : i + 1 }),
      ...(step.id ? [sample(step), make("span", { textContent: step.name }), make("small", { textContent: adapterOf(machine, step)[0] })] : [STEPS[step]]))));
    $("steps").children[Math.min(at, last)].scrollIntoView({ block: "nearest" });
  }

  // Which pen comes out and which goes in, with their colors.
  const hands = many && !run.paused && (!run.doing || run.doing === "going on") ? { pen: [["In", run.pen]], swap: [["Out", run.out], ["In", run.pen]] }[run.step] ?? [] : [];
  const held = JSON.stringify(hands);
  if ($("now-pens").dataset.key !== held) {
    $("now-pens").dataset.key = held;
    $("now-pens").replaceChildren(...hands.filter(([, n]) => pens[n]).map(([way, n]) => make("div", {}, make("span", { textContent: way }), sample(pens[n]), make("b", { textContent: pens[n].name }))));
  }

  const [title, text = "", big = "", first = "", second = ""] = words(run, pens, page);
  setText("now-title", title);
  setText("now-text", text);
  setText("now-big", big);
  const writing = ["writing", "stopped", "swap"].includes(run.step) || (run.passed >= 2 && !run.doing);
  $("bar").style.visibility = writing ? "visible" : "hidden";
  const slider = run.step === "stopped" && run.stroke > 0;
  $("written").hidden = !slider;
  $("bar").style.visibility = writing && !slider ? "visible" : "hidden";

  const moving = run.step === "writing" && !run.paused && !run.doing, refusal = !run.sent && run.step === before.at(-1) ? run.refusal : "";
  const note = run.trouble || refusal || (run.fault && `Code ${run.fault}`)
    || (!run.linked && run.sent && run.step !== "done" ? "No link. Estimated by the clock" : "")
    || (moving ? `Done at ${hour(new Date(Date.now() + (run.left * 1000) / state.printer.pace))}` : "")
    || (slider ? "Written up to here" : "");
  setText("run-note", note);
  $("run-note").classList.toggle("bad", !!(run.trouble || refusal || run.fault || (!run.linked && run.sent && run.step !== "done")));

  const a = $("first"), b = $("second"), closed = !!state.printer.closed;
  setText("first", moving ? "Pause" : first);
  setText("second", moving ? "Stop" : second);
  a.classList.toggle("primary", !moving);
  a.style.visibility = a.textContent ? "visible" : "hidden";
  b.style.visibility = b.textContent ? "visible" : "hidden";
  b.disabled = closed;
  a.disabled = closed || !!run.doing || !!refusal || (!run.linked && run.sent && !["done", "stopped"].includes(run.step));
}
