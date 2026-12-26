import io
import unittest
from unittest import mock

from PIL import Image

from backend.app.services import bill_images
from backend.app.services.bill_images import ORIENTATION_TAG, prepare_image


def picture(file_format: str, size: tuple[int, int] = (300, 200), **options) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", size, "white").save(output, file_format, **options)
    return output.getvalue()


class BillImageTest(unittest.TestCase):
    def test_usual_images_do_not_change(self) -> None:
        for file_format, mime_type in {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}.items():
            with self.subTest(file_format=file_format):
                content = picture(file_format)
                self.assertEqual(prepare_image(content), (content, mime_type))

    def test_iphone_photo_becomes_a_jpeg(self) -> None:
        content, mime_type = prepare_image(picture("HEIF"))
        self.assertEqual(mime_type, "image/jpeg")
        self.assertEqual(Image.open(io.BytesIO(content)).size, (300, 200))

    def test_large_file_becomes_smaller(self) -> None:
        with mock.patch.object(bill_images, "MAX_IMAGE_BYTES", 10):
            content, _ = prepare_image(picture("PNG", (4000, 2000)))
        self.assertEqual(Image.open(io.BytesIO(content)).size, (2576, 1288))

    def test_turned_photo_becomes_upright(self) -> None:
        exif = Image.Exif()
        exif[ORIENTATION_TAG] = 6
        content, _ = prepare_image(picture("JPEG", exif=exif))
        self.assertEqual(Image.open(io.BytesIO(content)).size, (200, 300))

    def test_too_many_pixels_are_refused(self) -> None:
        with mock.patch.object(bill_images, "MAX_PIXELS", 1000), self.assertRaises(ValueError):
            prepare_image(picture("HEIF"))


if __name__ == "__main__":
    unittest.main()
