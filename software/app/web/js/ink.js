// The ink, on the graphics card: each piece is a line with round ends whose
// width is the pen's, so 50,000 strokes are sharp at any zoom and cost nothing
// to draw again. What is written by a given second is worked out there too.

import { SEGMENT } from "./timeline.js";

const VERTEX = `#version 300 es
precision highp float;
in vec2 corner;
in vec2 a;
in vec2 b;
in vec2 when;
uniform mat3 place;   // drawing to sheet, mm
uniform mat3 view;    // sheet to screen, -1 to 1
uniform float half_width;  // mm
uniform float soft;   // half a pixel, mm
uniform float now;
uniform bool unwritten;
out vec2 at;
out float along;
out float age;
out vec2 spot;
void main() {
  vec2 p = (place * vec3(a, 1.0)).xy;
  vec2 q = (place * vec3(b, 1.0)).xy;
  bool begun = when.x <= now;
  if (unwritten ? when.y <= now : !begun) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
  if (!unwritten && when.y > now) q = mix(p, q, (now - when.x) / (when.y - when.x));
  float size = distance(p, q);
  vec2 dir = size > 1e-5 ? (q - p) / size : vec2(1.0, 0.0);
  float out_by = half_width + soft * 2.0;
  at = vec2(corner.x * (size * 0.5 + out_by), corner.y * out_by);
  along = size * 0.5;
  age = now - when.y;
  spot = (p + q) * 0.5 + dir * at.x + vec2(-dir.y, dir.x) * at.y;
  gl_Position = vec4((view * vec3(spot, 1.0)).xy, 0.0, 1.0);
}`;

const FRAGMENT = `#version 300 es
precision highp float;
in vec2 at;
in float along;
in float age;
in vec2 spot;
uniform float half_width;
uniform float soft;
uniform vec3 color;
uniform vec3 warn;
uniform vec4 reach;
uniform vec4 blocked[16];
uniform int blocks;
uniform bool warns;
uniform bool unwritten;
out vec4 result;
bool inside(vec4 box) { return all(greaterThan(spot, box.xy)) && all(lessThan(spot, box.zw)); }
void main() {
  float off = length(vec2(max(abs(at.x) - along, 0.0), at.y)) - half_width;
  float cover = clamp(0.5 - off / (2.0 * soft), 0.0, 1.0);
  if (cover <= 0.0) discard;
  vec3 ink = color;
  if (warns) {
    bool out_of_reach = !inside(reach);
    for (int i = 0; i < blocks; i++) out_of_reach = out_of_reach || inside(blocked[i]);
    if (out_of_reach) ink = warn;
  } else if (!unwritten) {
    ink *= 1.0 - 0.45 * exp(-age / 1.4);  // still wet
  }
  result = vec4(ink * cover, cover);
}`;

export class Ink {
  constructor(canvas) {
    this.canvas = canvas;
    this.gl = canvas.getContext("webgl2", { alpha: true, premultipliedAlpha: true, antialias: false, preserveDrawingBuffer: true });
    const gl = this.gl;
    if (!gl) throw new Error("This browser cannot draw the page");
    this.program = link(gl);
    this.at = new Proxy({}, { get: (seen, name) => (seen[name] ??= gl.getUniformLocation(this.program, name)) });
    this.buffers = new WeakMap();
    this.quad = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  }

  clear() {
    const { gl, canvas } = this;
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
  }

  /** Draw a drawing as it is at one second. `look`: view, place, scale (screen pixels in a mm), pens, colors, machine. */
  draw(drawing, look, now) {
    if (!drawing?.segments) return;
    const { gl, at } = this;
    gl.useProgram(this.program);
    gl.uniformMatrix3fv(at.view, false, look.view);
    gl.uniformMatrix3fv(at.place, false, look.place);
    gl.uniform1f(at.soft, 0.5 / look.scale);
    gl.uniform1f(at.now, now);
    gl.uniform3fv(at.warn, look.warn);
    gl.uniform1i(at.warns, look.reach ? 1 : 0);
    if (look.reach) {
      gl.uniform4fv(at.reach, look.reach);
      gl.uniform1i(at.blocks, Math.min(look.blocked.length, 16));
      if (look.blocked.length) gl.uniform4fv(at["blocked[0]"], look.blocked.slice(0, 16).flat());
    }
    const begun = Number.isFinite(now) ? drawing.begun(now) : drawing.segments;
    if (look.unwritten && begun < drawing.segments + 1) this.runs(drawing, look, true, Math.max(begun - 1, 0), drawing.segments);
    this.runs(drawing, look, false, 0, begun);
  }

  runs(drawing, look, unwritten, first, last) {
    const { gl, at } = this;
    gl.uniform1i(at.unwritten, unwritten ? 1 : 0);
    for (const run of drawing.runs) {
      const from = Math.max(run.from, first), to = Math.min(run.to, last);
      if (from >= to) continue;
      const pen = look.pens[run.pen] ?? look.pens[0];
      gl.uniform1f(at.half_width, Math.max(pen.width / 2, 0.55 / look.scale));
      gl.uniform3fv(at.color, unwritten ? look.unwritten : pen.rgb);
      this.bind(drawing, from);
      gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, to - from);
    }
  }

  bind(drawing, from) {
    const { gl, program } = this;
    let buffer = this.buffers.get(drawing);
    if (!buffer) {
      buffer = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
      gl.bufferData(gl.ARRAY_BUFFER, drawing.ink, gl.STATIC_DRAW);
      this.buffers.set(drawing, buffer);
    }
    const attribute = (name, size, stride, offset, divisor) => {
      const place = gl.getAttribLocation(program, name);
      if (place < 0) return;
      gl.enableVertexAttribArray(place);
      gl.vertexAttribPointer(place, size, gl.FLOAT, false, stride, offset);
      gl.vertexAttribDivisor(place, divisor);
    };
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
    attribute("corner", 2, 0, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    const stride = SEGMENT * 4, start = from * stride;
    attribute("a", 2, stride, start, 1);
    attribute("b", 2, stride, start + 8, 1);
    attribute("when", 2, stride, start + 16, 1);
  }

  forget(drawing) {
    const buffer = drawing && this.buffers.get(drawing);
    if (buffer) this.gl.deleteBuffer(buffer);
  }
}

function link(gl) {
  const program = gl.createProgram();
  for (const [kind, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
    const shader = gl.createShader(kind);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader));
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
  return program;
}
