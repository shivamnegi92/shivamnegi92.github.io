"""Browser smoke check: screenshots + console errors + interactive features.

Run against a local server:  python3 tests/browser_check.py http://127.0.0.1:8791/
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8791/"
OUT = Path("/tmp/shivam-site-shots")
OUT.mkdir(exist_ok=True)
failures: list[str] = []

with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1366, "height": 900}, color_scheme="light")
    ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    errors: list[str] = []
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL, wait_until="networkidle")
    page.add_style_tag(content=".reveal{opacity:1!important;transform:none!important}")
    page.screenshot(path=str(OUT / "desktop-light-hero.png"))
    page.screenshot(path=str(OUT / "desktop-light-full.png"), full_page=True)

    # Publication filter: "Journals" leaves exactly the three journal articles visible.
    page.click("button[data-filter='journal']")
    visible = page.locator(".pub:not([hidden])").count()
    if visible != 3:
        failures.append(f"journal filter shows {visible}, expected 3")
    page.click("button[data-filter='all']")

    # Copy BibTeX pulls the right entry out of citations.bib.
    page.click("button[data-key='soni2025oralcancer']")
    page.wait_for_timeout(400)
    clip = page.evaluate("navigator.clipboard.readText()")
    if not clip.startswith("@inproceedings{soni2025oralcancer,") or "@article" in clip:
        failures.append(f"bibtex copy wrong: {clip[:80]!r}")

    # Theme toggle flips and persists.
    page.click(".theme-toggle")
    if page.evaluate("document.documentElement.dataset.theme") != "dark":
        failures.append("theme toggle did not switch to dark")
    page.evaluate("window.scrollTo(0,0)")
    page.screenshot(path=str(OUT / "desktop-dark-hero.png"))
    page.locator("#research").scroll_into_view_if_needed()
    page.screenshot(path=str(OUT / "desktop-dark-research.png"))

    mobile = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
    mpage = mobile.new_page()
    mpage.goto(URL, wait_until="networkidle")
    mpage.add_style_tag(content=".reveal{opacity:1!important;transform:none!important}")
    mpage.screenshot(path=str(OUT / "mobile-hero.png"))
    overflow = mpage.evaluate("document.documentElement.scrollWidth > window.innerWidth")
    if overflow:
        failures.append("horizontal overflow on mobile")

    failures += [f"console error: {e}" for e in errors]
    browser.close()

print("screenshots in", OUT)
print("FAIL\n" + "\n".join(failures) if failures else "PASS: filters, bibtex copy, theme, mobile layout, no console errors")
sys.exit(1 if failures else 0)
