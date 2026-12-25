"use client";

import { useEffect, useRef } from "react";

export type BuildingFocus = "roof" | "whole" | "cooling" | "heating" | "demand";

type Point = [number, number];

/** Plan of the building, seen from above: three wings joined at the back. */
const PLAN: Point[] = [
  [-2.3, -1.3], [2.3, -1.3], [2.3, 1.3], [1.35, 1.3], [1.35, -0.25], [0.45, -0.25],
  [0.45, 1.1], [-0.45, 1.1], [-0.45, -0.25], [-1.2, -0.25], [-1.2, 1.3], [-2.3, 1.3],
];
const TOWER: Point[] = [[-2.3, -1.3], [-1.2, -1.3], [-1.2, 1.3], [-2.3, 1.3]];
const TOWER_PLANT: Point[] = [[-2.05, -0.75], [-1.45, -0.75], [-1.45, 0.15], [-2.05, 0.15]];
const ROOF_PLANT: Point[] = [[0.7, -1.05], [1.7, -1.05], [1.7, -0.55], [0.7, -0.55]];

const STEP = 0.095;
const ROOF = 1.5;
const TOWER_ROOF = 2.4;
const LINE = [214, 225, 227];
const HEAT = [255, 91, 31];

type Edge = { x: number; y: number; nx: number; ny: number };
type Slice = { z: number; edge: Edge[]; plant: boolean };

/** Splits each side into short parts, so that a line can bend where heat gets out. */
function subdivide(polygon: Point[]): Edge[] {
  return polygon.flatMap(([x1, y1], index) => {
    const [x2, y2] = polygon[(index + 1) % polygon.length];
    const length = Math.hypot(x2 - x1, y2 - y1);
    const count = Math.max(1, Math.round(length / 0.11));
    return Array.from({ length: count }, (_, i) => ({
      x: x1 + ((x2 - x1) * i) / count,
      y: y1 + ((y2 - y1) * i) / count,
      nx: (y2 - y1) / length,
      ny: -(x2 - x1) / length,
    }));
  });
}

function buildSlices(): Slice[] {
  const plan = subdivide(PLAN);
  const tower = subdivide(TOWER);
  const towerPlant = subdivide(TOWER_PLANT);
  const roofPlant = subdivide(ROOF_PLANT);
  const slices: Slice[] = [];
  for (let z = 0; z <= ROOF + 0.001; z += STEP) slices.push({ z, edge: plan, plant: false });
  for (let z = ROOF + STEP; z <= ROOF + 0.3; z += STEP) slices.push({ z, edge: roofPlant, plant: true });
  for (let z = ROOF + STEP; z <= TOWER_ROOF; z += STEP) slices.push({ z, edge: tower, plant: false });
  for (let z = TOWER_ROOF + STEP; z <= TOWER_ROOF + 0.3; z += STEP) slices.push({ z, edge: towerPlant, plant: true });
  return slices.sort((a, b) => a.z - b.z);
}

function heatFor({ z, plant }: Slice, focus: BuildingFocus) {
  switch (focus) {
    case "whole":
      return 0.9;
    case "cooling":
      return plant || z > TOWER_ROOF - 0.2 || (z > ROOF - 0.35 && z <= ROOF + 0.001) ? 1 : 0;
    case "heating":
      return z < 0.42 ? 1 : 0;
    case "demand":
      return z > 0.55 && z < 1.05 ? 1 : 0;
    default:
      return plant ? 1 : Math.max(0, 0.75 - Math.min(Math.abs(z - ROOF), Math.abs(z - TOWER_ROOF)) * 2.6);
  }
}

const wave = (a: number, b: number, t: number) =>
  (Math.sin(a * 2.1 + t) + Math.sin(b * 3.7 - t * 0.7 + a) + Math.sin((a + b) * 1.3 + t * 0.4)) / 3;

const color = (heat: number, alpha: number) =>
  `rgba(${LINE.map((channel, i) => Math.round(channel + (HEAT[i] - channel) * heat)).join(",")},${alpha})`;

/**
 * A building drawn like a contour map: one line for each step of height. Orange lines show
 * where the building loses energy. It is an illustration, not a model of a real building.
 */
export function ContourBuilding({ focus, className = "" }: { focus: BuildingFocus; className?: string }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const focusRef = useRef(focus);
  const redrawRef = useRef<() => void>(() => {});

  useEffect(() => {
    focusRef.current = focus;
    redrawRef.current();
  }, [focus]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const context = canvas?.getContext("2d");
    if (!canvas || !context) return;

    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const slices = buildSlices();
    const heat = slices.map((slice) => heatFor(slice, focusRef.current));
    let plume = 1;
    let width = 0;
    let height = 0;
    let frame = 0;
    let visible = true;
    let pointer = 0;
    let turn = 0;

    const draw = (ms: number) => {
      const t = still ? 2 : ms / 1000;
      turn += (pointer - turn) * 0.05;
      const yaw = -0.62 + Math.sin(t * 0.12) * 0.16 + turn * 0.22;
      const cos = Math.cos(yaw);
      const sin = Math.sin(yaw);
      const scale = Math.min(width / 6.1, height / 5.3);
      const originX = width * 0.5;
      const originY = height * 0.64;

      const project = (x: number, y: number, z: number): Point => [
        originX + (x * cos - y * sin) * scale,
        originY + (x * sin + y * cos) * scale * 0.5 - z * scale * 0.87,
      ];
      const trace = (points: Point[]) => {
        context.beginPath();
        points.forEach(([x, y], i) => (i ? context.lineTo(x, y) : context.moveTo(x, y)));
        context.closePath();
      };

      context.clearRect(0, 0, width, height);
      context.lineJoin = "round";
      context.lineWidth = 1;

      // Ground
      for (let ring = 13; ring >= 0; ring -= 1) {
        const out = 0.22 + ring * 0.24;
        const points: Point[] = [];
        for (let i = 0; i < 120; i += 1) {
          const angle = (i / 120) * Math.PI * 2;
          const c = Math.cos(angle);
          const s = Math.sin(angle);
          const x = Math.sign(c) * Math.abs(c) ** 0.55 * (2.3 + out);
          const y = Math.sign(s) * Math.abs(s) ** 0.55 * (1.3 + out);
          points.push(project(x, y, wave(x * 0.55, y * 0.6, 1.4) * 0.12 * out - 0.05));
        }
        trace(points);
        context.strokeStyle = color(0, 0.3 * (1 - ring / 14));
        context.stroke();
      }

      // Building, from the ground up. Each filled slice hides the lines behind it.
      slices.forEach((slice, index) => {
        const target = heatFor(slice, focusRef.current);
        heat[index] = still ? target : heat[index] + (target - heat[index]) * 0.07;
        const amount = heat[index];
        trace(
          slice.edge.map(({ x, y, nx, ny }) => {
            const push = amount * 0.035 * (1 + wave(x * 3 + y * 2, slice.z * 4, t * 1.3));
            return project(x + nx * push, y + ny * push, slice.z);
          }),
        );
        context.fillStyle = "#12181b";
        context.fill();
        context.strokeStyle = color(amount, 0.62 + amount * 0.38);
        context.stroke();
      });

      // Warm air above the roof plant
      const plumeTarget = focusRef.current === "heating" || focusRef.current === "demand" ? 0 : 1;
      plume = still ? plumeTarget : plume + (plumeTarget - plume) * 0.05;
      if (plume > 0.02) {
        for (const [px, py, pz] of [[-1.75, -0.3, TOWER_ROOF + 0.3], [1.2, -0.8, ROOF + 0.3]]) {
          for (let i = 0; i < 9; i += 1) {
            const life = (i / 9 + t * 0.045) % 1;
            const radius = 0.24 + life * 0.42;
            const points: Point[] = [];
            for (let k = 0; k < 40; k += 1) {
              const angle = (k / 40) * Math.PI * 2;
              const r = radius * (1 + 0.22 * wave(Math.cos(angle) * 2, Math.sin(angle) * 2 + life * 3, t * 0.8));
              points.push(project(px + Math.cos(angle) * r + life * 0.35, py + Math.sin(angle) * r, pz + 0.08 + life * 1.15));
            }
            trace(points);
            context.strokeStyle = color(1, plume * 0.85 * Math.min(1, life * 8) * (1 - life) ** 1.4);
            context.stroke();
          }
        }
      }
    };

    const loop = (ms: number) => {
      draw(ms);
      frame = visible ? requestAnimationFrame(loop) : 0;
    };
    const start = () => {
      if (still) draw(0);
      else if (!frame && visible) frame = requestAnimationFrame(loop);
    };
    redrawRef.current = () => {
      if (still) draw(0);
    };

    const resize = new ResizeObserver(() => {
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      width = canvas.clientWidth;
      height = canvas.clientHeight;
      canvas.width = Math.round(width * ratio);
      canvas.height = Math.round(height * ratio);
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      draw(performance.now());
    });
    resize.observe(canvas);

    const seen = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      start();
    });
    seen.observe(canvas);

    const move = (event: PointerEvent) => {
      if (event.pointerType === "mouse") pointer = (event.clientX / window.innerWidth) * 2 - 1;
    };
    window.addEventListener("pointermove", move, { passive: true });

    return () => {
      visible = false;
      cancelAnimationFrame(frame);
      resize.disconnect();
      seen.disconnect();
      window.removeEventListener("pointermove", move);
      redrawRef.current = () => {};
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      role="img"
      aria-label="Line drawing of a building. Orange lines show where it loses energy."
      className={className}
    />
  );
}
