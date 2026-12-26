"use client";

import { useEffect, useRef } from "react";

import { compile, IRON, NOISE } from "@/lib/shader";

// Slow heat in the colors of a thermal camera, seen through ribbed glass. It is cold at the top, where the text is.
const FRAGMENT = `#version 300 es
precision highp float;
uniform vec2 uSize;
uniform float uTime, uRib, uTop;
out vec4 result;

${NOISE}

${IRON}

void main() {
  vec2 uv = vec2(gl_FragCoord.x, gl_FragCoord.y) / uSize;
  float aspect = uSize.x / uSize.y;
  // Each rib bends the light like a small lens.
  float rib = fract(gl_FragCoord.x / uRib);
  float bend = rib - .5;
  vec2 p = vec2((uv.x * aspect) + bend * abs(bend) * .62, uv.y);
  p.y += bend * .1;

  float slow = uTime * .07;
  float drift = noise(vec2(p.x * 1.3 - slow, p.y * 1.1 + slow * 1.4)) * .62 + noise(vec2(p.x * 2.4 + slow * 1.2, p.y * 1.7 - slow) + 9.) * .38;
  float heat = (1. - smoothstep(-.12, uTop, p.y + (drift - .5) * uTop * 1.1));
  heat = pow(heat, 1.35) * .86;

  vec3 color = iron(heat);
  // The edge of each rib catches a little light.
  color *= .86 + .2 * smoothstep(0., .5, rib);
  color += vec3(1., .8, .7) * pow(rib, 14.) * .09 * smoothstep(.05, .5, heat);
  color += (hash(gl_FragCoord.xy + floor(uTime * 10.)) - .5) * .035;
  result = vec4(color, 1.);
}`;

type Props = {
  /** How far the heat goes up, as a part of the height. Keep it below the text. */
  top?: number;
  className?: string;
};

/** A moving background. With reduced motion, or without WebGL, it is a still picture. */
export function HeatGlass({ top = 0.8, className = "" }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const gl = canvas?.getContext("webgl2", { alpha: false, antialias: false });
    const program = gl && compile(gl, FRAGMENT);
    if (!canvas || !gl || !program) return;

    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const at = {
      size: gl.getUniformLocation(program, "uSize"),
      time: gl.getUniformLocation(program, "uTime"),
      rib: gl.getUniformLocation(program, "uRib"),
      top: gl.getUniformLocation(program, "uTop"),
    };
    let request = 0;
    let visible = false;
    let drawn = 0;

    const draw = (now: number) => {
      // The picture is soft, so one pixel for each CSS pixel is sufficient.
      const width = Math.max(1, canvas.clientWidth);
      const height = Math.max(1, canvas.clientHeight);
      if (canvas.width !== width || canvas.height !== height) {
        canvas.width = width;
        canvas.height = height;
        gl.viewport(0, 0, width, height);
      }
      gl.useProgram(program);
      gl.uniform2f(at.size, width, height);
      gl.uniform1f(at.time, still ? 12 : 12 + now / 1000);
      gl.uniform1f(at.rib, Math.max(22, Math.min(46, width / 24)));
      gl.uniform1f(at.top, top);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      canvas.style.opacity = "1";
    };
    const loop = (now: number) => {
      request = 0;
      if (!visible) return;
      // The movement is slow, so 30 pictures each second are sufficient.
      if (now - drawn > 30) {
        drawn = now;
        draw(now);
      }
      if (!still) request = requestAnimationFrame(loop);
    };
    const start = () => {
      if (visible && !request) request = requestAnimationFrame(loop);
    };

    const seen = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      start();
    });
    const resizing = new ResizeObserver(start);
    const lost = () => {
      visible = false;
      canvas.style.opacity = "0";
      seen.disconnect();
    };
    seen.observe(canvas);
    resizing.observe(canvas);
    canvas.addEventListener("webglcontextlost", lost);

    return () => {
      visible = false;
      cancelAnimationFrame(request);
      seen.disconnect();
      resizing.disconnect();
      canvas.removeEventListener("webglcontextlost", lost);
    };
  }, [top]);

  return (
    <div className={`bg-linear-to-b from-[#1b0f3c] from-45% via-[#8f1a70] to-[#f2542a] ${className}`} aria-hidden>
      <canvas ref={canvasRef} className="h-full w-full opacity-0 transition-opacity duration-500" />
    </div>
  );
}
