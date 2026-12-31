// Builds Plotter Slicer.app into dist/, whole: the app, the engine and params.json
// go in as copies, so it does not need this folder afterwards.
//
//   node build.mjs             builds it
//   node build.mjs --install   and puts it into /Applications, in place of the old one
//
// The person's own things (printers, pens, the page under way) are in
// ~/Library/Application Support/Plotter Slicer. Nothing here touches them.

import { execFileSync } from "node:child_process";
import { cpSync, existsSync, mkdirSync, readFileSync, renameSync, rmSync } from "node:fs";
import { homedir } from "node:os";
import { basename, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { packager } from "@electron/packager";

const HERE = dirname(fileURLToPath(import.meta.url)), REPO = join(HERE, "..", "..", ".."), DIST = join(HERE, "dist");
const PYTHON = "/opt/homebrew/opt/python@3.11/libexec/bin/python";
const NAME = "Plotter Slicer", INSTALLED = `/Applications/${NAME}.app`;
const UNDER_WAY = join(homedir(), "Library", "Application Support", NAME, "run.json");
const IN_THE_WINDOW = ["package.json", "main.js", "preload.cjs", "trouble.html"];

const run = (command, ...args) => execFileSync(command, args, { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });

function stage() {
  const to = join(DIST, "stage", "plotter-adapter");
  rmSync(join(DIST, "stage"), { recursive: true, force: true });
  const copy = (...path) => cpSync(join(REPO, ...path), join(to, ...path), { recursive: true, filter: (from) => basename(from) !== "__pycache__" });
  copy("printers", "bambu-lab-a1", "params.json");
  copy("software", "a1pen");
  for (const part of ["__main__.py", "penapp", "web"]) copy("software", "app", part);
  // Made ready here, because the finished app may not change itself.
  run(PYTHON, "-m", "compileall", "-q", "--invalidation-mode", "unchecked-hash", to);
  return to;
}

function icon() {
  const set = join(DIST, "icon.iconset"), made = join(DIST, "icon.icns");
  mkdirSync(set, { recursive: true });
  run(PYTHON, "-c", `
import sys, pymupdf
svg, folder = sys.argv[1:]
page = pymupdf.open(svg)[0]
for side in (16, 32, 128, 256, 512):
    for double in (1, 2):
        k = side * double / page.rect.width
        page.get_pixmap(matrix=pymupdf.Matrix(k, k), alpha=True).save(f"{folder}/icon_{side}x{side}{'@2x' if double == 2 else ''}.png")
`, join(HERE, "icon.svg"), set);
  run("iconutil", "-c", "icns", "-o", made, set);
  return made;
}

async function build() {
  const [folder] = await packager({
    dir: HERE, out: DIST, overwrite: true, quiet: true, prune: false,
    name: NAME, appBundleId: "app.plotter-slicer", appVersion: JSON.parse(readFileSync(join(HERE, "package.json"))).version,
    appCategoryType: "public.app-category.graphics-design", icon: icon(), extraResource: stage(), asar: true,
    ignore: (path) => path !== "" && !IN_THE_WINDOW.includes(path.slice(1)),
    extendInfo: {
      NSLocalNetworkUsageDescription: "The printer is on your network. Plotter Slicer sends the page to it.",
      CFBundleDocumentTypes: [{
        CFBundleTypeName: "Page", CFBundleTypeRole: "Viewer", LSHandlerRank: "Alternate",
        LSItemContentTypes: ["com.adobe.pdf", "public.svg-image", "public.plain-text", "net.daringfireball.markdown"],
      }],
    },
  });
  const app = join(folder, `${NAME}.app`);
  // Electron's own list of what it may ask for. This app asks for none of it.
  for (const what of ["AudioCapture", "BluetoothAlways", "BluetoothPeripheral", "Camera", "Microphone"]) {
    run("plutil", "-remove", `NS${what}UsageDescription`, join(app, "Contents", "Info.plist"));
  }
  run("codesign", "--force", "--deep", "--sign", "-", app); // signed for this Mac only: no account, no key
  run("codesign", "--verify", "--deep", "--strict", app);
  return app;
}

const running = () => {
  try {
    return run("pgrep", "-f", `^${INSTALLED}/Contents/MacOS/${NAME}`).trim().split("\n").map(Number);
  } catch {
    return [];
  }
};

async function install(app) {
  if (existsSync(UNDER_WAY)) throw new Error("A page is being written. Install again when it is done and its last button is pressed.");
  const [old] = running();
  if (old) process.kill(old, "SIGTERM");
  for (let i = 0; running().length; i++) {
    if (i > 50) throw new Error("The app is open and does not quit. Quit it and install again.");
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  const next = join("/Applications", `.${NAME}.new.app`), before = join(DIST, "before.app");
  rmSync(next, { recursive: true, force: true });
  rmSync(before, { recursive: true, force: true });
  run("ditto", app, next);
  if (existsSync(INSTALLED)) renameSync(INSTALLED, before);
  renameSync(next, INSTALLED);
  rmSync(before, { recursive: true, force: true });
  if (old) run("open", "-g", INSTALLED, "--args", "--behind");
  return INSTALLED;
}

try {
  let app = await build();
  if (process.argv.includes("--install")) app = await install(app);
  console.log(app);
} catch (error) {
  console.error(error.message, error.stderr ?? "");
  process.exit(1);
}
