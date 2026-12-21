"""Regression checks for the published HTML, fonts and responsive icon cache."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup
from fontTools.ttLib import TTFont
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_home
import home_icons


class PublishedHomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = {page: (ROOT / page).read_text(encoding="utf-8")
                     for page in ("index.html", "portfolio/index.html")}
        cls.manifest = json.loads((ROOT / "runtime-manifest.json").read_text())["files"]

    def asset(self, url):
        path = (ROOT / url.lstrip("/")).resolve()
        raw = path.read_bytes()
        record = self.manifest[path.relative_to(ROOT).as_posix()]
        self.assertEqual(hashlib.sha256(raw).hexdigest(), record["sha256"])
        return raw

    def test_compressed_responses_match_both_pages(self):
        for name in self.pages:
            compressed = self.asset(name + ".gz")
            self.assertEqual(gzip.decompress(compressed), self.asset(name))
            self.assertEqual(compressed[4:8], bytes(4))  # no build timestamp

    def test_hero_and_directory_use_their_own_preloads(self):
        usage = build_home.font_usage(self.pages)
        for name, text in self.pages.items():
            loaded = re.findall(r'<link rel="preload" as="font"[^>]*href="([^"]+)"', text)
            families = dict(re.findall(r"@font-face\{font-family:(\w+);[^}]+?src:url\(([^)]+)\)", text))
            hero = name == "index.html"
            expected = [url for key, url in families.items() if key.startswith("Hero") == hero]
            self.assertEqual(len(loaded), 3)
            self.assertCountEqual(loaded, expected)
            self.assertEqual(set(families), set(usage if hero else build_home.FONTS))
            if hero:
                self.assertLess(sum(len(self.asset(url)) for url in loaded), 16000)
            for key, url in families.items():
                with TTFont(io.BytesIO(self.asset(url))) as font:
                    missing = {ord(char) for char in usage[key] if ord(char) > 32} - font.getBestCmap().keys()
                    self.assertFalse(missing, (key, missing))

    def test_responsive_icons_are_valid_and_cover_both_pages(self):
        index = json.loads(build_home.ICON_INDEX.read_text())["icons"]
        projects = json.loads((ROOT / "portfolio/projects.json").read_text())
        self.assertEqual(set(index), set(projects))
        for name, text in self.pages.items():
            icons = BeautifulSoup(text, "html.parser").select("img.tile-icon")
            self.assertEqual(len(icons), len(projects))
            for icon in icons:
                pid = icon.find_parent("li").select_one("h3")["id"].removeprefix("work-")
                self.assertEqual(icon["loading"], "lazy")
                self.assertIn("100px" if name == "index.html" else "80px", icon["sizes"])
                images = {int(k[:-1]): path for path, k in
                          (part.split() for part in icon["srcset"].split(","))}
                self.assertEqual(sorted(images), [160, 224, 320])
                self.assertEqual(icon["src"], images[320])
                self.assertEqual(index[pid]["master"], hashlib.sha256(build_home.icon_master(pid).read_bytes()).hexdigest())
                for size, path in images.items():
                    data = self.asset(path)
                    self.assertEqual(index[pid][str(size)], hashlib.sha256(data).hexdigest())
                    with Image.open(io.BytesIO(data)) as img:
                        self.assertEqual((img.format, img.size, img.mode), ("WEBP", (size, size), "RGBA"))


class IconCacheTests(unittest.TestCase):
    def test_file_loss_corruption_and_master_changes(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(home_icons, "encode") as encode:
            encode.side_effect = lambda source, size: source + str(size).encode()
            root = Path(directory)
            images, record = home_icons.render("tree", b"v1", root, {})
            self.assertEqual(encode.call_count, 3)
            for url, data in images.values():
                (root / Path(url).name).write_bytes(data)
            encode.reset_mock()
            self.assertEqual(home_icons.render("tree", b"v1", root, record), (images, record))
            encode.assert_not_called()
            (root / Path(images[160][0]).name).write_bytes(b"corrupt")
            (root / Path(images[224][0]).name).unlink()
            self.assertEqual(home_icons.render("tree", b"v1", root, record), (images, record))
            self.assertEqual([args.args[1] for args in encode.call_args_list], [160, 224])
            encode.reset_mock()
            changed, _ = home_icons.render("tree", b"v2", root, record)
            self.assertNotEqual(changed[320][0], images[320][0])
            self.assertEqual(encode.call_count, 3)

    def test_encoder_change_or_incomplete_index_is_a_miss(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "index.json"
            self.assertEqual(home_icons.load_index(path), {})
            icons = {"tree": {"master": "digest"}}
            home_icons.save_index(path, icons)
            self.assertEqual(home_icons.load_index(path), icons)
            with patch.object(home_icons, "ENCODER", "another recipe"):
                self.assertEqual(home_icons.load_index(path), {})
            path.write_text("{")
            self.assertEqual(home_icons.load_index(path), {})
