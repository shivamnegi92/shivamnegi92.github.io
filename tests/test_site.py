"""Static quality gate for the personal site. Stdlib only.

Run: python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"

REQUIRED_SECTIONS = ("profile", "about", "news", "publications", "projects",
                     "review", "speaking", "career", "contact")

# Completed manuscript reviews, from the private tracker's closed records (venue names only).
REVIEW_VENUES = ("IEEE Transactions on Neural Networks and Learning Systems", "IEEE Access",
                 "Big Data Research", "IEEE Transactions on Circuits and Systems for Video Technology",
                 "IEEE Transactions on Industrial Informatics", "ACM Computing Surveys",
                 "Transactions on Machine Learning Research", "Frontiers in Computer Science")
# Manuscript numbers are confidential to the review process: never public.
MANUSCRIPT_ID = re.compile(r"\b(?:BDR-D-\d|TNNLS-20\d\d|TCSVT-\d|CSUR-20\d\d|TII-\d\d-|Access-20\d\d-\d)")
PROFILE_SAME_AS = ("orcid.org/0009-0007-2380-1416", "scholar.google.com/citations?user=WmbsqpYAAAAJ",
                   "linkedin.com/in/shivamnegi", "github.com/shivamnegi92")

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

    def test_employer_is_walmart_without_an_inferred_division(self):
        html = INDEX.read_text(encoding="utf-8")
        self.assertIn("Principal Data Scientist at Walmart in", html)
        self.assertIn("<b>Walmart</b>", html)
        block = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
        person = json.loads(block.group(1))
        self.assertEqual(person["worksFor"]["name"], "Walmart")

    def test_no_incorrect_global_tech_affiliation_on_public_pages(self):
        for path in ROOT.rglob("*.html"):
            self.assertNotIn("global tech", path.read_text(encoding="utf-8").lower(), str(path))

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


class ResearcherProfileTests(unittest.TestCase):
    """Verifiable research record: reviewing, honest publication labels, linked identity."""

    def setUp(self):
        self.html, self.page = parse()

    def section(self, section_id: str) -> str:
        match = re.search(rf'<section id="{section_id}".*?</section>', self.html, re.S)
        self.assertIsNotNone(match, f"no section #{section_id}")
        return match.group(0)

    def test_peer_review_lists_every_venue(self):
        review = self.section("review")
        for venue in REVIEW_VENUES:
            self.assertIn(venue, review, f"review venue missing: {venue}")

    def test_no_manuscript_identifiers(self):
        self.assertIsNone(MANUSCRIPT_ID.search(self.html), "confidential manuscript ID on page")

    def test_preprints_kept_apart_from_published_papers(self):
        pubs = self.section("publications")
        published = re.search(r'<ol class="pubs" id="published">.*?</ol>', pubs, re.S)
        preprints = re.search(r'<ol class="pubs" id="preprints">.*?</ol>', pubs, re.S)
        self.assertIsNotNone(published, "no published-papers list")
        self.assertIsNotNone(preprints, "no preprints list")
        self.assertIn("10.1007/978-3-031-98565-2_52", published.group(0))
        for preprint in ("arxiv.org", "zenodo"):
            self.assertNotIn(preprint, published.group(0), f"{preprint} listed as published")
            self.assertIn(preprint, preprints.group(0))

    def test_person_structured_data(self):
        block = re.search(r'<script type="application/ld\+json">(.*?)</script>', self.html, re.S)
        self.assertIsNotNone(block, "no JSON-LD")
        person = json.loads(block.group(1))
        self.assertEqual(person["@type"], "Person")
        self.assertEqual(person["name"], "Shivam Negi")
        same_as = " ".join(person["sameAs"])
        for profile in PROFILE_SAME_AS:
            self.assertIn(profile, same_as)

    def test_research_leads_the_page(self):
        sidebar = re.search(r'<aside class="sidebar".*?</aside>', self.html, re.S).group(0)
        self.assertLess(sidebar.index("Research interests"), sidebar.index("Mentoring"))
        self.assertNotIn("callout-cta", self.html, "newsletter pitch should not precede the bio")


class ShowcaseTests(unittest.TestCase):
    """Logo strip, stat cards and evidence cards (pattern from sibasispadhi.com), kept honest."""

    def setUp(self):
        self.html, self.page = parse()

    def test_logo_strip_shows_labelled_venues(self):
        strip = re.search(r'<ul class="logo-strip".*?</ul>', self.html, re.S)
        self.assertIsNotNone(strip, "no logo strip")
        items = re.findall(r"<li>.*?</li>", strip.group(0), re.S)
        self.assertGreaterEqual(len(items), 6)
        for item in items:
            self.assertRegex(item, r'<span class="logo-name">[^<]+</span>', "every logo is captioned")
        for alt in re.findall(r'<img[^>]*alt="([^"]*)"', strip.group(0)):
            self.assertEqual(alt, "", "captioned logos are decorative: empty alt avoids double reading")

    def test_stats_link_to_their_evidence(self):
        stats = re.findall(r'<a class="stat" href="([^"]+)">', self.html)
        self.assertGreaterEqual(len(stats), 5)
        for href in stats:
            if href.startswith("#"):
                self.assertIn(href[1:], self.page.ids, f"stat points at missing {href}")
            else:
                self.assertTrue(href.startswith("https://"), href)

    def test_review_counts_add_up(self):
        review = re.search(r'<section id="review".*?</section>', self.html, re.S).group(0)
        total = int(re.search(r"completed (\d+) manuscript reviews", review).group(1))
        counts = [int(n) for n in re.findall(r'<span class="count">(\d+)</span>', review)]
        self.assertEqual(len(counts), len(REVIEW_VENUES), "one count per venue")
        self.assertEqual(sum(counts), total, "per-venue counts must sum to the stated total")
        stat = re.search(r'<a class="stat" href="#review"><b>(\d+)</b>', self.html)
        self.assertEqual(int(stat.group(1)), total, "stat card disagrees with the review section")

    def test_no_employer_logos_or_award_claims(self):
        # Walmart and Amazon asked Simple Icons to remove their marks; employers stay text.
        for employer in ("walmart", "amazon", "copart", "cognizant"):
            self.assertNotIn(f"img/logos/{employer}", self.html)
        self.assertIsNone(re.search(r"\bawards?\b", self.html, re.I), "no award claims on page")

    def test_logos_are_credited(self):
        credit = (ROOT / "img/logos/README.md").read_text(encoding="utf-8")
        self.assertIn("CC0", credit)
        self.assertIn("trademarks of their respective owners", self.html)


class CollaborationLogoTests(unittest.TestCase):
    """Real host marks, completed engagements, and accurately labelled academic roles."""

    def setUp(self):
        self.html, _ = parse()

    def section(self, name):
        match = re.search(rf'<section id="{name}".*?</section>', self.html, re.S)
        self.assertIsNotNone(match, f"missing section {name}")
        return match.group(0)

    def test_speaking_hosts_have_real_local_marks(self):
        speaking = self.section("speaking")
        # The IEEE-VIT host is the student branch, identified with the official IEEE mark.
        for stem in ("ut-dallas", "sgsits", "ieee", "northeastern"):
            self.assertRegex(speaking, rf'src="img/logos/{stem}\.(?:svg|png|webp)"')
        self.assertNotIn('class="monogram"', speaking)

    def test_ieee_vit_card_and_host_strip_include_the_vit_logo(self):
        speaking = self.section("speaking")
        card = next(card for card in re.findall(
            r'<li class="card talk-card">.*?</li>', speaking, re.S)
            if "IEEE-VIT Student Branch" in card)
        self.assertIn('src="img/logos/vit.png"', card)
        self.assertIn('src="img/logos/ieee.svg"', card)
        strip = re.search(r'<ul class="host-strip">.*?</ul>', self.html, re.S).group(0)
        self.assertIn('src="img/logos/vit.png"', strip)
        self.assertIn('class="institution-logo logo-white-wordmark"', card)
        self.assertIn('class="institution-logo logo-white-wordmark"', strip)
        css = (ROOT / "css/site.css").read_text(encoding="utf-8")
        style = re.search(r'(?m)^\.logo-white-wordmark\s*\{([^}]+)\}', css)
        self.assertIsNotNone(style, "white wordmark needs an explicit dark plate")
        self.assertIn("background: var(--text)", style.group(1))

    def test_five_completed_talks_including_mauritius(self):
        speaking = self.section("speaking")
        cards = re.findall(r'<li class="card talk-card">.*?</li>', speaking, re.S)
        self.assertEqual(len(cards), 5)
        self.assertIn("VIT Mauritius", speaking)
        self.assertIn("From Generative AI to AI Agents", speaking)
        self.assertIn("Delivered December 12, 2026", speaking)
        mauritius = next(card for card in cards if "VIT Mauritius" in card)
        self.assertNotIn("<img", mauritius, "do not substitute another institution's mark")
        self.assertIn('href="#speaking"><b>5</b>', self.html)

    def test_collaboration_cards_name_the_actual_role(self):
        collaboration = self.section("collaborations")
        for fact in ("Southern Methodist University", "Northeastern University",
                     "Co-author and capstone ML advisor", "Research Assistant, 2017–2018",
                     "scholar.smu.edu/datasciencereview/vol8/iss3/2/"):
            self.assertIn(fact, collaboration)
        for stem in ("smu", "northeastern"):
            self.assertRegex(collaboration, rf'src="img/logos/{stem}\.(?:svg|png|webp)"')
        self.assertNotIn("partner institutions", collaboration.lower())
        self.assertNotIn("advisory board", collaboration.lower())

    def test_host_logos_are_sized_without_distorting_wordmarks(self):
        css = (ROOT / "css/site.css").read_text(encoding="utf-8")
        rule = re.search(r'(?m)^\.institution-logo\s*\{([^}]+)\}', css)
        self.assertIsNotNone(rule)
        self.assertIn("object-fit: contain", rule.group(1))
        self.assertIn("max-width: 100%", rule.group(1))
        self.assertIn('href="#collaborations"', self.html)


class HygieneTests(unittest.TestCase):
    def test_files_under_line_limit(self):
        for path in [INDEX, ROOT / "css/site.css", ROOT / "js/site.js"]:
            lines = path.read_text(encoding="utf-8").count("\n")
            self.assertLessEqual(lines, MAX_LINES, f"{path.name} has {lines} lines")


if __name__ == "__main__":
    unittest.main()
