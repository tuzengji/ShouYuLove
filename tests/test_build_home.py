import json
import re
import sys
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_home
import icon_riso
import icon_style
import legacy_pages
import sketch


class NextPagesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parse_content, cls.constants = build_home.shared_build()
        cls.content = parse_content((ROOT / "content-source.md").read_text(encoding="utf-8"))
        cls.home = build_home.home_page(cls.content, cls.constants)
        cls.portfolio = build_home.portfolio_page(cls.content, cls.constants)
        cls.addresses = [entry["url"] for project in cls.content["projects"] for entry in (project["entries"] or [project])]

    def links(self, document):
        return re.findall(r'<a class="(?:tile|entry)[^"]*"[^>]*? href="([^"]+)"', document)

    def test_every_project_keeps_its_approved_address(self):
        self.assertCountEqual(self.links(self.home), self.addresses)
        self.assertCountEqual(self.links(self.portfolio), self.addresses)

    def test_home_categories_follow_the_home_order(self):
        positions = [self.home.index(f'<span class="scribbled">{category}<') for category in build_home.HOME_ORDER]
        self.assertEqual(positions, sorted(positions))

    def test_project_neighbors_and_credits_on_both_pages(self):
        for document in (self.home, self.portfolio):
            page = BeautifulSoup(document, "html.parser")
            for category, ids, project, designer in (
                ("核心创意", ["tree", "shouxiaoyu"], "tree", "朱星晔"),
                ("手语游戏", ["storychain", "naimahjong"], "naimahjong", "王宁静"),
            ):
                heading, = page.select("#work-" + project)
                section = heading.find_parent("section")
                self.assertEqual(section.select_one(".scribbled").get_text(), category)
                works = [item["id"].removeprefix("work-") for item in section.select("h3[id]")]
                first = works.index(ids[0])
                self.assertEqual(works[first:first + 2], ids)
                self.assertEqual(heading.find_parent("li").select_one(".tile-by").get_text(), "设计者：" + designer)

    def test_portfolio_follows_the_source_order_and_credit_rules(self):
        positions = [self.portfolio.index(f'<span class="scribbled">{category}<') for category in self.content["portfolio"]["order"]]
        self.assertEqual(positions, sorted(positions))
        other = self.portfolio[self.portfolio.index('id="portfolio-secondary"'):]
        shown = [p for p in self.content["projects"] if p["category"] == "其他作品" and p["show_portfolio_credit"]]
        self.assertEqual(other.count("设计者："), len(shown))

    def test_portfolio_headings_carry_no_category_notes(self):
        for note in (self.content["core"], self.content["games"], self.content["internal"], self.content["other"]):
            self.assertNotIn(note, self.portfolio)
            self.assertIn(note, self.home)

    def test_portfolio_keeps_click_tracking_and_shortcut_hooks(self):
        tracked = re.findall(r'class="[^"]*portfolio-link[^"]*"[^>]*data-project="([^"]+)"', self.portfolio)
        self.assertEqual(len(tracked), len(self.addresses))
        self.assertEqual(set(tracked), {project["id"] for project in self.content["projects"]})
        for hook in ['<main id="portfolio">', 'id="syl-home-shortcut"', "/assets/home-shortcut.", "/assets/portfolio-clicks.",
                     'class="portfolio-header wrap"', '<a href="/">']:
            self.assertIn(hook, self.portfolio)

    def test_click_catalog_covers_the_published_projects(self):
        catalog = json.loads((ROOT / "portfolio/projects.json").read_text(encoding="utf-8"))
        self.assertEqual(catalog, {p["id"]: p["title"] for p in self.content["projects"]})

    def test_moving_one_project_preserves_its_former_peers(self):
        categories = {p["id"]: p["category"] for p in self.content["projects"]}
        source = [{"slug": 2, "projectType": 4}, {"slug": 3, "projectType": 4},
                  "skull", "naimahjong", "手语游戏"]
        # Exercise a split even if both works currently belong to the same category.
        moved = {**categories, "naimahjong": "其他作品"}
        data = json.loads(legacy_pages.update_categories(json.dumps(source), moved))
        self.assertEqual([data[item["projectType"]] for item in data[:2]], ["手语游戏", "其他作品"])
        restored = json.loads(legacy_pages.update_categories(json.dumps(data), categories))
        self.assertEqual([restored[item["projectType"]] for item in restored[:2]], ["手语游戏", "手语游戏"])
        for name in ("skull", "naimahjong"):
            payload = json.loads((ROOT / "projects" / name / "_payload.json").read_text(encoding="utf-8"))
            entries = [item for item in payload if isinstance(item, dict) and "projectType" in item]
            self.assertEqual([payload[item["projectType"]] for item in entries], [categories[name]])

    def test_copy_comes_from_the_source(self):
        text = re.sub(r"<[^>]+>", "", re.sub(r"<(script|style)\b.*?</\1>", "", self.home, flags=re.S))
        for passage in [self.content["identity"], self.content["series"], self.content["dream"],
                        self.content["vision"], *self.content["boundaries"], *self.content["members"]]:
            self.assertIn(passage, text)

    def test_text_is_covered_by_the_body_typeface(self):
        if not (build_home.FONT_SOURCE / build_home.FONTS["SylSans"][0]).is_file():
            self.skipTest("font sources are kept outside Git")
        self.assertEqual(build_home.uncovered(self.home), [])
        self.assertEqual(build_home.uncovered(self.portfolio), [])

    def test_pages_are_flat_drawings_without_webgl(self):
        for document in (self.home, self.portfolio):
            self.assertNotIn("<canvas", document)
            self.assertNotIn("getContext", document)
        for slot in ['id="heart-from"', 'id="heart-to"', 'id="spark"']:
            self.assertIn(slot, self.home)

    def test_every_work_shows_its_printed_drawing_without_a_paper_scrap(self):
        for document in (self.home, self.portfolio):
            for project in self.content["projects"]:
                self.assertIn(build_home.icon_art(project["id"])[0], document)
            self.assertNotIn("--paper-scrap", document)
        self.assertNotIn("-square.", self.home)

    def test_icons_are_shown_in_the_riso_print(self):
        for project in self.content["projects"]:
            shown = build_home.icon_master(project["id"])
            self.assertEqual(shown.parent.name, icon_riso.SET)
            printed = shown.with_suffix(".svg").read_text(encoding="utf-8")
            self.assertEqual(printed, icon_riso.drawing(project["id"]) + "\n", project["id"])
            self.assertNotIn(icon_style.INK, printed.lower())
        for document in (self.home, self.portfolio):
            for button in re.findall(r'<a class="entry.*?</a>', document, re.S):
                self.assertNotIn(icon_style.INK, button.lower())
                self.assertIn("mix-blend-mode:multiply", button)

    def test_tab_icons_use_the_simplified_riso_print(self):
        import legacy_pages
        printed = (ROOT / "project-logos" / icon_riso.SET / (icon_riso.BRAND_TAB + ".svg")).read_text(encoding="utf-8")
        self.assertEqual(printed, icon_riso.tab(legacy_pages.BRAND_MARK.read_text(encoding="utf-8")) + "\n")
        self.assertIn("mix-blend-mode:multiply", printed)  # the slip stays
        self.assertNotIn("<filter", printed)  # the grain goes
        self.assertNotIn(icon_style.INK, printed.lower())
        favicon = "/" + legacy_pages.brand()["favicon"][0]
        for document in (self.home, self.portfolio):
            self.assertIn(f'rel="icon" type="image/png" sizes="64x64" href="{favicon}"', document)

    def test_drawings_are_reproducible_and_every_frame_is_referenced(self):
        paths = build_home.brand_paths()
        first = sketch.drawings(paths)
        self.assertEqual(first, sketch.drawings(paths))
        defined = set(re.findall(r'id="(sk-[a-z0-9-]+)"', first))
        used = set(re.findall(r'href="#(sk-[a-z0-9-]+)"', self.home))
        self.assertTrue(used <= defined, used - defined)
        self.assertEqual(defined, used)

    def test_home_carries_the_message_board_and_its_copy_stays_in_markup(self):
        for hook in ['<dialog class="fb" id="feedback"', 'class="fb-open fb-fab"', '<template id="fb-item">',
                     'name="text" maxlength="500"', 'name="name" type="text" maxlength="20"', "'/__syl/feedback'"]:
            self.assertIn(hook, self.home)
            self.assertNotIn(hook, self.portfolio)
        self.assertEqual(self.home.count('class="fb-open'), 3)  # masthead, footer, floating button
        # The typefaces are cut to what the markup shows, so no sentence may live only in the script.
        markup = re.sub(r"<(script|style)\b.*?</\1>", "", self.home, flags=re.S)
        for words in [*build_home.FEEDBACK.values(), *build_home.FEEDBACK_SAYS.values()]:
            self.assertIn(words, markup)
        script = (ROOT / "scripts/feedback.js").read_text(encoding="utf-8")
        code = re.sub(r"//[^\n]*", "", script)
        self.assertIsNone(re.search(r"[\u4e00-\u9fff]", code))
        for key in re.findall(r"\bsay\.([a-z]+)", code):
            self.assertIn(key, build_home.FEEDBACK_SAYS)
        # Whatever the board can refuse with, the page has words for.
        server = (ROOT / "deploy/feedback/server.py").read_text(encoding="utf-8")
        for code in set(re.findall(r'(?:Refused|refuse)\(\d+, "([a-z]+)"\)', server)):
            self.assertIn(code, build_home.FEEDBACK_SAYS)
        # Messages are other people's words: they are set as text and shown in the reader's own typeface.
        self.assertNotIn("innerHTML", script)
        self.assertEqual(sketch.note_svg(), sketch.note_svg())

    def test_pages_include_icp_and_compliance_notice(self):
        for document in (self.home, self.portfolio):
            self.assertIn(build_home.ICP_RECORD, document)
            self.assertIn(build_home.ICP_URL, document)
            self.assertIn("非北京大学官方网站", document)
            self.assertIn("tuzengji", document)


if __name__ == "__main__":
    unittest.main()
