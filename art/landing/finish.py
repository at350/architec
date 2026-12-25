"""Make the files for the web page from the pictures of scene.py.

    python finish.py <folder with the pictures> <public/landing>
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

source, target = Path(sys.argv[1]), Path(sys.argv[2])
target.mkdir(parents=True, exist_ok=True)


def load(name):
    return Image.open(source / f"{name}.png").convert("RGBA")


def values(image):
    return np.asarray(image, dtype=np.float32) / 255


def picture(array):
    return Image.fromarray((np.clip(array, 0, 1) * 255 + 0.5).astype(np.uint8))


def glow(image, sizes, strength, start):
    """Soft light around the bright parts, as in a camera lens."""
    color = values(image.convert("RGB"))
    bright = np.clip((color.max(axis=2, keepdims=True) - start) / (1 - start), 0, 1) ** 1.5 * color
    small = picture(bright).resize((image.width // 4, image.height // 4), Image.BOX)
    total = np.zeros_like(color)
    for size in sizes:
        soft = small.filter(ImageFilter.GaussianBlur(size * image.width / 9600))
        total += values(soft.resize(image.size, Image.BICUBIC))
    return total * strength / len(sizes)


def save(image, name, quality):
    image.save(target / f"{name}.webp", quality=quality, method=6)


for suffix in ("", "-phone"):
    photo = load(f"photo{suffix}")
    depth = values(load(f"depth{suffix}").resize(photo.size, Image.LANCZOS))
    solid = depth[..., 3:4]
    far = depth[..., :1] * solid
    color = values(photo.convert("RGB"))
    rows = np.linspace(0, 1, photo.height, dtype=np.float32)[:, None, None]
    # Evening haze: it is warm near the horizon and hides the far towers a little.
    haze = np.array([0.33, 0.235, 0.235], np.float32) * np.clip(1.15 - np.abs(rows - 0.6) * 1.2, 0.5, 1.1)
    amount = np.clip((far - 0.3) * 0.8, 0, 0.5) * solid
    color = color * (1 - amount) + haze * amount
    color = 1 - (1 - color) * (1 - glow(picture(color), (10, 40, 130), 0.75, 0.62))
    color = np.clip((color - 0.035) / 0.93, 0, 1) ** 1.06
    grain = np.random.default_rng(3).normal(0, 0.007, color.shape[:2])[..., None]
    save(picture(color + grain), f"city{suffix}", 80)

    small = (photo.width // 2, photo.height // 2)
    heat = values(load(f"thermal{suffix}"))
    level = (heat[..., 0] * heat[..., 3])
    # Red: temperature. Green: buildings in front of the sky. Blue: near is 1, far is 0.
    data = np.stack([level, heat[..., 3], (1 - far[..., 0]) * solid[..., 0]], axis=2)
    save(picture(data).resize((photo.width * 2 // 3, photo.height * 2 // 3), Image.LANCZOS), f"data{suffix}", 88)

for name in ("solid", "air", "heat", "power", "steam"):
    image = load(f"story-{name}")
    ink = Image.new("RGBA", image.size, (18, 24, 27, 255))
    ink.alpha_composite(image)
    color = values(ink.convert("RGB"))
    if name != "solid":
        # The render makes bright orange almost white. Bring the color of the accent back.
        hot = np.clip((color[..., :1] - color[..., 2:]) * 2.6 - 0.15, 0, 1)
        level = color.max(axis=2, keepdims=True)
        orange = np.concatenate([level * 1.05, level**2 * 0.56, level**3 * 0.3], axis=2)
        color = color * (1 - hot) + orange * hot
    light = glow(picture(color), (12, 50, 170), 0.9 if name != "solid" else 0.4, 0.5)
    color = 1 - (1 - color) * (1 - light)
    # The ground becomes the color of the page before the edge of the picture. The page shows the
    # lighter of the two colors, so a color that is a little darker than the page has no visible edge.
    page = np.array([17, 23, 26], np.float32) / 255
    rows, columns = np.mgrid[-1 : 1 : color.shape[0] * 1j, -1 : 1 : color.shape[1] * 1j]
    fade = np.clip((np.hypot(rows, columns) - 0.5) / 0.48, 0, 1)[..., None]
    color = color + (page - color) * fade**2 * (3 - 2 * fade)
    save(picture(np.maximum(color, page)), f"building-{name}", 82)
