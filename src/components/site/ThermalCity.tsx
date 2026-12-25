"use client";

import { useEffect, useRef, type RefObject } from "react";

/** The tower that the camera moves to, as a part of the picture. */
const TOWER = { x: 0.502, y: 0.44 };
const PHONE = "(max-aspect-ratio: 4/5)";
const SCAN_SECONDS = 2.4;
/** Move the picture down by this part of its height, so that the tower does not hide the heading. */
const LOWER = { phone: 0.09, desktop: 0.045 };

const VERTEX = `#version 300 es
void main() {
  vec2 corner = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
  gl_Position = vec4(corner * 2.0 - 1.0, 0.0, 1.0);
}`;

const FRAGMENT = `#version 300 es
precision highp float;
uniform sampler2D uPhoto, uHeat, uFront, uText;
uniform vec2 uSize, uCenter, uSpan, uPointer, uLens;
uniform float uTime, uScan, uThermal, uLensOn, uTextShow, uMotion;
out vec4 result;

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

// Cold to hot, like a thermal camera.
vec3 camera(float t) {
  vec3 c = mix(vec3(.027, .04, .09), vec3(.19, .05, .36), smoothstep(.03, .24, t));
  c = mix(c, vec3(.72, .10, .33), smoothstep(.2, .42, t));
  c = mix(c, vec3(1., .357, .122), smoothstep(.38, .62, t));
  c = mix(c, vec3(1., .78, .3), smoothstep(.6, .84, t));
  return mix(c, vec3(1., .98, .9), smoothstep(.84, 1., t));
}

void main() {
  vec2 screen = vec2(gl_FragCoord.x, uSize.y - gl_FragCoord.y) / uSize;
  vec2 base = uCenter + (screen - .5) * uSpan;
  // Near buildings move more than the sky.
  float near = smoothstep(.42, 1., base.y);
  vec2 uv = base + uPointer * uSpan * (.004 + .02 * near);

  vec3 photo = texture(uPhoto, uv).rgb;
  float front = texture(uFront, uv).r;
  float bright = dot(photo, vec3(.3, .59, .11));
  float blink = hash(floor(uv * vec2(420., 300.)));
  photo *= 1. + uMotion * .4 * smoothstep(.25, .6, bright) * front * sin(uTime * (.6 + blink * 2.) + blink * 40.) * step(.6, blink);
  // Darker sky, so that the white text is easy to read.
  photo *= mix(vec3(.42, .46, .52), vec3(1.), front);

  // Heat, and the warm air that goes up from it.
  float heat = texture(uHeat, uv).r;
  float air = 0.;
  for (int i = 1; i <= 7; i++) {
    float up = float(i) / 7.;
    float sway = noise(vec2(uv.x * 26., uv.y * 9. + uTime * .35) + up * 3.) - .5;
    vec2 from = uv + vec2(sway * .035 * up, up * .17);
    air += textureLod(uHeat, from, 3.2).r * pow(1. - up, 1.3);
  }
  float wisps = noise(vec2(uv.x * 34., uv.y * 13. + uTime * .6)) * .65 + noise(vec2(uv.x * 80., uv.y * 30. + uTime * 1.1)) * .35;
  air *= .19 * smoothstep(.12, .85, wisps);
  float warm = clamp(heat * .9 + air * mix(1.25, .45, front), 0., 1.);
  vec3 thermal = camera(warm) + (hash(gl_FragCoord.xy + fract(uTime)) - .5) * .035;

  // The first scan goes from left to right. The heat stays for a moment behind it.
  float edge = uScan * 1.75 - .08 + (noise(vec2(screen.y * 6., 2.)) - .5) * .03;
  float behind = edge - screen.x;
  float seen = smoothstep(0., .02, behind);
  float trail = seen * (1. - smoothstep(.1, .62, behind));
  float line = exp(-abs(behind) * 210.) * step(uScan, .999);

  vec2 away = (screen - uLens) * vec2(uSize.x / uSize.y, 1.);
  float wobble = (noise(away * 5. + uTime * .4) - .5) * .09;
  float lens = uLensOn * (1. - smoothstep(.17, .3, length(away) + wobble));
  float rise = smoothstep(0., .25, uThermal * 1.35 - (1. - screen.y) * .35 - .02);
  float amount = clamp(max(max(trail, lens * seen), rise), 0., 1.);

  // The text is behind the towers and in front of the sky.
  float text = texture(uText, screen).r * uTextShow * (1. - front);
  vec3 cool = photo * mix(.34, 1., seen);
  vec3 color = mix(cool, thermal, amount);
  vec3 ink = mix(vec3(1.), vec3(1., .93, .84), amount);
  color = mix(color, ink, text * (1. - air * amount * .55));
  color += vec3(1., .42, .16) * line * .9;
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
 * A city at night, seen by a normal camera and by a thermal camera. The heat is an effect that
 * comes from the lights in the photo. It is not a measurement.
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
    const lens = { x: 0.62, y: 0.7 };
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
      ["uSize", "uCenter", "uSpan", "uPointer", "uLens", "uTime", "uScan", "uThermal", "uLensOn", "uTextShow", "uMotion"].map(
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
      upload(3, "uText", textCanvas, false);
    };

    const draw = (now: number) => {
      if (!gl || !ready) return;
      const time = still ? 4 : (now - started) / 1000;
      const scroll = progress();
      const travel = still ? 0 : scroll * scroll * (3 - 2 * scroll);
      const zoom = 1 + travel * 1.5;
      const cover = Math.max(canvas.width / picture.width, canvas.height / picture.height);
      const spanX = canvas.width / (picture.width * cover);
      const spanY = canvas.height / (picture.height * cover);
      const keep = (value: number, span: number) => Math.min(1 - span / 2, Math.max(span / 2, value));
      const centerX = keep(TOWER.x, spanX);
      const centerY = keep(0.54, spanY) - (phone.matches ? LOWER.phone : LOWER.desktop) * spanY;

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
      gl.uniform1f(at.uScan, scan * scan * (3 - 2 * scan));
      gl.uniform1f(at.uThermal, Math.min(1, scroll * 1.9));
      gl.uniform1f(at.uLensOn, still ? 1 : Math.min(1, Math.max(0, time - SCAN_SECONDS * 0.8)));
      gl.uniform1f(at.uTextShow, Math.max(0, 1 - scroll * 3.4));
      gl.uniform1f(at.uMotion, still ? 0 : 1);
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
      const [photo, heat, front] = await Promise.all([
        loadImage(`/landing/city${suffix}.webp`),
        loadImage(`/landing/heat${suffix}.webp`),
        loadImage(`/landing/front${suffix}.webp`),
        document.fonts.ready,
      ]);
      if (stopped || !gl || !program) return;
      picture = { width: photo.naturalWidth, height: photo.naturalHeight };
      gl.useProgram(program);
      upload(0, "uPhoto", photo, true);
      upload(1, "uHeat", heat, true);
      upload(2, "uFront", front, true);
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
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src="/landing/city.webp"
          alt=""
          fetchPriority="high"
          className="absolute inset-0 h-full w-full object-cover origin-top scale-110 object-[50%_60%] brightness-[.36] portrait:scale-[1.2]"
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
