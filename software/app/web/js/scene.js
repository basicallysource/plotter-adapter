// Everything on the screen that is not ink: the desk, the sheet, the machine
// around it, the pen above it, and the handles of a drawing being placed.

const css = getComputedStyle(document.documentElement);
export const color = (name) => css.getPropertyValue(`--${name}`).trim();

/** A color of the stylesheet as three numbers from 0 to 1, for the graphics card. */
export function rgb(value) {
  const c = rgb.canvas ??= new OffscreenCanvas(1, 1).getContext("2d", { willReadFrequently: true });
  c.clearRect(0, 0, 1, 1);
  c.fillStyle = value;
  c.fillRect(0, 0, 1, 1);
  return [...c.getImageData(0, 0, 1, 1).data.slice(0, 3)].map((v) => v / 255);
}

function box(c, x, y, w, h, r = 0) {
  c.beginPath();
  c.roundRect(x, y, w, h, Math.min(r, Math.abs(w) / 2, Math.abs(h) / 2));
}

/** What lies under the ink. `step` is the step of the run whose things are lit. */
export function drawBack(c, width, height, camera, machine, look) {
  c.setTransform(look.dpr, 0, 0, look.dpr, 0, 0);
  c.fillStyle = color("desk");
  c.fillRect(0, 0, width, height);
  const { now } = camera;
  if (now.machine > 0) drawBed(c, camera, machine, look, now.machine);

  const [w, h] = machine.sheet;
  c.save();
  c.transform(...camera.matrix());
  c.save();
  c.shadowColor = `rgba(0, 0, 0, ${0.2 * (1 - now.machine)})`;
  c.shadowBlur = 26 * look.dpr;
  c.shadowOffsetY = 5 * look.dpr;
  c.fillStyle = color("paper");
  c.fillRect(0, 0, w, h);
  c.restore();
  c.beginPath();
  c.rect(0, 0, w, h);
  c.clip();
  if (look.shade) {
    // Where the pen cannot get to: the strips outside its reach, and the clamps.
    const [x0, y0, x1, y1] = look.shade.reach;
    c.beginPath();
    c.rect(0, 0, x0, h);
    c.rect(x1, 0, w - x1, h);
    c.rect(x0, 0, x1 - x0, y0);
    c.rect(x0, y1, x1 - x0, h - y1);
    for (const [a, b, d, e] of look.shade.blocked) c.rect(a, b, d - a, e - b);
    c.fillStyle = color("paper-shade");
    c.fill();
    c.clip();
    c.strokeStyle = color("paper-hatch");
    c.lineWidth = 0.25;
    c.beginPath();
    for (let x = -h; x < w; x += 3) c.moveTo(x, h), c.lineTo(x + h, 0);
    c.stroke();
  }
  c.restore();
}

/** The blanks of a form that is being filled in: a tint, stronger under the pointer. */
export function drawBlanks(c, camera, place, blanks, over) {
  c.save();
  c.transform(...camera.matrix());
  c.transform(...place);
  c.fillStyle = color("accent");
  for (const blank of blanks) {
    blank.boxes.forEach(([x0, y0, x1, y1], i) => {
      c.globalAlpha = over && over.blank === blank && over.box === i ? 0.22 : 0.07;
      c.fillRect(x0, y0, x1 - x0, y1 - y0);
    });
  }
  c.restore();
}

/** Bed mm, x right and y up, on top of the camera's sheet. */
function onBed(c, camera, { lies: [x0, y0, , y1], upright }) {
  c.transform(...camera.matrix());
  if (upright) c.transform(1, 0, 0, -1, -x0, y1);
  else c.transform(0, 1, 1, 0, -y0, -x0);
}

function drawBed(c, camera, machine, look, seen) {
  const { k } = camera.now;
  c.save();
  c.globalAlpha = seen;
  onBed(c, camera, machine);
  c.lineWidth = 1 / k;
  // The plate, then the board that carries the sheet.
  c.fillStyle = color("plate");
  c.strokeStyle = color("plate-edge");
  box(c, 0, 0, 256, 256, 5);
  c.fill();
  c.stroke();
  const [x0, y0, x1, y1] = machine.board;
  c.fillStyle = color("board");
  if (look.lit === "board") [c.strokeStyle, c.lineWidth] = [color("accent"), 2.5 / k];
  box(c, x0, y0, x1 - x0, y1 - y0, 4);
  c.fill();
  c.stroke();
  c.restore();
}

/** What is over the ink. */
export function drawFront(c, width, height, camera, machine, look) {
  c.setTransform(look.dpr, 0, 0, look.dpr, 0, 0);
  c.clearRect(0, 0, width, height);
  const seen = camera.now.machine;
  if (seen > 0) {
    drawClamps(c, camera, machine, look, seen);
    drawHead(c, width, height, camera, machine, look, seen);
  }
  if (look.pen && seen < 1) drawPen(c, camera, look, 1 - seen);
  if (look.handles) drawHandles(c, look.handles);
  if (look.dropping) {
    const [x, y] = camera.toScreen(0, 0), k = camera.now.k;
    c.strokeStyle = color("accent");
    c.lineWidth = 3;
    c.strokeRect(x, y, machine.sheet[0] * k, machine.sheet[1] * k);
  }
}

function drawClamps(c, camera, machine, look, seen) {
  c.save();
  c.globalAlpha = seen;
  onBed(c, camera, machine);
  c.lineWidth = 1 / camera.now.k;
  c.fillStyle = color("board");
  c.strokeStyle = color("plate-edge");
  if (look.lit === "board") [c.strokeStyle, c.lineWidth] = [color("accent"), 2.5 / camera.now.k];
  for (const [x0, y0, x1, y1] of machine.clamps) {
    box(c, x0, y0, x1 - x0, y1 - y0, 2);
    c.fill();
    c.stroke();
  }
  c.restore();
}

function drawHead(c, width, height, camera, machine, look, seen) {
  const { k } = camera.now;
  const [dx, dy] = machine.penFromNozzle;
  const [px, py] = camera.toScreen(look.pen?.x ?? look.at.x, look.pen?.y ?? look.at.y);
  const nx = px - dx * k, ny = py + dy * k; // the nozzle
  c.save();
  c.globalAlpha = seen;
  c.lineWidth = 1;
  c.fillStyle = color("machine");
  c.strokeStyle = color("machine-edge");
  // The beam the head runs on, from post to post, and the head behind the pen.
  const mid = width / 2, post = 14 * k, half = 172 * k, head = 27 * k;
  const part = (x0, y0, x1, y1, r = 3) => {
    if (x1 <= x0) return;
    box(c, x0, y0, x1 - x0, y1 - y0, r);
    c.fill();
    c.stroke();
  };
  part(mid - half - post, ny - 2 * k, mid - half, ny + 28 * k);
  part(mid + half, ny - 2 * k, mid + half + post, ny + 28 * k);
  part(mid - half, ny + 5 * k, nx - head, ny + 21 * k, 0);
  part(nx + head, ny + 5 * k, mid + half, ny + 21 * k, 0);
  part(nx - head, ny - 24 * k, nx + head, ny + 26 * k, 5);
  const lit = look.lit === "holder";
  c.strokeStyle = lit ? color("accent") : color("machine-edge");
  c.lineWidth = lit ? 2.5 : 1;
  const r = 9 * k;
  c.beginPath();
  c.arc(px, py, r, 0, 7);
  c.stroke();
  if (look.pen) {
    const up = Math.min(Math.max(look.pen.up, 0), 1);
    c.fillStyle = look.pen.color;
    c.globalAlpha = seen * (1 - 0.6 * up);
    c.beginPath();
    c.arc(px, py, (3.2 + 1.4 * up) * k, 0, 7);
    c.fill();
  }
  c.restore();
}

const BODY = "#26282d", METAL = "#b4b8c0";
const LONG = 82, THICK = 3.7; // mm, of the pen that is shown

/** The pen lying to the right with its tip at the left edge, and its shadow, made once for each size and color. */
function penPicture(k, ink, dpr) {
  const key = `${k.toFixed(2)} ${ink} ${dpr}`;
  if (penPicture.key === key) return penPicture.made;
  const scale = k * dpr, pad = 8 * k, make = (paint) => {
    const canvas = new OffscreenCanvas(Math.ceil((LONG * k + 2 * pad) * dpr), Math.ceil((2 * THICK * k + 2 * pad) * dpr));
    const c = canvas.getContext("2d");
    c.translate(pad * dpr, canvas.height / 2);
    c.scale(scale, scale);
    paint(c);
    // Its far end thins out, so that it does not hide the page.
    const fade = c.createLinearGradient(0, 0, LONG, 0);
    for (const [at, a] of [[0, 1], [0.45, 1], [0.6, 0.86], [0.75, 0.5], [0.9, 0.13], [1, 0]]) fade.addColorStop(at, `rgba(0,0,0,${a})`);
    c.globalCompositeOperation = "destination-in";
    c.fillStyle = fade;
    c.fillRect(-20, -20, LONG + 40, 40);
    return canvas;
  };
  const outline = (c) => {
    c.beginPath();
    c.moveTo(0, -0.3);
    c.lineTo(2.6, -0.95);
    c.lineTo(3, -1.25);
    c.quadraticCurveTo(10, -2.7, 16, -THICK);
    c.lineTo(LONG, -THICK);
    c.lineTo(LONG, THICK);
    c.lineTo(16, THICK);
    c.quadraticCurveTo(10, 2.7, 3, 1.25);
    c.lineTo(2.6, 0.95);
    c.lineTo(0, 0.3);
    c.closePath();
  };
  const pen = make((c) => {
    outline(c);
    c.clip();
    c.fillStyle = BODY;
    c.fillRect(0, -THICK, LONG, 2 * THICK);
    c.fillStyle = METAL;
    c.fillRect(0, -THICK, 14, 2 * THICK);
    c.fillStyle = ink;
    c.fillRect(-1, -THICK, 1.5, 2 * THICK);
    c.fillRect(17, -THICK, 1.6, 2 * THICK);
    const light = c.createLinearGradient(0, -THICK, 0, THICK);
    for (const [at, v] of [[0, "255,255,255,0.10"], [0.18, "255,255,255,0.42"], [0.34, "255,255,255,0.08"], [0.6, "0,0,0,0"], [1, "0,0,0,0.42"]]) light.addColorStop(at, `rgba(${v})`);
    c.fillStyle = light;
    c.fillRect(0, -THICK, LONG, 2 * THICK);
  });
  const shadow = make((c) => {
    c.filter = `blur(${0.9 * scale}px)`;
    outline(c);
    c.fillStyle = "#000";
    c.fill();
    c.filter = "none";
  });
  Object.assign(penPicture, { key, made: { pen, shadow, pad } });
  return penPicture.made;
}

/** A pen held over the page, its tip where the real one is. Its shadow leaves the tip as it lifts. */
function drawPen(c, camera, look, seen) {
  const { up, color: ink } = look.pen;
  const [x, y] = camera.toScreen(look.pen.x, look.pen.y);
  const k = Math.min(camera.now.k, 5.6);
  const lift = up > 0 ? Math.min(0.8 + up * 1.6, 12) * k : 0;
  const { pen, shadow, pad } = penPicture(k, ink, look.dpr);
  const put = (picture, px, py, angle, alpha) => {
    c.save();
    c.globalAlpha = seen * alpha;
    c.translate(px, py);
    c.rotate(angle);
    c.drawImage(picture, -pad, -picture.height / look.dpr / 2, picture.width / look.dpr, picture.height / look.dpr);
    c.restore();
  };
  put(shadow, x + lift * 0.8, y + lift * 0.1, -0.44, 0.24);
  put(pen, x, y - lift, -0.98, 1);
}

function drawHandles(c, { corners, turn, over }) {
  const accent = color("accent");
  c.strokeStyle = accent;
  c.lineWidth = 1.25;
  c.beginPath();
  corners.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
  c.closePath();
  c.stroke();
  const [a, b] = corners;
  c.beginPath();
  c.moveTo((a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
  c.lineTo(...turn);
  c.stroke();
  const knob = (x, y, lit, round) => {
    c.fillStyle = lit ? accent : "#fff";
    c.beginPath();
    if (round) c.arc(x, y, 5.5, 0, 7);
    else c.rect(x - 4.5, y - 4.5, 9, 9);
    c.fill();
    c.stroke();
  };
  corners.forEach(([x, y], i) => knob(x, y, over === `corner${i}`, false));
  knob(...turn, over === "turn", true);
}
