"""Check the deployed entry points, without rejecting cached historical modules."""
import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
RUNTIME = json.loads((ROOT / "runtime-manifest.json").read_text())
SHARED = RUNTIME["symlinks"]["assets"].removesuffix("/assets")


class OriginAssetsTest(unittest.TestCase):
    def test_shared_files_are_all_in_the_origin_manifest(self):
        origin = json.loads((ROOT / "origin-asset-manifest.json").read_text())
        expected = {path: item for path, item in RUNTIME["files"].items()
                    if path.startswith(SHARED + "/")}
        self.assertEqual(origin["files"], expected)
        self.assertEqual(origin["bytes"], sum(item["bytes"] for item in expected.values()))
        self.assertNotIn("cdn_base_retained", origin)

    def test_current_pages_and_imports_use_local_media(self):
        pending = {name for name in RUNTIME["files"] if name.endswith(".html")}
        visited = set()
        media = set()
        while pending:
            name = pending.pop()
            visited.add(name)
            self.assertIn(name, RUNTIME["files"])
            text = (ROOT / name).read_text()
            self.assertNotIn("assets.shouyulove.cn", text, name)
            # Static imports, lazy chunks, workers and module preloads use these URLs.
            for asset in re.findall(r"""["'` ](?:/assets/|\./)([\w.-]+\.js)["'`]""", text):
                module = RUNTIME["symlinks"]["assets"] + "/" + asset
                if module not in visited:
                    pending.add(module)
            for path in re.findall(r'/' + re.escape(SHARED) + r'/[\w.,/-]+', text):
                if path.endswith((".mp3", ".glb", ".3dl", ".3DL", ".ktx2", ".webp", ".jpg", ".png")):
                    self.assertIn(path[1:], RUNTIME["files"], name)
                    media.add(path)
        for extension in (".mp3", ".glb", ".png"):
            self.assertTrue(any(path.endswith(extension) for path in media), extension)
