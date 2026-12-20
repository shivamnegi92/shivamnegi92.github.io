"""Public profile additions: press, research CV and speaking sources."""
import hashlib
import importlib.util
from pathlib import Path
import re
import tempfile
import unittest

from test_site import ROOT, parse


class PublicProfileUpdatesTests(unittest.TestCase):
    def setUp(self):
        self.html, self.page = parse()

    def section(self, section_id):
        match = re.search(rf'<section id="{section_id}"[^>]*>.*?</section>',
                          self.html, re.S)
        self.assertIsNotNone(match, f"missing standalone {section_id} section")
        return match.group(0)

    def test_press_has_full_date_and_historical_role(self):
        press = self.section("press")
        self.assertIn("A Journey in Data Science and Analytics", press)
        self.assertIn("Northeastern University College of Engineering", press)
        self.assertIn('<time datetime="2024-05-08">May 8, 2024</time>', press)
        self.assertIn("Historical profile", press)
        self.assertIn("Walmart", press)
        self.assertNotIn("Principal Data Scientist", press)
        self.assertNotIn("Staff Data Scientist", press)
        self.assertNotIn("senior manager", press.lower())
        self.assertNotIn("<h3>Press</h3>", self.section("speaking"))

    def test_press_is_coverage_about_the_author_not_own_posts(self):
        press = self.section("press")
        links = re.findall(r'href="([^"]+)"', press)
        self.assertEqual(links, [
            "https://coe.northeastern.edu/news/a-journey-in-data-science-and-analytics/"
        ])

    def test_speaking_does_not_substitute_profile_or_press_links_for_event_sources(self):
        speaking = self.section("speaking")
        self.assertEqual(speaking.count('class="card talk-card"'), 5)
        self.assertNotIn('href="https://www.linkedin.com/in/shivamnegi/"', speaking)
        self.assertNotIn("a-journey-in-data-science-and-analytics", speaking)

    def test_cv_is_discoverable_in_navigation_and_profile(self):
        navigation = re.search(r'<nav aria-label="Primary">.*?</nav>', self.html, re.S)
        profile = re.search(r'<aside class="sidebar".*?</aside>', self.html, re.S)
        for location in (navigation, profile):
            self.assertIn('href="cv/"', location.group(0))
        self.assertIn('href="files/Shivam-Negi-Research-CV.pdf"', profile.group(0))
        self.assertTrue((ROOT / "cv/index.html").is_file())

    def test_research_cv_retains_press_headline_and_link(self):
        cv = ROOT / "cv/index.html"
        self.assertTrue(cv.is_file())
        html = cv.read_text(encoding="utf-8")
        self.assertIn("A Journey in Data Science and Analytics", html)
        self.assertIn("https://coe.northeastern.edu/news/a-journey-in-data-science-and-analytics/", html)
        self.assertIn("May 8, 2024", html)

    def test_downloadable_research_cv_is_a_real_pdf(self):
        path = ROOT / "files/Shivam-Negi-Research-CV.pdf"
        self.assertTrue(path.is_file(), "public PDF has not been generated")
        self.assertTrue(path.read_bytes().startswith(b"%PDF-"))
        source = ROOT / "cv/index.html"
        self.assertTrue(source.is_file())
        fingerprint = hashlib.sha256(source.read_bytes()).hexdigest().encode("ascii")
        self.assertIn(fingerprint, path.read_bytes(), "PDF is stale: regenerate from current HTML")
        styles = (ROOT / "css/tokens.css", ROOT / "css/cv.css")
        style_hash = hashlib.sha256(b"\0".join(style.read_bytes() for style in styles)).hexdigest()
        self.assertIn(style_hash.encode("ascii"), path.read_bytes(), "PDF uses stale styles")

    def test_pdf_input_check_detects_source_and_each_stylesheet_change(self):
        spec = importlib.util.spec_from_file_location("cv_pdf_check", ROOT / "tools/build_cv_pdf.py")
        exporter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(exporter)
        with tempfile.TemporaryDirectory() as directory:
            exporter.SOURCE = Path(directory) / "cv.html"
            exporter.STYLES = (Path(directory) / "tokens.css", Path(directory) / "cv.css")
            inputs = (exporter.SOURCE, *exporter.STYLES)
            for item in inputs:
                item.write_text("initial content", encoding="utf-8")
            metadata = {"/CVSourceSHA256": exporter.fingerprint(),
                        "/CVStyleSHA256": exporter.style_fingerprint()}
            self.assertTrue(exporter.matches_inputs(metadata))
            self.assertFalse(exporter.matches_inputs({}))
            for item in inputs:
                with self.subTest(changed_input=item.name):
                    item.write_text("changed content", encoding="utf-8")
                    self.assertFalse(exporter.matches_inputs(metadata))
                    item.write_text("initial content", encoding="utf-8")
                    self.assertTrue(exporter.matches_inputs(metadata))


if __name__ == "__main__":
    unittest.main()
