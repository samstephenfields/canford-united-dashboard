import tempfile
import unittest
from pathlib import Path
from PIL import Image
from scripts.prepare_deployment import prepare

class DeploymentAssetsTest(unittest.TestCase):
    def test_hashes_and_lossless_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "public"
            assets = source / "assets"
            assets.mkdir(parents=True)
            (assets / "app.js").write_text("const x = 1;")
            (assets / "styles.css").write_text("body{}")
            Image.new("RGBA", (32, 32), (12, 34, 56, 78)).save(assets / "crest.png")
            html = '<link href="assets/styles.css?v=old"><script src="assets/app.js"></script><img src="assets/crest.png">'
            (source / "index.html").write_text(html)
            destination = Path(tmp) / "dist"
            prepare(source, destination)
            first = (destination / "index.html").read_text()
            self.assertRegex(first, r"app\.js\?v=[0-9a-f]{12}")
            self.assertRegex(first, r"styles\.css\?v=[0-9a-f]{12}")
            self.assertRegex(first, r"crest\.png\?v=[0-9a-f]{12}")
            self.assertEqual((source / "index.html").read_text(), html)
            self.assertLessEqual((destination / "assets/crest.png").stat().st_size, (assets / "crest.png").stat().st_size)
            with Image.open(destination / "assets/crest.png") as optimized:
                self.assertEqual(optimized.convert("RGBA").getpixel((0, 0)), (12, 34, 56, 78))
            prepare(source, destination)
            self.assertEqual(first, (destination / "index.html").read_text())
            (assets / "app.js").write_text("const x = 2;")
            prepare(source, destination)
            self.assertNotEqual(first, (destination / "index.html").read_text())
