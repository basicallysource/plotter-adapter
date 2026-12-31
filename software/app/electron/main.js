// The app's own window. It starts the server that does the work, shows it, and
// ends it when it quits. A page on the printer writes on: the file is the
// printer's by then, and the next start finds it again.

import { spawn } from "node:child_process";
import { randomBytes } from "node:crypto";
import { closeSync, mkdirSync, openSync, readFileSync, writeFileSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { basename, dirname, join } from "node:path";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
import { app, BrowserWindow, dialog, Menu, nativeTheme, screen, session } from "electron";

const HERE = dirname(fileURLToPath(import.meta.url));
const PYTHON = process.env.PLOTTER_SLICER_PYTHON || "/opt/homebrew/opt/python@3.11/libexec/bin/python";
const APP = app.isPackaged ? join(process.resourcesPath, "plotter-adapter", "software", "app") : dirname(HERE);
const FOLDER = process.env.PLOTTER_SLICER_FOLDER || join(app.getPath("appData"), "Plotter Slicer");
const HIDDEN = !!process.env.PLOTTER_SLICER_HIDDEN; // for tests: drawn, but never on the screen
const BEHIND = process.argv.includes("--behind"); // an update opens it again: not in front of what the person is doing now
const LOG = join(FOLDER, "app.log");
const PLACE = join(FOLDER, "window.json");
const KINDS = ["pdf", "svg", "txt", "md"];

let win = null;
let server = null;
let origin = ""; // the one address the window may show
let waiting = null; // a file dropped on the icon before the window was there
let quitting = false;

mkdirSync(FOLDER, { recursive: true, mode: 0o700 });
app.setPath("userData", join(FOLDER, "window"));
app.setName("Plotter Slicer");
// Nothing here is worth a place in the keychain, and asking for one shows a question.
app.commandLine.appendSwitch("use-mock-keychain");
if (HIDDEN) app.dock?.hide();

if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on("second-instance", forward);
  app.on("activate", forward);
  app.on("open-file", (e, path) => { e.preventDefault(); openPath(path); });
  app.on("window-all-closed", () => app.quit());
  app.on("before-quit", () => (quitting = true));
  app.on("will-quit", () => server?.stdin.end());
  app.whenReady().then(() => { menu(); window(); start(); });
}

function forward() {
  if (!win || HIDDEN) return;
  if (win.isMinimized()) win.restore();
  win.show();
  win.focus();
}

// -- the server ------------------------------------------------------------------

async function start() {
  const key = randomBytes(24).toString("hex"), began = Date.now();
  const log = openSync(LOG, "w", 0o600);
  const child = server = spawn(PYTHON, [APP, "--window", "--folder", FOLDER], {
    cwd: FOLDER, stdio: ["pipe", "pipe", log], env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1" },
  });
  closeSync(log);
  child.stdin.on("error", () => {});
  child.stdin.write(`${key}\n`);
  const said = await new Promise((resolve) => {
    child.on("error", (error) => resolve({ error: error.code }));
    child.on("exit", () => resolve({ error: "ended" }));
    createInterface({ input: child.stdout }).once("line", (line) => {
      try { resolve(JSON.parse(line)); } catch { resolve({ error: line }); }
    });
    setTimeout(() => resolve({ error: "silent" }), 60000);
  });
  if (!said.port) {
    child.kill();
    return trouble(said);
  }
  child.on("exit", () => {
    // It should never end by itself. If it does, a new one takes up the page where it is.
    if (!quitting && server === child && Date.now() - began > 10000) start();
  });
  origin = `http://127.0.0.1:${said.port}`;
  await view().cookies.set({ url: origin, name: "key", value: key, httpOnly: true, sameSite: "strict" });
  await win?.loadURL(origin).catch(() => {});
}

/** What is wrong, in a plain window, instead of an empty one. */
function trouble({ error, missing }) {
  if (!win) return;
  const [title, text, line] = missing
    ? ["A package is missing", "Paste this into Terminal, then try again.", `${PYTHON} -m pip install ${missing.join(" ")}`]
    : error === "ENOENT"
      ? ["Python is missing", "Plotter Slicer needs Python 3.11. With Homebrew, paste this into Terminal, then try again.", "brew install python@3.11"]
      : ["The app didn’t start", "What it said last:", lastWords()];
  origin = "";
  win.loadFile(join(HERE, "trouble.html"), { query: { title, text, line } });
}

function lastWords() {
  try {
    return readFileSync(LOG, "utf8").trim().split("\n").at(-1) || "Nothing";
  } catch {
    return "Nothing";
  }
}

// -- the window ---------------------------------------------------------------------

/** Kept in memory only: nothing of a page stays behind in a browser's folder. */
const view = () => session.fromPartition("pen");

function window() {
  view().setPermissionRequestHandler((_contents, _what, answer) => answer(false));
  if (HIDDEN) view().on("will-download", (_event, item) => item.setSavePath(join(FOLDER, item.getFilename())));
  win = new BrowserWindow({
    width: 1280, height: 840, ...place(), minWidth: 860, minHeight: 640,
    show: false, title: "Plotter Slicer",
    titleBarStyle: "hidden", trafficLightPosition: { x: 16, y: 16 },
    backgroundColor: nativeTheme.shouldUseDarkColors ? "#17181a" : "#e6e7ea",
    webPreferences: {
      preload: join(HERE, "preload.cjs"), session: view(), contextIsolation: true, sandbox: true, nodeIntegration: false,
      spellcheck: false, offscreen: HIDDEN,
    },
  });
  const { webContents } = win;
  webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  webContents.on("will-navigate", (e) => {
    if (e.url === "retry:") start();
    if (!origin || new URL(e.url).origin !== origin) e.preventDefault();
  });
  webContents.on("did-finish-load", () => {
    if (waiting && origin) openPath(waiting);
  });
  win.once("ready-to-show", () => !HIDDEN && (BEHIND ? win.showInactive() : win.show()));
  for (const change of ["resize", "move"]) win.on(change, keepPlace);
  win.on("closed", () => (win = null));
}

function place() {
  try {
    const kept = JSON.parse(readFileSync(PLACE, "utf8")), { workArea: a } = screen.getDisplayMatching(kept);
    const seen = kept.x < a.x + a.width - 80 && kept.x + kept.width > a.x + 80 && kept.y >= a.y && kept.y < a.y + a.height - 80;
    return seen ? kept : { width: kept.width, height: kept.height };
  } catch {
    return {};
  }
}

function keepPlace() {
  clearTimeout(keepPlace.timer);
  keepPlace.timer = setTimeout(() => {
    if (win && !win.isFullScreen()) writeFileSync(PLACE, JSON.stringify(win.getNormalBounds()));
  }, 300);
}

// -- the menu, and files from outside --------------------------------------------------

const tell = (...words) => win?.webContents.send("do", ...words);

async function openPath(path) {
  if (!win || !origin || win.webContents.isLoading()) return void (waiting = path);
  waiting = null;
  const bytes = await readFile(path).catch(() => null);
  if (bytes) tell("file", { name: basename(path), bytes });
  forward();
}

async function choose() {
  const { filePaths: [path] } = await dialog.showOpenDialog(win, { properties: ["openFile"], filters: [{ name: "Pages", extensions: KINDS }] });
  if (path) openPath(path);
}

function menu() {
  const see = (label, what, accelerator) => ({ label, accelerator, click: () => tell(what) });
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    { label: "Plotter Slicer", submenu: [
      { role: "about" }, { type: "separator" }, { role: "hide" }, { role: "hideOthers" }, { role: "unhide" }, { type: "separator" }, { role: "quit" }] },
    { label: "File", submenu: [
      { label: "Open…", accelerator: "Command+O", click: choose }, see("Save File…", "save", "Command+S"), { type: "separator" }, { role: "close" }] },
    { label: "Edit", submenu: [
      { role: "undo" }, { role: "redo" }, { type: "separator" }, { role: "cut" }, { role: "copy" }, { role: "paste" }, { role: "selectAll" }] },
    { label: "View", submenu: [
      see("Page", "page", "Command+1"), see("Close Up", "close", "Command+2"), see("Printer", "printer", "Command+3"), { type: "separator" },
      see("Full View", "film", "Shift+Command+F"), { role: "togglefullscreen" },
      ...(app.isPackaged ? [] : [{ role: "toggleDevTools" }])] },
    { role: "windowMenu" },
  ]));
}
