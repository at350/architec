"use client";

import { useEffect, useRef, type RefObject } from "react";

/** The tower that the camera moves to, as a part of the picture. */
const TOWER = { x: 0.502, y: 0.52 };
/** The hot exhausts on the roof: center, top, and width, as parts of the picture. */
const EXHAUSTS = {
  wide: [0.459, 0.315, 0.0057, 0.4731, 0.329, 0.0055, 0.4872, 0.344, 0.0056],
  phone: [0.4139, 0.3891, 0.0111, 0.4431, 0.4, 0.0111, 0.473, 0.4102, 0.0117],
};
const PHONE = "(max-aspect-ratio: 4/5)";
const SCAN_SECONDS = 4.2;

const VERTEX = `#version 300 es
void main() {
  vec2 corner = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
  gl_Position = vec4(corner * 2.0 - 1.0, 0.0, 1.0);
}`;

// data.r is the temperature, data.g is 1 on buildings and 0 in the sky, data.b is 1 near the camera.
const FRAGMENT = `#version 300 es
precision highp float;
uniform sampler2D uPhoto, uData, uText;
uniform vec2 uSize, uCenter, uSpan, uPointer, uLens;
uniform vec3 uExhausts[3];
uniform float uShape;
uniform float uTime, uScan, uThermal, uLensOn, uTextShow;
out vec4 result;

float hash(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * .1031);
  q += dot(q, q.yzx + 33.33);
  return fract((q.x + q.y) * q.z);
}
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * f * (f * (f * 6. - 15.) + 10.);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
float cloud(vec2 p) { return noise(p) * .55 + noise(p * 2.1 + 7.) * .3 + noise(p * 4.3 + 19.) * .15; }

// The "iron" colors of a thermal camera, from cold to hot.
vec3 iron(float t) {
  vec3 c = mix(vec3(.014, .018, .066), vec3(.086, .04, .25), smoothstep(0., .13, t));
  c = mix(c, vec3(.38, .047, .46), smoothstep(.12, .28, t));
  c = mix(c, vec3(.71, .11, .36), smoothstep(.27, .43, t));
  c = mix(c, vec3(.95, .33, .13), smoothstep(.42, .58, t));
  c = mix(c, vec3(1., .64, .12), smoothstep(.57, .74, t));
  c = mix(c, vec3(1., .88, .47), smoothstep(.73, .89, t));
  return mix(c, vec3(1., .99, .94), smoothstep(.88, 1., t));
}

// Air from a hot exhaust goes up, becomes wider and cooler, and moves with the wind.
float plume(vec2 uv, vec3 exhaust, float seed) {
  vec2 p = vec2(uv.x - exhaust.x, (exhaust.y - uv.y) / uShape) / exhaust.z;
  float up = p.y / 26.;
  if (up < 0. || up > 1.) return 0.;
  float sway = (noise(vec2(p.y * .11 - uTime * .55, seed)) - .5) * 9. * up;
  float side = (p.x - sway - up * up * 8.) / (.5 + up * 4.2);
  float curl = cloud(vec2(p.x * .3 + seed, p.y * .2 - uTime * 1.1));
  float body = exp(-side * side) * smoothstep(up * .55 - .1, up * .45 + .5, curl);
  return body * pow(1. - up, 1.4);
}

void main() {
  vec2 screen = vec2(gl_FragCoord.x, uSize.y - gl_FragCoord.y) / uSize;
  float aspect = uSize.x / uSize.y;
  vec2 base = uCenter + (screen - .5) * uSpan;
  float near = textureLod(uData, base, 3.).b;
  vec2 uv = base + uPointer * uSpan * (.003 + .016 * near);

  vec3 photo = texture(uPhoto, uv).rgb;
  vec4 data = texture(uData, uv);
  float front = smoothstep(.5, .85, data.g);

  float air = 0.;
  for (int i = 0; i < 3; i++) air += plume(uv, uExhausts[i], float(i) * 11. + 3.);
  air = min(air, 1.) * (1. - front);

  // A thermal camera has fewer pixels and a little noise.
  float heat = clamp((data.r - .04) / .8, 0., 1.);
  // The scan goes from left to right. Cold parts go back to normal at once, and hot parts stay longer.
  float edge = uScan * 2.15 - .06;
  float behind = edge - screen.x;
  float seen = smoothstep(0., .014, behind);

  // The camera needs a moment to adjust, so the picture is too hot directly behind the scan.
  float level = clamp(heat * (1. + .55 * exp(-max(behind, 0.) * 16.) * step(uScan, .9995)) + air * .8 + (hash(floor(gl_FragCoord.xy * .5) + floor(uTime * 12.)) - .5) * .022, 0., 1.);
  vec3 thermal = iron(level);
  float stay = .16 + .95 * pow(level, 1.25);
  float trail = seen * (1. - smoothstep(stay * .55, stay, behind)) * step(uScan, .9995);

  float away = length((screen - uLens) * vec2(aspect, 1.));
  float reach = .17 + .15 * level;
  float lens = uLensOn * (1. - smoothstep(reach * .55, reach, away)) * seen;
  float rise = smoothstep(0., .4, uThermal * 1.75 - (1. - screen.y) * .5 - (1. - level) * .45);
  // The sky has no heat to show, so the scan and the lens change only the buildings and the hot air.
  float amount = clamp(max(max(trail, lens) * front, rise), 0., 1.);
  float glow = max(trail, lens) * smoothstep(0., .9, air) * .75 * (1. - rise);

  // Thin evening steam, also without the thermal camera.
  photo += vec3(.32, .3, .32) * air * .5;
  vec3 cool = photo * mix(.42, 1., seen);
  vec3 color = mix(cool, thermal, amount);
  color = mix(color, iron(.27 + air * .24), glow);
  float line = exp(-pow(behind / .0011, 2.)) * step(uScan, .9995);
  color += vec3(1., .93, .86) * line * .32;

  // The heading is behind the building and in front of the sky.
  float text = texture(uText, screen).r * uTextShow * (1. - front);
  color = mix(color, vec3(1.), text * (1. - air * .35));
  color += (hash(gl_FragCoord.xy + 3.) - .5) / 255.;
  result = vec4(color, 1.);
}`;

function compile(gl: WebGL2RenderingContext) {
  const program = gl.createProgram();
  for (const [type, source] of [
    [gl.VERTEX_SHADER, VERTEX],
    [gl.FRAGMENT_SHADER, FRAGMENT],
  ] as const) {
    const shader = gl.createShader(type);
    if (!shader) return null;
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  return gl.getProgramParameter(program, gl.LINK_STATUS) ? program : null;
}

async function loadImage(source: string) {
  const image = new Image();
  image.src = source;
  await image.decode();
  return image;
}

/** Draws each word of the heading at the same position as on the page. */
function drawHeading(target: HTMLCanvasElement, heading: HTMLElement, frame: DOMRect, scale: number) {
  const context = target.getContext("2d");
  if (!context) return;
  target.width = Math.max(1, Math.round(frame.width * scale));
  target.height = Math.max(1, Math.round(frame.height * scale));
  context.fillStyle = "#000";
  context.fillRect(0, 0, target.width, target.height);
  context.scale(scale, scale);
  context.fillStyle = "#fff";
  context.textBaseline = "alphabetic";
  const style = getComputedStyle(heading);
  context.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  if ("fontStretch" in context) context.fontStretch = "expanded";

  heading.querySelectorAll<HTMLElement>("[data-word]").forEach((word) => {
    const box = word.getBoundingClientRect();
    const text = word.textContent ?? "";
    const size = context.measureText(text);
    if (!size.width) return;
    const ascent = size.fontBoundingBoxAscent;
    const descent = size.fontBoundingBoxDescent;
    context.save();
    context.translate(box.left - frame.left, box.top - frame.top + (box.height - ascent - descent) / 2 + ascent);
    // Some browsers cannot draw the wide font on a canvas, so make the width equal here.
    context.scale(box.width / size.width, 1);
    context.fillText(text, 0, 0);
    context.restore();
  });
}

type Props = {
  /** The tall section. Its scroll position moves the camera. */
  sectionRef: RefObject<HTMLElement | null>;
  headingRef: RefObject<HTMLElement | null>;
};

/**
 * A building in a city in the evening, and the same view through a thermal camera. Both pictures
 * come from one 3D scene (art/landing/scene.py), which gives each material its own temperature.
 */
export function ThermalCity({ sectionRef, headingRef }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const section = sectionRef.current;
    const heading = headingRef.current;
    if (!canvas || !section || !heading) return;

    let still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const phone = window.matchMedia(PHONE);
    const gl = canvas.getContext("webgl2", { alpha: false, antialias: false, powerPreference: "high-performance" });
    const program = gl && compile(gl);
    const textCanvas = document.createElement("canvas");
    const pointer = { x: 0, y: 0, smoothX: 0, smoothY: 0, last: -1e9 };
    const lens = { x: 0.5, y: 0.62 };
    let picture = { width: 2400, height: 1600 };
    let quality = 1;
    let slowFrames = 0;
    let frames = 0;
    let previous = 0;
    let drawn = 0;
    let started = 0;
    let request = 0;
    let visible = true;
    let ready = false;
    let stopped = false;

    const progress = () => {
      const box = section.getBoundingClientRect();
      const distance = box.height - window.innerHeight;
      return distance > 0 ? Math.min(1, Math.max(0, -box.top / distance)) : 0;
    };

    const intro = section.querySelector<HTMLElement>("[data-intro]");
    const showProgress = () => {
      const value = progress();
      section.style.setProperty("--progress", value.toFixed(4));
      // Nobody can click or tab to a button that is not visible.
      if (intro) intro.inert = value > 0.24;
    };

    const uniform = (name: string) => (gl && program ? gl.getUniformLocation(program, name) : null);
    const at = Object.fromEntries(
      ["uSize", "uCenter", "uSpan", "uPointer", "uLens", "uTime", "uScan", "uThermal", "uLensOn", "uTextShow", "uExhausts", "uShape"].map(
        (name) => [name, uniform(name)],
      ),
    );

    const upload = (unit: number, name: string, source: TexImageSource, mipmaps: boolean) => {
      if (!gl || !program) return;
      gl.activeTexture(gl.TEXTURE0 + unit);
      if (!gl.getParameter(gl.TEXTURE_BINDING_2D)) gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, mipmaps ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR);
      if (mipmaps) gl.generateMipmap(gl.TEXTURE_2D);
      gl.uniform1i(uniform(name), unit);
    };

    const resize = () => {
      if (!gl) return;
      const ratio = Math.min(window.devicePixelRatio || 1, 1.75) * quality;
      canvas.width = Math.max(1, Math.round(canvas.clientWidth * ratio));
      canvas.height = Math.max(1, Math.round(canvas.clientHeight * ratio));
      gl.viewport(0, 0, canvas.width, canvas.height);
      // The heading is always sharp, also when the picture has fewer pixels.
      drawHeading(textCanvas, heading, canvas.getBoundingClientRect(), Math.min(window.devicePixelRatio || 1, 2));
      upload(2, "uText", textCanvas, false);
    };

    const draw = (now: number) => {
      if (!gl || !ready) return;
      const time = still ? 4 : (now - started) / 1000;
      const scroll = progress();
      const travel = still ? 0 : scroll * scroll * (3 - 2 * scroll);
      const zoom = 1 + travel * 0.75;
      const cover = Math.max(canvas.width / picture.width, canvas.height / picture.height);
      const spanX = canvas.width / (picture.width * cover);
      const spanY = canvas.height / (picture.height * cover);
      const keep = (value: number, span: number) => Math.min(1 - span / 2, Math.max(span / 2, value));
      const centerX = keep(TOWER.x, spanX);
      // Show the top of the picture, so that the tower does not hide the heading on a wide screen.
      const centerY = spanY / 2;

      if (!still) {
        // The same speed on each screen, also if it shows 120 pictures each second.
        const elapsed = Math.min(0.1, Math.max(0, (now - drawn) / 1000));
        const follow = (speed: number) => 1 - Math.exp(-speed * elapsed);
        drawn = now;
        pointer.smoothX += (pointer.x - pointer.smoothX) * follow(4);
        pointer.smoothY += (pointer.y - pointer.smoothY) * follow(4);
        const alone = now - pointer.last > 2500;
        const lensX = alone ? 0.5 + Math.sin(time * 0.33) * 0.36 : pointer.x + 0.5;
        const lensY = alone ? 0.66 + Math.sin(time * 0.47 + 1) * 0.14 : pointer.y + 0.5;
        lens.x += (lensX - lens.x) * follow(alone ? 1.5 : 8);
        lens.y += (lensY - lens.y) * follow(alone ? 1.5 : 8);
      }

      const scan = still ? 1 : Math.min(1, Math.max(0, time / SCAN_SECONDS));
      gl.uniform2f(at.uSize, canvas.width, canvas.height);
      gl.uniform2f(at.uCenter, centerX + (TOWER.x - centerX) * travel, centerY + (TOWER.y - centerY) * travel);
      gl.uniform2f(at.uSpan, spanX / zoom, spanY / zoom);
      gl.uniform2f(at.uPointer, pointer.smoothX, pointer.smoothY);
      gl.uniform2f(at.uLens, lens.x, lens.y);
      gl.uniform1f(at.uTime, time);
      gl.uniform1f(at.uScan, scan * (0.55 + 0.45 * scan));
      gl.uniform1f(at.uThermal, Math.min(1, scroll * 1.8));
      gl.uniform1f(at.uLensOn, still ? 1 : Math.min(1, Math.max(0, (time - SCAN_SECONDS * 0.7) / 1.4)));
      gl.uniform1f(at.uTextShow, Math.max(0, 1 - scroll * 3.4));
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    };

    const loop = (now: number) => {
      request = 0;
      if (stopped || !visible) return;
      // On a slow device, use fewer pixels and keep the movement smooth.
      if (previous && now - started > 600) {
        frames += 1;
        if (now - previous > 26) slowFrames += 1;
        if (frames === 40) {
          if (slowFrames > 20) {
            quality *= 0.72;
            // Too slow for movement. Show one picture, and draw it again only when the visitor scrolls.
            if (quality < 0.35) {
              still = true;
              quality = 0.7;
            }
            resize();
            if (still) {
              draw(0);
              return;
            }
          }
          frames = 0;
          slowFrames = 0;
        }
      }
      previous = now;
      draw(now);
      request = requestAnimationFrame(loop);
    };

    const wake = () => {
      if (still) draw(0);
      else if (ready && visible && !request) {
        previous = 0;
        request = requestAnimationFrame(loop);
      }
    };

    const scroll = () => {
      showProgress();
      if (still) draw(0);
    };
    const move = (event: PointerEvent) => {
      pointer.x = event.clientX / window.innerWidth - 0.5;
      pointer.y = event.clientY / window.innerHeight - 0.5;
      pointer.last = performance.now();
    };

    const load = async () => {
      const suffix = phone.matches ? "-phone" : "";
      const [photo, data] = await Promise.all([
        loadImage(`/landing/city${suffix}.webp`),
        loadImage(`/landing/data${suffix}.webp`),
        document.fonts.ready,
      ]);
      if (stopped || !gl || !program) return;
      picture = { width: photo.naturalWidth, height: photo.naturalHeight };
      gl.useProgram(program);
      gl.uniform3fv(at.uExhausts, suffix ? EXHAUSTS.phone : EXHAUSTS.wide);
      gl.uniform1f(at.uShape, picture.width / picture.height);
      upload(0, "uPhoto", photo, true);
      upload(1, "uData", data, true);
      resize();
      if (!ready) started = performance.now();
      ready = true;
      draw(started);
      // The canvas shows the heading now, behind the towers.
      section.dataset.ready = "true";
      wake();
    };

    const fail = () => {
      ready = false;
      delete section.dataset.ready;
    };
    const lost = (event: Event) => {
      event.preventDefault();
      fail();
    };
    const reload = () => void load().catch(fail);

    const resizing = new ResizeObserver(() => {
      if (!ready) return;
      resize();
      draw(still ? 0 : performance.now());
    });
    const seen = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      wake();
    });

    showProgress();
    window.addEventListener("scroll", scroll, { passive: true });
    if (gl && program) {
      reload();
      resizing.observe(canvas);
      seen.observe(canvas);
      canvas.addEventListener("webglcontextlost", lost);
      phone.addEventListener("change", reload);
      window.addEventListener("pointermove", move, { passive: true });
      window.addEventListener("pointerdown", move, { passive: true });
    }

    return () => {
      stopped = true;
      cancelAnimationFrame(request);
      resizing.disconnect();
      seen.disconnect();
      window.removeEventListener("scroll", scroll);
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerdown", move);
      canvas.removeEventListener("webglcontextlost", lost);
      phone.removeEventListener("change", reload);
      fail();
    };
  }, [headingRef, sectionRef]);

  return (
    <>
      <picture>
        <source media={PHONE} srcSet="/landing/city-phone.webp" />
        {/* The browser must get the same file as the canvas, so next/image cannot change it. */}
        <img
          src="/landing/city.webp"
          alt=""
          fetchPriority="high"
          className="absolute inset-0 h-full w-full object-cover object-top brightness-[.42]"
        />
      </picture>
      <canvas
        ref={canvasRef}
        aria-hidden
        className="absolute inset-0 h-full w-full opacity-0 group-data-ready/city:opacity-100"
      />
    </>
  );
}
