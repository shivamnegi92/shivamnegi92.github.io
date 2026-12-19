"""Static quality gate for the personal site. Stdlib only.

Run: python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"

REQUIRED_SECTIONS = ("profile", "about", "news", "publications", "projects",
                     "speaking", "career", "contact")

# Visual reference: https://www.sh-reya.com/ (quiet academic homepage).
TOKENS_CSS = ROOT / "css/tokens.css"
DESIGN_TOKENS = ("#fdfcfa", "#8b5a3c", "Lora", "Inter")
WRITING_INDEX = ROOT / "writing/index.html"
PUBLICATION_COUNT = 6

# Never on a public page: immigration wording, petition material, internal-only items.
BANNED_TERMS = ("eb1a", "eb-1a", "eb1", "uscis", "petition", "immigration",
                "green card", "recommendation letter", "evidence ledger",
                "criterion", "hackathon", "mad award", "claim easy",
                # Internal employer detail from the private resume: never public.
                "squiggly", "ai studio", "mgps", "patent", "gmv",
                "make-a-difference", "senior member nomination")

# Correspondence rule from /Users/s0n0611/Documents/ChatGPT/EB1A/AGENTS.md
CONTACT_EMAIL = "shivamnegi92@gmail.com"
RETIRED_EMAILS = ("negi.sh@northeastern.edu", "negi.sh@husky.neu.edu")
FREE_RESOURCES = ("field-guide/", "files/practical-ai-engineer-roadmap.pdf")

MAX_LINES = 600


class Page(HTMLParser):
    """Collects the bits of the DOM the tests care about."""

    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.hrefs: list[str] = []
        self.srcs: list[str] = []
        self.imgs_missing_alt = 0
        self.h1_count = 0
        self.html_lang = None
        self.meta: dict[str, str] = {}
        self.blank_links_without_rel: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "html":
            self.html_lang = a.get("lang")
        if tag == "h1":
            self.h1_count += 1
        if tag == "meta" and a.get("name"):
            self.meta[a["name"]] = a.get("content", "")
        if tag == "img":
            if a.get("alt") is None:
                self.imgs_missing_alt += 1
            self.srcs.append(a.get("src", ""))
        if tag in ("script", "link") and (a.get("src") or a.get("href")):
            self.srcs.append(a.get("src") or a.get("href"))
        if tag == "a" and "href" in a:
            self.hrefs.append(a["href"])
            if a.get("target") == "_blank" and "noopener" not in (a.get("rel") or ""):
                self.blank_links_without_rel.append(a["href"])


def parse() -> tuple[str, Page]:
    html = INDEX.read_text(encoding="utf-8")
    page = Page()
    page.feed(html)
    return html, page


class StructureTests(unittest.TestCase):
    def setUp(self):
        self.html, self.page = parse()

    def test_document_basics(self):
        self.assertEqual(self.page.html_lang, "en")
        self.assertEqual(self.page.h1_count, 1, "exactly one h1")
        self.assertIn("description", self.page.meta)
        self.assertIn("viewport", self.page.meta)
        self.assertIn('<a class="skip-link" href="#main"', self.html)

    def test_required_sections_exist(self):
        for section in REQUIRED_SECTIONS:
            self.assertIn(section, self.page.ids, f"missing section #{section}")

    def test_in_page_anchors_resolve(self):
        for href in self.page.hrefs:
            if href.startswith("#") and len(href) > 1:
                self.assertIn(href[1:], self.page.ids, f"dangling anchor {href}")

    def test_local_assets_exist(self):
        for src in self.page.srcs:
            if src and not src.startswith(("http", "data:", "mailto:")):
                self.assertTrue((ROOT / src).is_file(), f"missing asset {src}")

    def test_images_have_alt(self):
        self.assertEqual(self.page.imgs_missing_alt, 0)

    def test_relative_page_links_resolve(self):
        for href in self.page.hrefs:
            if href.startswith(("http", "#", "mailto:")):
                continue
            target = ROOT / href
            if href.endswith("/"):
                target = target / "index.html"
            self.assertTrue(target.is_file(), f"broken relative link {href}")

    def test_external_links_are_https_and_safe(self):
        for href in self.page.hrefs:
            self.assertFalse(href.startswith("http://"), f"insecure link {href}")
        self.assertEqual(self.page.blank_links_without_rel, [])


class ContentPolicyTests(unittest.TestCase):
    def test_no_banned_terms(self):
        text = INDEX.read_text(encoding="utf-8").lower()
        for term in BANNED_TERMS:
            self.assertIsNone(re.search(rf"\b{re.escape(term)}\b", text),
                              f"banned term on public page: {term!r}")

    def test_key_public_facts_present(self):
        html = INDEX.read_text(encoding="utf-8")
        for fact in ("arxiv.org/abs/2609.30798", "10.5281/zenodo.22924302",
                     "10.1007/978-3-031-98565-2_52", "github.com/shivamnegi92",
                     "linkedin.com/in/shivamnegi", "topmate.io/shivam_negi_data"):
            self.assertIn(fact, html)

    def test_contact_uses_preferred_email_only(self):
        html = INDEX.read_text(encoding="utf-8")
        self.assertIn(f"mailto:{CONTACT_EMAIL}", html)
        for retired in RETIRED_EMAILS:
            self.assertNotIn(retired, html, f"retired address on page: {retired}")

    def test_free_resources_are_linked(self):
        _, page = parse()
        for resource in FREE_RESOURCES:
            self.assertIn(resource, page.hrefs, f"free resource not linked: {resource}")

    def test_career_matches_resume(self):
        html = INDEX.read_text(encoding="utf-8")
        for fact in ("Copart", "Business Intelligence Engineer II", "2018 – 2023",
                     "Staff Data Scientist"):
            self.assertIn(fact, html)
        self.assertNotIn("Senior Manager", html)


class AcademicLayoutTests(unittest.TestCase):
    """The page follows the sh-reya.com pattern: sidebar profile + prose column."""

    def setUp(self):
        self.html, self.page = parse()
        self.css = (ROOT / "css/site.css").read_text(encoding="utf-8")

    def test_design_tokens_present(self):
        tokens = TOKENS_CSS.read_text(encoding="utf-8")
        for token in DESIGN_TOKENS:
            self.assertIn(token, tokens, f"design token missing: {token}")
        self.assertIn("grid-template-columns: 240px", self.css)
        self.assertLess(self.html.index("css/tokens.css"), self.html.index("css/site.css"))

    def test_sidebar_holds_photo_name_and_email(self):
        sidebar = re.search(r'<aside class="sidebar".*?</aside>', self.html, re.S)
        self.assertIsNotNone(sidebar, "no sidebar")
        for needle in ('src="img/about.jpg"', "<h1", f"mailto:{CONTACT_EMAIL}"):
            self.assertIn(needle, sidebar.group(0))

    def test_every_publication_bolds_my_name(self):
        pubs = re.findall(r'<li class="pub">.*?</li>', self.html, re.S)
        self.assertEqual(len(pubs), PUBLICATION_COUNT)
        for pub in pubs:
            self.assertIn("<strong>Shivam Negi</strong>", pub)
            self.assertIn('class="cite"', pub, "each publication offers BibTeX")

    def test_no_landing_page_leftovers(self):
        # Component class names from the old landing page, not ordinary words.
        for leftover in ('class="theme-toggle', "data-filter=", 'class="stat-grid',
                         'class="leaderboard', 'class="flagship'):
            self.assertNotIn(leftover, self.html)
        for selector in (".theme-toggle", ".stat-grid", ".leaderboard", ".reveal"):
            self.assertNotIn(selector, self.css)


class SharedThemeTests(unittest.TestCase):
    """Home page and /writing/ share one palette, defined once in tokens.css."""

    def setUp(self):
        self.articles_css = (ROOT / "css/articles.css").read_text(encoding="utf-8")
        self.writing = WRITING_INDEX.read_text(encoding="utf-8")

    def test_palette_defined_only_in_tokens(self):
        for sheet in ("site.css", "articles.css"):
            css = (ROOT / "css" / sheet).read_text(encoding="utf-8").lower()
            for hex_value in ("#fdfcfa", "#8b5a3c"):
                self.assertNotIn(hex_value, css, f"{sheet} redefines {hex_value}")

    def test_articles_drop_old_dark_theme(self):
        for old in ("prefers-color-scheme", "#8b5cf6", "#0b1020", "--grad"):
            self.assertNotIn(old, self.articles_css)

    def test_writing_pages_load_tokens_and_fonts(self):
        self.assertIn("css/tokens.css", self.writing)
        self.assertIn("fonts.googleapis.com", self.writing)
        self.assertLess(self.writing.index("css/tokens.css"), self.writing.index("css/articles.css"))

    def test_writing_nav_targets_exist_on_home(self):
        home_ids = parse()[1].ids
        for anchor in re.findall(r'href="\.\./#([\w-]+)"', self.writing):
            self.assertIn(anchor, home_ids, f"writing page links to missing #{anchor}")
        self.assertNotIn('#research"', self.writing)


class HygieneTests(unittest.TestCase):
    def test_files_under_line_limit(self):
        for path in [INDEX, ROOT / "css/site.css", ROOT / "js/site.js"]:
            lines = path.read_text(encoding="utf-8").count("\n")
            self.assertLessEqual(lines, MAX_LINES, f"{path.name} has {lines} lines")


if __name__ == "__main__":
    unittest.main()
