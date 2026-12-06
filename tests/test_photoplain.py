from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image, PngImagePlugin

export_png = run_path(str(Path(__file__).resolve().parents[1] / "PhotoPlain.pyw"))["export_png"]


class PhotoPlainTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def test_rebuilds_png_pixels_without_text_exif_or_profile(self):
        source = self.folder / "original.png"
        target = self.folder / "clean.png"
        tags = PngImagePlugin.PngInfo()
        tags.add_text("Author", "Demo")
        tags.add_itxt("XML:com.adobe.xmp", "<demo/>")
        exif = Image.Exif()
        exif[315] = "Demo"
        Image.new("RGBA", (2, 1), (40, 120, 180, 177)).save(
            source, pnginfo=tags, exif=exif, icc_profile=b"demo"
        )
        before = source.read_bytes()
        export_png(source, target)
        self.assertEqual(source.read_bytes(), before)
        with Image.open(target) as image:
            self.assertEqual(image.getpixel((1, 0)), (40, 120, 180, 177))
            self.assertEqual(image.info, {})
            self.assertFalse(image.getexif())

    def test_applies_exif_orientation_without_retaining_tag(self):
        source = self.folder / "portrait.jpg"
        target = self.folder / "clean.png"
        exif = Image.Exif()
        exif[274] = 6
        Image.new("RGB", (3, 2)).save(source, exif=exif)
        export_png(source, target)
        with Image.open(target) as image:
            self.assertEqual(image.size, (2, 3))
            self.assertFalse(image.getexif())

    def test_refuses_to_replace_an_existing_file(self):
        source = self.folder / "original.png"
        target = self.folder / "existing.png"
        Image.new("RGB", (1, 1)).save(source)
        target.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            export_png(source, target)
        self.assertEqual(target.read_bytes(), b"existing")
        self.assertEqual(sorted(self.folder.iterdir()), sorted((source, target)))

    def test_refuses_animated_input(self):
        source = self.folder / "animated.png"
        target = self.folder / "clean.png"
        Image.new("RGB", (2, 2), "red").save(
            source, save_all=True, append_images=[Image.new("RGB", (2, 2), "blue")]
        )
        with self.assertRaises(ValueError):
            export_png(source, target)
        self.assertFalse(target.exists())
