"""Public CV generator contract: stdlib only, no network or private sources."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import re
import tempfile
import unittest
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("build_cv", ROOT / "tools/build_cv.py")
cv = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cv)


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.links = []
        self.ids = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append(tag)
        if "href" in attrs:
            self.links.append(attrs["href"])
        if "id" in attrs:
            self.ids.append(attrs["id"])


class CVTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "index.html").read_text(encoding="utf-8")

    def render(self, source=None):
        return cv.render_cv(self.source if source is None else source)

    def test_deterministic_document_and_generated_marker(self):
        output = self.render()
        self.assertEqual(output, self.render())
        self.assertTrue(output.startswith("<!doctype html>"))
        self.assertIn("DO NOT EDIT", output)
        self.assertIn('<html lang="en">', output)
        self.assertIn('name="viewport"', output)
        self.assertIn('<main id="main">', output)
        self.assertIn('href="#main"', output)

    def test_identity_research_and_current_employer(self):
        output = self.render()
        for text in ("Shivam Negi", "shivamnegi92@gmail.com", "Principal Data Scientist",
                     "Walmart", "Evaluation of AI systems", "Real-time voice agents",
                     "Small language models", "Agent memory and state"):
            self.assertIn(text, output)
        self.assertIn('href="https://shivamnegi92.github.io/"', output)
        self.assertIn('href="https://shivamnegi92.github.io/files/Shivam-Negi-Research-CV.pdf"', output)
        self.assertNotIn("Global Tech", output)

    def test_publications_separate_status_authors_and_venues(self):
        output = self.render()
        page = Page(output)
        self.assertIn("published", page.ids)
        self.assertIn("preprints", page.ids)
        published, preprints = output.split('id="preprints"', 1)
        self.assertEqual(published.count('class="publication"'), 4)
        self.assertEqual(preprints.count('class="publication"'), 2)
        for text in ("Manjeet Soni", "Sunita Varma", "Erica Brooks", "Faizan Javed",
                     "Sakava L. Kiv", "Jacquelyn Cheun", "Saigurudatta Pamulaparthyvenkata",
                     "Mulukuntla", "INFUS 2025", "SMU Data Science Review", "IJAIRD",
                     "Arpit Rawat", "Rashi Jain", "arXiv preprint 2609.30798",
                     "Zenodo dataset", "not peer-reviewed"):
            self.assertIn(text, output)
        self.assertNotIn("Evaluating Real-Time Voice Agents", published)
        self.assertIn("Leveraging GenAI for Biometric Voice Print Authentication", published)

    def test_peer_review_aggregate_and_names_not_tallies(self):
        output = self.render()
        service = output.split('id="review"', 1)[1].split("</section>", 1)[0]
        for text in ("19 manuscript reviews", "eight journals", "November", "December 2026",
                     "IEEE Access", "Big Data Research", "ACM Computing Surveys",
                     "Neural Networks and Learning Systems", "Circuits and Systems for Video Technology",
                     "Industrial Informatics", "Transactions on Machine Learning Research",
                     "Frontiers in Computer Science"):
            self.assertIn(text, service)
        self.assertNotIn("5 reviews", service)
        self.assertNotIn("tally", service)

    def test_all_five_talks_with_dates_hosts_and_future_source_links(self):
        output = self.render()
        talks = output.split('id="speaking"', 1)[1].split("</section>", 1)[0]
        self.assertEqual(talks.count('class="talk"'), 5)
        for text in ("From Generative AI to AI Agents", "December 12, 2026",
                     "From Models to AI Agents: Building Enterprise AI That Works",
                     "The State of Agentic AI in 2026", "Roadmap to Generative AI",
                     "VIT Mauritius", "University of Texas at Dallas", "SGSITS Indore",
                     "IEEE-VIT Student Branch", "Northeastern University", "October 2026", "2024"):
            self.assertIn(text, unescape(talks))
        changed = self.source.replace("Roadmap to Generative AI</h3>",
            'Roadmap to Generative AI</h3><p class="meta"><a href="files/talk.pdf">Public event</a></p>')
        self.assertIn('href="https://shivamnegi92.github.io/files/talk.pdf"', self.render(changed))

    def test_career_education_are_source_derived(self):
        output = self.render()
        for text in ("Copart", "Amazon", "Cognizant", "2014 – 2016", "2018 – 2023",
                     "M.S. Information Systems", "Northeastern University (2018)",
                     "B.Tech. Electronics &amp; Communication", "VIT (2015)"):
            self.assertIn(text, output)
        changed = self.source.replace("Programmer Analyst building data warehouses and BI.",
                                      "Programmer Analyst building approved public systems.")
        self.assertIn("building approved public systems", self.render(changed))

    def test_text_and_attribute_escaping_no_raw_section_import(self):
        changed = self.source.replace("Roadmap to Generative AI</h3>",
            'Roadmap &amp; &lt;AI&gt; &quot;Agents&quot;</h3><script>secret payload</script>')
        output = self.render(changed)
        self.assertIn("Roadmap &amp; &lt;AI&gt; &quot;Agents&quot;", output)
        self.assertNotIn("secret payload", output)
        self.assertFalse(set(Page(output).tags) & {"script", "button", "img", "svg", "nav", "iframe"})
        for word in ("bibtex", "tally", "eb1a", "eb-1a", "uscis", "petition", "immigration",
                     "green card", "evidence ledger", "manuscript id", "negi.sh@northeastern.edu",
                     "negi.sh@husky.neu.edu", "squiggly", "mgps"):
            self.assertNotIn(word, output.lower())
        self.assertNotRegex(output, r"\b(?:BDR-D-\d|TNNLS-20\d\d|TCSVT-\d|CSUR-20\d\d|TII-\d\d-|Access-20\d\d-\d)")

    def test_links_normalized_and_unsafe_schemes_rejected(self):
        for value, expected in (("files/paper.pdf", "https://shivamnegi92.github.io/files/paper.pdf"),
                                ("/writing/", "https://shivamnegi92.github.io/writing/"),
                                ("#speaking", "https://shivamnegi92.github.io/#speaking"),
                                ("https://example.org/a?x=1&y=2", "https://example.org/a?x=1&y=2")):
            self.assertEqual(cv.normalize_href(value), expected)
        for value in ("javascript:alert(1)", "data:text/html,hi", "file:///private/test",
                      "//evil.example/a", "https://user:password@example.com", "https://example.com/\nfoo"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                cv.normalize_href(value)
        local_assets = {"/css/tokens.css", "/css/cv.css"}
        for link in Page(self.render()).links:
            self.assertTrue(link == "#main" or link in local_assets
                            or link.startswith(("https://", "mailto:")), link)

    def test_non_public_destinations_and_invalid_ports_are_rejected(self):
        destinations = (
            "https://localhost/private", "https://localhost./private",
            "https://host.local/page", "https://portal.internal/page",
            "https://intranet/page", "https://127.0.0.1/admin",
            "https://127.1/admin", "https://0x7f.0.0.1/admin",
            "https://10.0.0.1/page", "https://172.16.0.1/page",
            "https://192.168.1.1/page", "https://169.254.169.254/page",
            "https://[::1]/page", "https://[fe80::1]/page", "https://[fd00::1]/page",
            "https://example.com:invalid/a", "https://example.com:0/a",
            "https://example.com:65536/a",
        )
        for destination in destinations:
            with self.subTest(destination=destination), self.assertRaises(ValueError):
                cv.normalize_href(destination)
        changed = self.source.replace("https://doi.org/10.1007/978-3-031-98565-2_52",
                                      "https://localhost/private")
        with self.assertRaises(ValueError):
            self.render(changed)

    def test_required_sections_and_fields_fail_closed(self):
        for section in ("profile", "publications", "published", "preprints", "review", "speaking", "career"):
            with self.subTest(section=section), self.assertRaises(ValueError):
                self.render(self.source.replace(f'id="{section}"', f'id="missing-{section}"'))
        for old in ('class="authors"', 'class="venue"', 'class="role"', 'class="when"'):
            with self.subTest(field=old), self.assertRaises(ValueError):
                self.render(self.source.replace(old, 'class="missing"'))
        with self.assertRaises(ValueError):
            self.render(self.source.replace("Research interests", "Missing interests"))
        with self.assertRaises(ValueError):
            self.render(self.source.replace("shivamnegi92@gmail.com", "obsolete@example.com"))
        with self.assertRaises(ValueError):
            self.render(self.source.replace("Walmart", "Walmart Global Tech"))

    def test_optional_press_is_safe_and_tracks_source(self):
        source = self.source.replace('<section id="press"', '<section id="not-press"')
        self.assertNotIn('<section id="press"', self.render(source))
        press = ('<section id="press"><h2>Press</h2><p><a href="writing/profile/">'
                 'A public profile &amp; interview</a>, University, 2026.</p>'
                 '<img src="private.jpg"><script>do not copy</script></section>')
        output = self.render(source.replace("</main>", press + "</main>"))
        self.assertIn('<section id="press"', output)
        self.assertIn("A public profile &amp; interview", output)
        self.assertIn('href="https://shivamnegi92.github.io/writing/profile/"', output)
        self.assertNotIn("do not copy", output)
        self.assertNotIn("private.jpg", output)

    def test_press_article_titles_and_source_links_are_preserved(self):
        source = self.source.replace('<section id="press"', '<section id="not-press"')
        press = ('<section id="press"><h2>Press</h2><article>'
                 '<p>University · May 8, 2024</p><h3><a href="writing/profile/">'
                 'A linked university profile</a></h3><p>Historical profile.</p>'
                 '</article></section>')
        output = self.render(source.replace("</main>", press + "</main>"))
        self.assertIn("A linked university profile", output)
        self.assertIn('href="https://shivamnegi92.github.io/writing/profile/"', output)
        self.assertIn("University · May 8, 2024", output)

    def test_cli_check_detects_stale_output_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.html"
            output = Path(directory) / "cv.html"
            source.write_text(self.source, encoding="utf-8")
            args = ["--source", str(source), "--output", str(output)]
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cv.main(args + ["--check"]), 1)
                self.assertFalse(output.exists())
                self.assertEqual(cv.main(args), 0)
                self.assertEqual(cv.main(args + ["--check"]), 0)
                output.write_text("stale", encoding="utf-8")
                self.assertEqual(cv.main(args + ["--check"]), 1)
                self.assertEqual(output.read_text(encoding="utf-8"), "stale")

    def test_clean_punctuation_role_separator_and_local_styles(self):
        output = self.render()
        self.assertNotIn(".. <span", output)
        self.assertIn("Principal Data Scientist · AI researcher · Walmart", output)
        self.assertIn('href="/css/tokens.css"', output)
        self.assertIn('href="/css/cv.css"', output)

    def test_private_fields_fail_closed(self):
        for private in ("TNNLS-2026-12345", "EB1A", "negi.sh@husky.neu.edu"):
            with self.subTest(private=private), self.assertRaises(ValueError):
                self.render(self.source.replace("Manjeet Soni", private))

    def test_generated_file_and_print_styles(self):
        self.assertEqual((ROOT / "cv/index.html").read_text(encoding="utf-8"), self.render())
        css = (ROOT / "css/cv.css").read_text(encoding="utf-8")
        for rule in ("@media print", "@page", "size: letter", "break-inside: avoid", "var(--text)", "overflow-wrap"):
            self.assertIn(rule, css)
        self.assertNotIn("@import", css)


if __name__ == "__main__":
    unittest.main()
