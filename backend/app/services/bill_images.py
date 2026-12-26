"""Change bill photos that Claude cannot read as they are."""
from __future__ import annotations

import io
from threading import Lock

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

register_heif_opener()

READABLE_TYPES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
# Claude accepts 10 MB for each image after base64, which makes a file one third larger.
MAX_IMAGE_BYTES = 7_000_000
# Claude makes larger images smaller, so more pixels give no more detail.
MAX_SIDE_PIXELS = 2576
# A small file can expand to gigabytes. The largest usual phone photo has 50 million pixels.
MAX_PIXELS = 64_000_000
ORIENTATION_TAG = 0x0112

# A large photo needs more than 100 MB of memory while it changes, so change one at a time.
_one_at_a_time = Lock()


def prepare_image(content: bytes) -> tuple[bytes, str]:
    """Return an image that Claude accepts, and its type. A usual image does not change."""
    with Image.open(io.BytesIO(content)) as image:
        mime_type = READABLE_TYPES.get(image.format or "")
        # Phones save a turned photo with a note about its direction. Turn the image itself.
        is_turned = image.getexif().get(ORIENTATION_TAG, 1) != 1
        if mime_type and len(content) <= MAX_IMAGE_BYTES and not is_turned:
            return content, mime_type
        if image.width * image.height > MAX_PIXELS:
            raise ValueError("The image has too many pixels.")
        with _one_at_a_time:
            upright = ImageOps.exif_transpose(image).convert("RGB")
            upright.thumbnail((MAX_SIDE_PIXELS, MAX_SIDE_PIXELS))
            output = io.BytesIO()
            upright.save(output, "JPEG", quality=92)
    return output.getvalue(), "image/jpeg"
