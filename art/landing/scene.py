"""The buildings on the landing page, as a normal picture and as a thermal picture.

    python scene.py --shot hero --mode photo --size 2400x1500 --samples 160 --out hero.png

All shapes, materials and lights come from this file, so the pictures have no license from others.
It needs Blender as a Python module (`pip install bpy`).

Modes:
  photo    the evening picture
  thermal  temperature from 0 (cold sky) to 1 (hot exhaust air), as grey values
  depth    distance from the camera, for the evening haze and for the small camera movement
  xray-*   the photo with a clear outer wall and one building system that glows
"""

import argparse
import math
import random
import sys

import bpy
import bmesh
import os

from mathutils import Euler, Matrix, Vector

parser = argparse.ArgumentParser()
parser.add_argument("--shot", default="hero")
parser.add_argument("--mode", default="photo")
parser.add_argument("--size", default="960x600")
parser.add_argument("--samples", type=int, default=32)
parser.add_argument("--out", required=True)
args = parser.parse_args(sys.argv[1:])
THERMAL = args.mode == "thermal"
XRAY = args.mode.removeprefix("xray-") if args.mode.startswith("xray-") else None

random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

BAY = 3.0
FLOOR = 3.7


# ── Materials ────────────────────────────────────────────────────────────────


class Nodes:
    """Short names for the shader nodes that this file uses."""

    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.tree = self.material.node_tree
        self.tree.nodes.clear()

    def node(self, kind, inputs=None, **settings):
        node = self.tree.nodes.new(kind)
        for key, value in settings.items():
            setattr(node, key, value)
        for key, value in (inputs or {}).items():
            socket = node.inputs[key]
            if isinstance(value, bpy.types.NodeSocket):
                self.tree.links.new(value, socket)
            else:
                socket.default_value = value
        return node

    def math(self, operation, a, b=0.0, c=0.0):
        return self.node("ShaderNodeMath", {0: a, 1: b, 2: c}, operation=operation).outputs[0]

    def add(self, *values):
        total = values[0]
        for value in values[1:]:
            total = self.math("ADD", total, value)
        return total

    def times(self, a, b):
        return self.math("MULTIPLY", a, b)

    def bump(self, value, center, width):
        """1 at the center, 0 far from it."""
        distance = self.math("DIVIDE", self.math("SUBTRACT", value, center), width)
        return self.math("EXPONENT", self.math("MULTIPLY", self.times(distance, distance), -1.0))

    def ramp(self, value, low, high, start=0.0, end=1.0):
        node = self.node("ShaderNodeMapRange", {"Value": value, "From Min": low, "From Max": high, "To Min": start, "To Max": end})
        return node.outputs[0]

    def coords(self, kind="Object"):
        return self.node("ShaderNodeTexCoord").outputs[kind]

    def world(self):
        return self.node("ShaderNodeNewGeometry").outputs["Position"]

    def split(self, vector):
        return self.node("ShaderNodeSeparateXYZ", {0: vector}).outputs

    def noise(self, scale, detail=4.0, vector=None, stretch=None):
        source = vector or self.world()
        if stretch:
            source = self.node("ShaderNodeMapping", {"Vector": source, "Scale": stretch}).outputs[0]
        return self.node("ShaderNodeTexNoise", {"Vector": source, "Scale": scale, "Detail": detail}).outputs["Fac"]

    def random(self):
        return self.node("ShaderNodeObjectInfo").outputs["Random"]

    def mix(self, factor, a, b):
        node = self.node("ShaderNodeMix", {0: factor}, data_type="RGBA")
        for socket, value in ((node.inputs[6], a), (node.inputs[7], b)):
            if isinstance(value, bpy.types.NodeSocket):
                self.tree.links.new(value, socket)
            else:
                socket.default_value = (*value, 1)
        return node.outputs[2]

    def finish(self, shader):
        self.node("ShaderNodeOutputMaterial", {0: shader.outputs[0]})
        return self.material


def temperature(name, build):
    """A thermal camera sees the heat that a surface sends, and a small part of what it reflects."""
    nodes = Nodes(name)
    value = build(nodes)
    return nodes.finish(nodes.node("ShaderNodeEmission", {"Color": (1, 1, 1, 1), "Strength": value}))


def clear(name, amount=0.05, color=(0.35, 0.5, 0.6)):
    """A wall that the camera looks through. Only its edges and corners stay visible."""
    nodes = Nodes(name)
    edge = nodes.node("ShaderNodeLayerWeight", {"Blend": 0.35}).outputs["Facing"]
    surface = nodes.node("ShaderNodeBsdfPrincipled", {"Base Color": (*color, 1), "Roughness": 0.35})
    hole = nodes.node("ShaderNodeBsdfTransparent")
    share = nodes.add(amount, nodes.times(nodes.math("POWER", edge, 3.0), amount * 2.5))
    return nodes.finish(nodes.node("ShaderNodeMixShader", {0: share, 1: hole.outputs[0], 2: surface.outputs[0]}))


def matte(name, color, roughness=0.8, metallic=0.0, stain=0.25, grain=0.02, heat=0.24, spread=0.05):
    if THERMAL:
        return temperature(name, lambda n: n.add(heat - spread / 2, n.times(n.noise(0.35), spread), n.times(n.noise(6), 0.02)))
    if XRAY and name not in ("ground", "asphalt", "paving"):
        return clear(name, 0.1)
    nodes = Nodes(name)
    dirt = nodes.noise(0.5, 6, stretch=(1, 1, 0.25))
    dark = tuple(channel * (1 - stain) for channel in color)
    base = nodes.mix(nodes.ramp(dirt, 0.35, 0.65), dark, color)
    normal = nodes.node("ShaderNodeBump", {"Strength": 0.35, "Distance": grain, "Height": nodes.noise(9, 5)}).outputs[0]
    return nodes.finish(
        nodes.node(
            "ShaderNodeBsdfPrincipled",
            {"Base Color": base, "Roughness": roughness, "Metallic": metallic, "Normal": normal},
        )
    )


def wall(name, color, warmth=0.0, roughness=0.85, leaks=0.55):
    """The outer wall. In the thermal picture, radiators and floor edges make it warm from inside."""
    if not THERMAL:
        return matte(name, color, roughness)

    def heat(n):
        x, _, z = n.split(n.coords())
        height = n.split(n.world())[2]
        rand = n.random()
        radiator = n.times(n.times(n.bump(x, 0, 0.95), n.bump(z, 0.5, 0.34)), n.ramp(rand, 0.1, 0.9, 0.04, 0.42 * leaks))
        slab = n.times(n.bump(z, 0.0, 0.13), 0.28 * leaks)
        lintel = n.times(n.bump(z, FLOOR - 0.12, 0.16), n.ramp(rand, 0, 1, 0.06, 0.36 * leaks))
        uneven = n.times(n.noise(0.7, 5, stretch=(1, 1, 0.5)), 0.13)
        stack = n.ramp(height, 0, 62, 0.0, 0.07)
        return n.add(0.17 + warmth, radiator, slab, lintel, uneven, stack)

    return temperature(name, heat)


def glass(name, tint=(0.75, 0.86, 0.9), base_heat=0.4):
    if XRAY:
        return clear(name, 0.012)
    nodes = Nodes(name)
    facing = nodes.node("ShaderNodeFresnel", {"IOR": 1.55}).outputs[0]
    if THERMAL:
        # Glass is a mirror for heat radiation: the upper windows show the cold sky.
        x, _, z = nodes.split(nodes.coords())
        rand = nodes.random()
        open_window = nodes.math("GREATER_THAN", rand, 0.955)
        warm = nodes.add(
            nodes.ramp(rand, 0, 0.95, base_heat - 0.1, base_heat + 0.12),
            nodes.times(nodes.ramp(z, 1.0, FLOOR, -0.4, 0.6), 0.12),
            nodes.times(open_window, 0.38),
        )
        send = nodes.node("ShaderNodeEmission", {"Strength": warm})
        mirror = nodes.node("ShaderNodeBsdfGlossy", {"Roughness": 0.08})
        amount = nodes.math("MINIMUM", nodes.add(facing, 0.12), 0.75)
        return nodes.finish(nodes.node("ShaderNodeMixShader", {0: amount, 1: send.outputs[0], 2: mirror.outputs[0]}))
    through = nodes.node("ShaderNodeBsdfTransparent", {"Color": (*tint, 1)})
    ripple = nodes.node("ShaderNodeBump", {"Strength": 0.04, "Distance": 0.05, "Height": nodes.noise(0.9, 2)}).outputs[0]
    mirror = nodes.node("ShaderNodeBsdfGlossy", {"Roughness": 0.02, "Normal": ripple})
    amount = nodes.math("MINIMUM", nodes.add(nodes.times(facing, 1.6), 0.05), 0.9)
    return nodes.finish(nodes.node("ShaderNodeMixShader", {0: amount, 1: through.outputs[0], 2: mirror.outputs[0]}))


def room(name, color, lit=0.42, power=1.0, floor=False):
    """The inside of a room. A random part of the rooms has the lights on."""
    if THERMAL:
        return temperature(name, lambda n: n.add(0.6, 0.0))
    if XRAY:
        return clear(name, 0.012)
    nodes = Nodes(name)
    rand = nodes.random()
    on = nodes.math("LESS_THAN", rand, lit)
    level = nodes.math("FRACT", nodes.times(rand, 37.7))
    x, y, z = nodes.split(nodes.coords())
    fall = nodes.ramp(z, 0.0, FLOOR, 0.35, 1.0)
    deep = nodes.ramp(y, 0.0, 6.0, 0.55, 1.0)
    warm = nodes.mix(nodes.math("FRACT", nodes.times(rand, 91.3)), (1.0, 0.52, 0.22), (1.0, 0.76, 0.48))
    tone = nodes.node("ShaderNodeMix", {0: 1.0, 6: warm, 7: (*color, 1)}, data_type="RGBA", blend_type="MULTIPLY").outputs[2]
    strength = nodes.times(nodes.times(nodes.add(nodes.times(on, nodes.ramp(level, 0, 1, 0.12, 1.0)), 0.006), nodes.times(fall, deep)), power)
    glow = nodes.node("ShaderNodeEmission", {"Color": tone, "Strength": strength})
    return nodes.finish(glow)


def light(name, color, strength, heat=0.8, random_lit=None):
    if THERMAL:
        return temperature(name, lambda n: n.add(heat, 0.0))
    if XRAY:
        return clear(name, 0.012)
    nodes = Nodes(name)
    value = strength
    if random_lit is not None:
        value = nodes.times(nodes.math("LESS_THAN", nodes.random(), random_lit), strength)
    return nodes.finish(nodes.node("ShaderNodeEmission", {"Color": (*color, 1), "Strength": value}))


def glowing(name, color):
    """A system that glows. The top is bright and the sides are darker, so its shape is easy to see."""
    nodes = Nodes(name)
    x, y, z = nodes.split(nodes.node("ShaderNodeNewGeometry").outputs["Normal"])
    top = nodes.times(nodes.math("MAXIMUM", z, 0.0), 0.75)
    side = nodes.times(nodes.math("ABSOLUTE", x), 0.2)
    strength = nodes.add(top, side, 0.16)
    return nodes.finish(nodes.node("ShaderNodeEmission", {"Color": (*color, 1), "Strength": strength}))


# ── Shapes ───────────────────────────────────────────────────────────────────


class Shape:
    """Boxes and pipes that become one mesh with more than one material."""

    def __init__(self, name):
        self.name = name
        self.points, self.faces, self.slots, self.smooth = [], [], [], []
        self.materials = []

    def slot(self, material):
        if material not in self.materials:
            self.materials.append(material)
        return self.materials.index(material)

    def box(self, material, x0, x1, y0, y1, z0, z1, bevel=0.0):
        if not bevel:
            corners = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
            sides = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
            self.add(corners, sides, material)
            return
        part = bmesh.new()
        bmesh.ops.create_cube(part, size=1)
        size = Vector((x1 - x0, y1 - y0, z1 - z0))
        center = Vector((x0 + x1, y0 + y1, z0 + z1)) / 2
        bmesh.ops.transform(part, matrix=Matrix.Translation(center) @ Matrix.Diagonal((*size, 1)), verts=part.verts)
        bmesh.ops.bevel(part, geom=part.edges[:], offset=bevel, segments=1, affect="EDGES")
        self.join(part, material)

    def quad(self, material, *points):
        self.add(points, [range(len(points))], material)

    def add(self, points, faces, material, smooth=False):
        start = len(self.points)
        self.points.extend(tuple(point) for point in points)
        for face in faces:
            self.faces.append([start + index for index in face])
            self.slots.append(self.slot(material))
            self.smooth.append(smooth and len(face) == 4)

    def tube(self, material, start, end, radius, sides=18, top=None):
        start, end = Vector(start), Vector(end)
        part = bmesh.new()
        bmesh.ops.create_cone(
            part, cap_ends=True, segments=sides, radius1=radius, radius2=radius if top is None else top, depth=(end - start).length
        )
        turn = (end - start).to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.transform(part, matrix=Matrix.Translation((start + end) / 2) @ turn, verts=part.verts)
        self.join(part, material, smooth=True)

    def pipe(self, material, points, radius):
        for start, end in zip(points, points[1:]):
            self.tube(material, start, end, radius, 12)
        for point in points[1:-1]:
            part = bmesh.new()
            bmesh.ops.create_uvsphere(part, u_segments=12, v_segments=8, radius=radius * 1.02)
            bmesh.ops.transform(part, matrix=Matrix.Translation(point), verts=part.verts)
            self.join(part, material)

    def join(self, part, material, smooth=False):
        part.verts.index_update()
        self.add([vert.co for vert in part.verts], [[vert.index for vert in face.verts] for face in part.faces], material, smooth)
        part.free()

    def data(self):
        data = bpy.data.meshes.new(self.name)
        data.from_pydata(self.points, [], self.faces)
        data.polygons.foreach_set("material_index", self.slots)
        data.polygons.foreach_set("use_smooth", self.smooth)
        data.update()
        for material in self.materials:
            data.materials.append(material)
        return data

    def place(self, matrix=None):
        return place(self.data(), matrix)


def place(data, matrix=None):
    item = bpy.data.objects.new(data.name, data)
    if matrix is not None:
        item.matrix_world = matrix
    scene.collection.objects.link(item)
    return item


# ── Building parts ───────────────────────────────────────────────────────────

frame_metal = matte("frame", (0.045, 0.043, 0.042), 0.35, 0.7, 0.1, 0.002, heat=0.56, spread=0.06)
window_glass = glass("glass")
room_wall = room("room wall", (0.78, 0.7, 0.62))
room_dark = room("room dark", (0.24, 0.2, 0.17))
room_top = room("room ceiling", (0.95, 0.9, 0.84), power=1.15)
lamp = light("lamp", (1.0, 0.78, 0.52), 7.0, random_lit=0.42)
blind = room("blind", (0.85, 0.74, 0.6), power=0.75)
steel = matte("steel", (0.42, 0.43, 0.44), 0.45, 0.8, 0.3, 0.004, heat=0.3, spread=0.08)
dark_steel = matte("dark steel", (0.09, 0.095, 0.1), 0.5, 0.6, 0.2, 0.004, heat=0.34, spread=0.08)
hot_steel = matte("hot steel", (0.36, 0.35, 0.34), 0.4, 0.85, 0.35, 0.004, heat=0.82, spread=0.12)
warm_steel = matte("warm steel", (0.4, 0.41, 0.42), 0.45, 0.8, 0.3, 0.004, heat=0.55, spread=0.14)
exhaust = matte("exhaust", (0.02, 0.02, 0.02), 0.9, 0.0, 0.1, 0.004, heat=1.02, spread=0.02)
roofing = matte("roofing", (0.13, 0.135, 0.14), 0.95, 0.0, 0.35, 0.03, heat=0.23, spread=0.12)
asphalt = matte("asphalt", (0.045, 0.047, 0.05), 0.55, 0.0, 0.35, 0.02, heat=0.2, spread=0.06)
paving = matte("paving", (0.2, 0.195, 0.185), 0.75, 0.0, 0.3, 0.02, heat=0.22, spread=0.05)


def window_bay(material, blind_drop, style):
    """One window and the wall around it. x is along the wall, -y is outside, z is up."""
    bay = Shape("bay")
    half = BAY / 2
    if style == "grid":
        pier, sill, head, out = 0.36, 0.95, FLOOR - 0.38, 0.62
        bay.box(material, -half, -half + pier / 2, -out, 0.1, 0, FLOOR, 0.018)
        bay.box(material, half - pier / 2, half, -out, 0.1, 0, FLOOR, 0.018)
        inner = half - pier / 2
        # The lower wall panel, a sloped sill, and the deep upper edge give the wall real shadows.
        bay.box(material, -inner, inner, -out + 0.22, 0.1, 0.05, sill - 0.12, 0.018)
        bay.box(material, -inner, inner, -out + 0.1, 0.1, sill - 0.12, sill, 0.02)
        bay.box(material, -half, half, -out - 0.07, 0.1, head, FLOOR - 0.02, 0.02)
    elif style == "brick":
        pier, sill, head, out = 1.0, 0.95, FLOOR - 0.75, 0.16
        inner = half - pier / 2
        bay.box(material, -half, -inner, -out, 0.1, 0, FLOOR)
        bay.box(material, inner, half, -out, 0.1, 0, FLOOR)
        bay.box(material, -inner, inner, -out, 0.1, 0, sill)
        bay.box(material, -inner, inner, -out, 0.1, head, FLOOR)
        bay.box(roof_stone, -inner - 0.1, inner + 0.1, -out - 0.09, 0.1, sill - 0.1, sill, 0.01)
        bay.box(roof_stone, -inner - 0.12, inner + 0.12, -out - 0.03, 0.1, head, head + 0.24, 0.01)
    else:
        pier, sill, head, out = 0.1, 0.55, FLOOR - 0.12, 0.05
        inner = half - pier / 2
        bay.box(frame_metal, -half, -inner, -0.2, 0.05, 0, FLOOR)
        bay.box(material, -inner, inner, -0.05, 0.05, 0.0, sill)
        bay.box(frame_metal, -half, half, -0.12, 0.05, head, FLOOR)

    bar = 0.055
    for x in (-inner + bar / 2, 0.0 if style != "brick" else 0.0, inner - bar / 2):
        bay.box(frame_metal, x - bar / 2, x + bar / 2, -0.09, 0.02, sill, head)
    transom = head - 0.72
    for z in (sill + bar / 2, transom, head - bar / 2):
        bay.box(frame_metal, -inner, inner, -0.075, 0.02, z - bar / 2, z + bar / 2)
    bay.quad(window_glass, (-inner, -0.03, sill), (inner, -0.03, sill), (inner, -0.03, head), (-inner, -0.03, head))
    if THERMAL:
        return bay.data()

    depth = 6.0
    if blind_drop:
        bottom = head - (head - sill) * blind_drop
        slats = int((head - bottom) / 0.07)
        for index in range(slats):
            z = head - index * 0.07
            bay.quad(blind, (-inner, 0.09, z), (inner, 0.09, z), (inner, 0.13, z - 0.055), (-inner, 0.13, z - 0.055))
    bay.quad(room_wall, (-half, depth, 0), (half, depth, 0), (half, depth, FLOOR), (-half, depth, FLOOR))
    bay.quad(room_wall, (-half, 0.1, 0), (-half, depth, 0), (-half, depth, FLOOR), (-half, 0.1, FLOOR))
    bay.quad(room_wall, (half, 0.1, 0), (half, depth, 0), (half, depth, FLOOR), (half, 0.1, FLOOR))
    bay.quad(room_dark, (-half, 0.1, 0.02), (half, 0.1, 0.02), (half, depth, 0.02), (-half, depth, 0.02))
    top = FLOOR - 0.42
    bay.quad(room_top, (-half, 0.1, top), (half, 0.1, top), (half, depth, top), (-half, depth, top))
    for y in (1.3, 3.4):
        bay.box(lamp, -0.62, 0.62, y - 0.13, y + 0.13, top - 0.05, top - 0.01)
    # Desks, screens, shelves and a door, so that a lit room is not empty.
    desk = random.uniform(-0.5, 0.3)
    bay.box(room_dark, desk - 0.7, desk + 0.7, 0.9, 1.6, 0.7, 0.76)
    bay.box(room_dark, desk - 0.3, desk + 0.3, 1.2, 1.24, 0.85, 1.2)
    bay.box(room_dark, desk - 0.22, desk + 0.22, 1.75, 2.2, 0.45, 1.15)
    if random.random() < 0.6:
        side = random.choice((-1, 1))
        bay.box(room_dark, side * half - 0.35 * (side > 0), side * half + 0.35 * (side < 0), 2.2, 4.4, 0, 2.1)
    bay.box(room_dark, 0.3, 1.2, depth - 0.05, depth, 0, 2.2)
    return bay.data()


bay_cache = {}


def bays(material, style):
    key = (material.name, style)
    if key not in bay_cache:
        bay_cache[key] = [window_bay(material, drop, style) for drop in (0, 0, 0, 0.28, 0.45, 0.9, 0)]
    return bay_cache[key]


def building(origin, wide, deep, floors, material, style="grid", turn=0.0, base=5.2, roof=True, seed=1, main=False):
    """A building with windows on four sides. Returns the matrix of its base and its height."""
    pick = random.Random(seed)
    spot = Matrix.Translation(origin) @ Matrix.Rotation(turn, 4, "Z")
    variants = bays(material, style)
    width, depth = wide * BAY, deep * BAY
    sides = [
        (Matrix.Identity(4), wide, width, depth),
        (Matrix.Rotation(math.pi / 2, 4, "Z"), deep, depth, width),
        (Matrix.Rotation(math.pi, 4, "Z"), wide, width, depth),
        (Matrix.Rotation(-math.pi / 2, 4, "Z"), deep, depth, width),
    ]
    for rotation, count, length, across in sides:
        for level in range(floors):
            for index in range(count):
                x = -length / 2 + BAY * (index + 0.5)
                place(pick.choice(variants), spot @ rotation @ Matrix.Translation((x, -across / 2, base + level * FLOOR)))
    height = base + floors * FLOOR
    shell = Shape("shell")
    out = 0.62 if style == "grid" else 0.18
    x, y = width / 2 + out, depth / 2 + out
    # Corner columns, and the edge of the roof with a metal cover.
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * width / 2, sy * depth / 2
            shell.box(material, min(cx, sx * x), max(cx, sx * x), min(cy, sy * y), max(cy, sy * y), base, height, 0.03)
    rim = 1.25
    for box in ((-x, x, -y, -y + 0.35), (-x, x, y - 0.35, y), (-x, -x + 0.35, -y + 0.35, y - 0.35), (x - 0.35, x, -y + 0.35, y - 0.35)):
        shell.box(material, *box, height - 0.02, height + rim, 0.03)
        shell.box(dark_steel, box[0] - 0.05, box[1] + 0.05, box[2] - 0.05, box[3] + 0.05, height + rim, height + rim + 0.07, 0.01)
    shell.box(roofing, -x + 0.3, x - 0.3, -y + 0.3, y - 0.3, height - 0.2, height + 0.18)
    ground_floor(shell, width, depth, base, material, out)
    shell.place(spot)
    if roof:
        roof_equipment(spot @ Matrix.Translation((0, 0, height + 0.18)), width, depth, pick, main)
    return spot, height


def ground_floor(shell, width, depth, base, material, out):
    if base <= 0:
        return
    shell.box(material, -width / 2 - out, width / 2 + out, -depth / 2 - out, depth / 2 + out, base - 0.75, base, 0.03)
    inset = 1.3
    lobby = light("lobby", (1.0, 0.72, 0.42), 1.1, heat=0.62)
    for along, across, turn in ((width, depth, 0), (depth, width, 1)):
        for sign in (-1, 1):
            place_y = sign * (across / 2 - inset)
            columns = int(along / (BAY * 1.5))
            for index in range(columns + 1):
                u = -along / 2 + along * index / columns
                box = (u - 0.32, u + 0.32, sign * across / 2 - 0.32, sign * across / 2 + 0.32)
                bar = (u - 0.05, u + 0.05, place_y - 0.07, place_y + 0.07)
                if turn:
                    box, bar = (box[2], box[3], box[0], box[1]), (bar[2], bar[3], bar[0], bar[1])
                # The corners belong to the first two sides. Two equal columns in one place make black areas.
                if not (turn and index in (0, columns)):
                    shell.box(material, *box, 0, base - 0.7, 0.03)
                shell.box(frame_metal, *bar, 0, base - 0.75)
            u0, u1 = -along / 2 + inset, along / 2 - inset
            points = [(u0, place_y, 0.1), (u1, place_y, 0.1), (u1, place_y, base - 0.75), (u0, place_y, base - 0.75)]
            if turn:
                points = [(p[1], p[0], p[2]) for p in points]
            shell.quad(window_glass, *points)
            back = [(p[0] * (0.7 if turn else 0.92), p[1] * (0.92 if turn else 0.7), p[2]) for p in points]
            shell.quad(lobby, *back)


def roof_equipment(spot, width, depth, pick, main):
    """Cooling units, air handlers, a boiler exhaust and a plant room."""
    top = Shape("roof equipment")
    stacks = 3 if main else pick.choice((0, 0, 0, 1, 2))
    if not main and pick.random() < 0.5:
        spot = spot @ Matrix.Rotation(math.pi, 4, "Z")
    w, d = (width * 0.42, depth * 0.44) if main else (width * pick.uniform(0.2, 0.45), depth * pick.uniform(0.25, 0.5))
    px = -width * 0.12
    top.box(dark_steel, px - w / 2, px + w / 2, -d / 2, d / 2, 0, 4.6, 0.03)
    for index in range(26):
        z = 0.6 + index * 0.135
        for sign in (-1, 1):
            y = sign * d / 2
            top.box(steel, px - w / 2 + 0.4, px + w / 2 - 0.4, min(y, y + sign * 0.09), max(y, y + sign * 0.09), z, z + 0.05)
    for sign in (-1, 1):
        x = px + sign * w / 2
        for index in range(26):
            z = 0.6 + index * 0.135
            top.box(steel, min(x, x + sign * 0.09), max(x, x + sign * 0.09), -d / 2 + 0.4, d / 2 - 0.4, z, z + 0.05)
    for index in range(stacks):
        x = px - w * 0.3 + index * w * 0.2
        rise = (9.4 if main else pick.uniform(6.4, 8.0)) - index * 1.1
        top.tube(hot_steel, (x, 0, 4.6), (x, 0, rise), 0.42)
        top.tube(steel, (x, 0, 4.6), (x, 0, 5.0), 0.62)
        for ring in (6.2, 7.6):
            top.tube(dark_steel, (x, 0, min(ring, rise - 0.3)), (x, 0, min(ring, rise - 0.3) + 0.08), 0.46)
        top.tube(exhaust, (x, 0, rise), (x, 0, rise + 0.05), 0.38)
    ux = width * 0.3
    for index, y in enumerate((-depth * 0.27, 0.0, depth * 0.27)):
        top.box(warm_steel, ux - 2.0, ux + 2.0, y - 1.25, y + 1.25, 0.45, 2.7, 0.04)
        for side in range(9):
            sx = ux - 1.8 + side * 0.42
            top.box(dark_steel, sx, sx + 0.3, y - 1.3, y - 1.24, 0.75, 2.4)
        for fan in (-1, 1):
            top.tube(dark_steel, (ux + fan, y, 2.7), (ux + fan, y, 3.0), 0.78, 28)
            top.tube(exhaust, (ux + fan, y, 3.0), (ux + fan, y, 3.02), 0.68, 28)
            for blade in range(6):
                angle = math.pi * blade / 6
                dx, dy = math.cos(angle) * 0.72, math.sin(angle) * 0.72
                top.tube(steel, (ux + fan - dx, y - dy, 3.05), (ux + fan + dx, y + dy, 3.05), 0.025, 6)
        top.pipe(warm_steel, [(ux - 2.0, y, 1.2), (ux - 3.4, y, 1.2), (ux - 3.4, y * 0.3, 1.2), (px + w / 2, y * 0.3, 1.2)], 0.2)
    # A rail around the roof edge.
    x, y = width / 2 - 0.4, depth / 2 - 0.4
    for z in (1.6, 2.1):
        top.pipe(steel, [(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z), (-x, -y, z)], 0.03)
    for index in range(int(width / 1.5)):
        for sign in (-1, 1):
            u = -x + index * 1.5
            top.tube(steel, (u, sign * y, 0), (u, sign * y, 2.1), 0.025, 6)
    if main or pick.random() < 0.25:
        top.tube(steel, (px + w * 0.38, d * 0.3, 4.6), (px + w * 0.38, d * 0.3, 15.5), 0.09, 8, 0.03)
        top.tube(light("beacon", (1, 0.1, 0.05), 30), (px + w * 0.38, d * 0.3, 15.5), (px + w * 0.38, d * 0.3, 15.75), 0.09, 8)
    top.place(spot)


roof_stone = matte("stone", (0.42, 0.39, 0.35), 0.8, heat=0.3)


def far_city(count, seed, near, far, spread, tall):
    """Simple towers for the background. Their windows are a pattern in the material."""
    pick = random.Random(seed)

    def surface(tone, lit):
        nodes = Nodes("far")
        position = nodes.node("ShaderNodeNewGeometry")
        x, y, z = nodes.split(position.outputs["Position"])
        normal_x = nodes.math("ABSOLUTE", nodes.split(position.outputs["Normal"])[0])
        along = nodes.add(nodes.times(x, nodes.math("LESS_THAN", normal_x, 0.5)), nodes.times(y, nodes.math("GREATER_THAN", normal_x, 0.5)))
        u, v = nodes.math("DIVIDE", along, 2.6), nodes.math("DIVIDE", z, 3.6)
        cell = nodes.node("ShaderNodeCombineXYZ", {0: nodes.math("FLOOR", u), 1: nodes.math("FLOOR", v), 2: nodes.times(nodes.random(), 99)})
        chance = nodes.node("ShaderNodeTexWhiteNoise", {"Vector": cell.outputs[0]}).outputs["Value"]
        fu, fv = nodes.math("FRACT", u), nodes.math("FRACT", v)
        inside = nodes.times(
            nodes.times(nodes.math("GREATER_THAN", fu, 0.2), nodes.math("LESS_THAN", fu, 0.8)),
            nodes.times(nodes.math("GREATER_THAN", fv, 0.3), nodes.math("LESS_THAN", fv, 0.85)),
        )
        side = nodes.math("LESS_THAN", nodes.math("ABSOLUTE", nodes.split(position.outputs["Normal"])[2]), 0.5)
        inside = nodes.times(inside, side)
        if THERMAL:
            level = nodes.add(
                0.1, nodes.times(nodes.random(), 0.1), nodes.times(inside, nodes.ramp(chance, 0, 1, 0.02, 0.2)), nodes.times(nodes.noise(0.06), 0.08)
            )
            return nodes.finish(nodes.node("ShaderNodeEmission", {"Strength": level}))
        on = nodes.times(inside, nodes.math("LESS_THAN", chance, lit))
        shine = nodes.times(on, nodes.ramp(nodes.math("FRACT", nodes.times(chance, 71)), 0, 1, 0.08, 0.7))
        warm = nodes.mix(nodes.math("FRACT", nodes.times(chance, 133)), (1.0, 0.55, 0.24), (1.0, 0.84, 0.62))
        return nodes.finish(
            nodes.node(
                "ShaderNodeBsdfPrincipled",
                {"Base Color": (*tone, 1), "Roughness": 0.45, "Emission Color": warm, "Emission Strength": shine},
            )
        )

    surfaces = [surface((0.1, 0.1, 0.11), 0.2), surface((0.16, 0.13, 0.11), 0.26), surface((0.06, 0.075, 0.09), 0.32)]
    for _ in range(count):
        distance = near + (far - near) * pick.random() ** 0.8
        side = pick.uniform(-1, 1) * spread * (distance / far + 0.12)
        height = (10 + tall * pick.random() ** 3.2) * (0.75 + 0.5 * distance / far)
        w, d = pick.uniform(14, 34), pick.uniform(14, 34)
        tower = Shape("far tower")
        material = pick.choice(surfaces)
        tower.box(material, -w / 2, w / 2, -d / 2, d / 2, 0, height)
        if height > 45 and pick.random() < 0.55:
            step, rise = pick.uniform(0.28, 0.42), height * pick.uniform(1.05, 1.25)
            tower.box(material, -w * step, w * step, -d * step, d * step, height, rise)
            if pick.random() < 0.4:
                tower.tube(steel, (0, 0, rise), (0, 0, rise * 1.16), 0.7, 8, 0.1)
        tower.box(dark_steel, -w * 0.2, w * 0.15, -d * 0.2, d * 0.2, height, height + 3.4)
        tower.place(Matrix.Translation((side, distance, 0)) @ Matrix.Rotation(pick.choice((0, 0, 0.35, -0.2)), 4, "Z"))


# ── Building systems for the clear pictures ──────────────────────────────────


def systems(kind, spot, width, depth, floors, base):
    hot = glowing("system", (1.0, 0.16, 0.012))
    parts = Shape("system")
    height = base + floors * FLOOR
    if kind == "air":
        for level in range(floors):
            z = base + level * FLOOR + FLOOR - 0.75
            parts.box(hot, -width * 0.42, width * 0.42, -0.45, 0.45, z, z + 0.42, 0.04)
            for index in range(7):
                x = -width * 0.39 + index * width * 0.13
                parts.box(hot, x - 0.17, x + 0.17, -depth * 0.4, depth * 0.4, z + 0.05, z + 0.32, 0.03)
        parts.box(hot, width * 0.3 - 0.7, width * 0.3 + 0.7, -0.6, 0.6, base, height + 2.2, 0.05)
    if kind == "heat":
        for index in range(3):
            y = -depth * 0.28 + index * depth * 0.28
            parts.tube(hot, (-width * 0.36, y, 1.6), (-width * 0.02, y, 1.6), 1.35, 28)
            x = -width * 0.12 - width * 0.42 * 0.3 + index * width * 0.42 * 0.2
            parts.pipe(hot, [(-width * 0.05, y, 3.0), (-width * 0.05, y, 4.0), (x, 0, 4.0), (x, 0, height + 9)], 0.34)
    if kind == "power":
        parts.box(hot, width * 0.12, width * 0.4, -depth * 0.3, depth * 0.3, 0.3, 3.4, 0.05)
        for offset in (-0.5, 0, 0.5):
            parts.box(hot, width * 0.3 + offset - 0.12, width * 0.3 + offset + 0.12, -0.12, 0.12, 3.4, height + 0.4)
        for level in range(floors):
            z = base + level * FLOOR + 0.1
            parts.box(hot, width * 0.24, width * 0.36, -0.5, 0.5, z, z + 2.1, 0.03)
        for y in (-depth * 0.27, 0.0, depth * 0.27):
            parts.box(hot, width * 0.3 - 1.9, width * 0.3 + 1.9, y - 1.15, y + 1.15, height + 0.7, height + 2.8, 0.05)
    if kind == "steam":
        for side in (-1, 1):
            for index in range(0, 9, 2):
                x = -width * 0.44 + index * width * 0.11
                y = side * (depth / 2 - 0.6)
                parts.pipe(hot, [(-width * 0.2, 0, 1.4), (x, 0, 1.4), (x, y, 1.4), (x, y, height - 1.2)], 0.11)
                for level in range(floors):
                    z = base + level * FLOOR + 0.2
                    parts.box(hot, x - 1.0, x + 1.0, y - 0.09, y + 0.09, z, z + 0.62, 0.03)
    parts.place(spot)


# ── The picture ──────────────────────────────────────────────────────────────


def sky():
    world = bpy.data.worlds.new("sky")
    scene.world = world
    world.use_nodes = True
    nodes = Nodes.__new__(Nodes)
    nodes.tree = world.node_tree
    nodes.tree.nodes.clear()
    direction = nodes.coords("Generated")
    x, y, z = nodes.split(direction)
    up = nodes.math("MAXIMUM", z, 0.0)
    if THERMAL:
        value = nodes.ramp(up, 0.0, 0.35, 0.085, 0.015)
        output = nodes.node("ShaderNodeBackground", {"Color": (1, 1, 1, 1), "Strength": value})
    else:
        gradient = nodes.node("ShaderNodeValToRGB", {0: up})
        stops = [
            (0.0, (0.4, 0.2, 0.12)),
            (0.03, (0.27, 0.17, 0.145)),
            (0.085, (0.1, 0.11, 0.145)),
            (0.2, (0.036, 0.052, 0.082)),
            (0.5, (0.012, 0.02, 0.037)),
            (1.0, (0.007, 0.013, 0.03)),
        ]
        ramp = gradient.color_ramp
        while len(ramp.elements) < len(stops):
            ramp.elements.new(0.5)
        for element, (place_at, color) in zip(ramp.elements, stops):
            element.position = place_at
            element.color = (*color, 1)
        # The sun went down on the left side.
        side = nodes.ramp(x, -0.9, 0.9, 1.25, 0.6)
        flat = nodes.node("ShaderNodeCombineXYZ", {0: nodes.math("DIVIDE", x, nodes.add(up, 0.12)), 1: nodes.math("DIVIDE", y, nodes.add(up, 0.12)), 2: 0.0})
        cloud = nodes.ramp(nodes.noise(0.55, 9, flat.outputs[0], (0.55, 1.5, 1)), 0.45, 0.62)
        shade = nodes.mix(nodes.times(cloud, 0.6), gradient.outputs[0], (0.022, 0.026, 0.036))
        lit = nodes.mix(nodes.times(cloud, nodes.ramp(up, 0.02, 0.2, 0.75, 0.0)), shade, (0.3, 0.135, 0.09))
        output = nodes.node("ShaderNodeBackground", {"Color": lit, "Strength": nodes.times(side, 1.0)})
    nodes.node("ShaderNodeOutputWorld", {0: output.outputs[0]})


def camera(position, target, lens, shift=(0.0, 0.0)):
    data = bpy.data.cameras.new("camera")
    data.lens = lens
    data.sensor_fit = "HORIZONTAL"
    data.shift_x, data.shift_y = shift
    data.clip_end = 6000
    item = bpy.data.objects.new("camera", data)
    item.location = position
    item.rotation_euler = (Vector(target) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(item)
    scene.camera = item


def lamp_object(kind, name, energy, color, location=(0, 0, 0), rotation=(0, 0, 0), size=1.0):
    if THERMAL:
        return
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.color = color
    if kind == "AREA":
        data.size = size
    if kind == "SUN":
        data.angle = 0.12
    item = bpy.data.objects.new(name, data)
    item.location = location
    item.rotation_euler = Euler(rotation)
    scene.collection.objects.link(item)


def city_blocks():
    """A street grid with full buildings near the camera and simple towers behind them."""
    pick = random.Random(21)
    block_x, block_y = 58, 64
    walls = [(brick, "brick"), (pale, "grid"), (panel, "curtain"), (concrete, "brick"), (pale, "brick"), (panel, "curtain"), (dark_brick, "brick")]
    for row in range(-2, 7):
        for column in range(-5, 6):
            if row == 0 and column == 0:
                continue
            x, y = column * block_x, row * block_y
            # The camera looks between these blocks, so they stay below its line of sight.
            if row < 0:
                floors = pick.randint(2, 5)
            elif row == 0:
                floors = pick.randint(5, 9)
            else:
                floors = pick.randint(5, 9 + row * 2)
            material, style = pick.choice(walls)
            wide, deep = pick.randint(9, 13), pick.randint(9, 13)
            building((x + pick.uniform(-2, 2), y + pick.uniform(-2, 2), 0), wide, deep, floors, material, style, 0, 4.8, True, row * 100 + column)
    ground = Shape("ground")
    ground.box(asphalt, -1500, 1500, -400, 3200, -0.4, 0)
    for row in range(-3, 8):
        for column in range(-6, 7):
            x, y = column * block_x, row * block_y
            ground.box(paving, x - 23, x + 23, y - 24, y + 24, 0, 0.16)
    ground.place()
    posts = Shape("lights")
    bulb = light("street light", (1.0, 0.6, 0.28), 90, heat=0.5)
    white = light("head lamp", (1.0, 0.9, 0.75), 60, heat=0.5)
    red = light("tail lamp", (1.0, 0.05, 0.02), 25, heat=0.45)
    car_paint = matte("car", (0.05, 0.05, 0.055), 0.25, 0.5, 0.1, 0.001, heat=0.4, spread=0.2)
    for column in range(-5, 6):
        for sign in (-1, 1):
            x = (column + 0.5) * block_x + sign * 6.6
            for index in range(24):
                y = -170 + index * 26
                posts.tube(dark_steel, (x, y, 0), (x, y, 8), 0.08, 6)
                posts.box(bulb, x - sign * 1.4 - 0.35, x - sign * 1.4 + 0.35, y - 0.12, y + 0.12, 7.9, 8.0)
                if index % 2 == 0 and abs(column) < 4:
                    lamp_object("POINT", "pool", 1300, (1.0, 0.58, 0.28), (x - sign * 1.4, y, 7.4))
            for _ in range(26):
                y = pick.uniform(-170, 440)
                cx = (column + 0.5) * block_x + sign * pick.choice((1.7, 4.4))
                posts.box(car_paint, cx - 0.9, cx + 0.9, y - 2.2, y + 2.2, 0.3, 1.0, 0.12)
                posts.box(car_paint, cx - 0.78, cx + 0.78, y - 1.2, y + 1.3, 0.95, 1.5, 0.15)
                front = -1 if sign < 0 else 1
                for side in (-0.62, 0.62):
                    for end, lamp_material in ((front, white), (-front, red)):
                        ly = y + end * 2.22
                        posts.box(lamp_material, cx + side - 0.16, cx + side + 0.16, ly - 0.03, ly + 0.03, 0.62, 0.8)
    posts.place()


main_wall = wall("main wall", (0.4, 0.385, 0.36), 0.05, leaks=1.15)
concrete = wall("concrete", (0.36, 0.345, 0.32))
brick = wall("brick", (0.15, 0.072, 0.05), 0.03)
dark_brick = wall("dark brick", (0.09, 0.05, 0.04), 0.03)
pale = wall("pale", (0.36, 0.35, 0.34), 0.02)
panel = wall("panel", (0.05, 0.06, 0.07), 0.0, 0.3)

sky()
WIDE, DEEP, FLOORS, BASE = 8, 6, 19, 5.6
spot, height = building((0, 0, 0), WIDE, DEEP, FLOORS, main_wall, "grid", 0.0, BASE, True, 3, True)

if args.shot.startswith("hero"):
    city_blocks()
    far_city(900, 5, 460, 2600, 2100, 150)

if args.shot == "story":
    plate = Shape("ground")
    nodes = Nodes("plate")
    x, y, _ = nodes.split(nodes.world())
    radius = nodes.math("SQRT", nodes.add(nodes.times(x, x), nodes.times(y, y)))
    lines = nodes.math("LESS_THAN", nodes.math("FRACT", nodes.math("DIVIDE", nodes.add(x, 0.0), 6.0)), 0.012)
    cross = nodes.math("LESS_THAN", nodes.math("FRACT", nodes.math("DIVIDE", nodes.add(y, 0.0), 6.0)), 0.012)
    tone = nodes.mix(nodes.math("MAXIMUM", lines, cross), (0.05, 0.058, 0.063), (0.012, 0.014, 0.016))
    ground = nodes.node("ShaderNodeBsdfPrincipled", {"Base Color": tone, "Roughness": 0.42})
    hole = nodes.node("ShaderNodeBsdfTransparent")
    share = nodes.ramp(radius, 24, 46, 1, 0)
    plate.box(nodes.finish(nodes.node("ShaderNodeMixShader", {0: share, 1: hole.outputs[0], 2: ground.outputs[0]})), -60, 60, -60, 60, -0.1, 0)
    plate.place()
    lamp_object("AREA", "key", 60000, (1.0, 0.62, 0.38), (-90, 10, 70), (math.radians(60), 0, math.radians(-96)), 30)
    lamp_object("AREA", "side", 42000, (0.55, 0.72, 1.0), (60, -90, 90), (math.radians(52), 0, math.radians(34)), 50)
    if XRAY:
        systems(XRAY, spot, WIDE * BAY, DEEP * BAY, FLOORS, BASE)

lamp_object("SUN", "evening", 0.35, (1.0, 0.5, 0.25), rotation=(math.radians(84), 0, math.radians(-62)))
lamp_object("SUN", "sky fill", 0.1, (0.5, 0.68, 1.0), rotation=(math.radians(38), 0, math.radians(35)))

width, depth = WIDE * BAY, DEEP * BAY
if args.shot == "hero":
    camera((-74, -205, 47), (0, 0, 70), 58)
elif args.shot == "hero-phone":
    camera((-74, -205, 47), (0, 0, 73), 122)
elif args.shot == "story":
    camera((-98, -122, 100), (0, 0, 42), 74)

if args.mode == "depth":
    nodes = Nodes("depth")
    distance = nodes.node("ShaderNodeCameraData").outputs["View Distance"]
    # 0 at 150 m, 1 at 2,500 m, with more steps for the near part.
    value = nodes.math("POWER", nodes.ramp(distance, 150, 2500), 0.5)
    override = nodes.finish(nodes.node("ShaderNodeEmission", {"Color": (1, 1, 1, 1), "Strength": value}))
    scene.view_layers[0].material_override = override

DATA = THERMAL or args.mode == "depth"
scene.render.engine = "CYCLES"
cycles = scene.cycles
cycles.device = "CPU"
cycles.samples = args.samples
cycles.use_denoising = True
cycles.denoiser = "OPENIMAGEDENOISE"
cycles.use_adaptive_sampling = True
cycles.adaptive_threshold = 0.02
cycles.max_bounces = 6
cycles.diffuse_bounces = 2
cycles.glossy_bounces = 3
# A line of sight through the clear building goes through many walls and floors.
cycles.transparent_max_bounces = 96 if XRAY else 12
cycles.sample_clamp_indirect = 4
wide, tall = (int(value) for value in args.size.split("x"))
scene.render.resolution_x, scene.render.resolution_y = wide, tall
scene.render.film_transparent = args.shot == "story" or DATA
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "Raw" if DATA else "AgX"
if not DATA:
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.9
scene.render.filepath = os.path.abspath(args.out)
bpy.ops.render.render(write_still=True)
