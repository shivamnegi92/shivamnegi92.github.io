"""Browser smoke check: screenshots + console errors + interactive features.

Run against a local server:  python3 tests/browser_check.py http://127.0.0.1:8791/
If Playwright cannot download its browser, set CHROMIUM_PATH to a local Chromium binary.
"""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8791/"
OUT = Path("/tmp/shivam-site-shots")
OUT.mkdir(exist_ok=True)
failures: list[str] = []

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None)
    ctx = browser.new_context(viewport={"width": 1366, "height": 900}, color_scheme="light")
    ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    errors: list[str] = []
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL, wait_until="networkidle")
    page.screenshot(path=str(OUT / "desktop-top.png"))
    page.screenshot(path=str(OUT / "desktop-full.png"), full_page=True)

    # Desktop: sidebar sits to the LEFT of the content column (sh-reya.com layout).
    side = page.locator(".sidebar").bounding_box()
    main = page.locator(".content").bounding_box()
    if not side["x"] + side["width"] <= main["x"]:
        failures.append("desktop: sidebar is not left of the content")

    # Web fonts actually load, at the weights the page uses (600 headings, 400 body).
    for font in ("600 16px Lora", "400 16px Inter"):
        if not page.evaluate(f"document.fonts.check('{font}')"):
            failures.append(f"font not loaded: {font}")

    # Copy BibTeX pulls the right entry out of citations.bib.
    page.click("button[data-key='soni2025oralcancer']")
    page.wait_for_timeout(400)
    clip = page.evaluate("navigator.clipboard.readText()")
    if not clip.startswith("@inproceedings{soni2025oralcancer,") or "@article" in clip:
        failures.append(f"bibtex copy wrong: {clip[:80]!r}")

    mobile = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
    mpage = mobile.new_page()
    mpage.goto(URL, wait_until="networkidle")
    mpage.screenshot(path=str(OUT / "mobile-top.png"))
    mpage.screenshot(path=str(OUT / "mobile-full.png"), full_page=True)
    overflow = mpage.evaluate("document.documentElement.scrollWidth > window.innerWidth")
    if overflow:
        failures.append("horizontal overflow on mobile")
    side = mpage.locator(".sidebar").bounding_box()
    main = mpage.locator(".content").bounding_box()
    if not side["y"] + side["height"] <= main["y"]:
        failures.append("mobile: sidebar does not stack above the content")

    failures += [f"console error: {e}" for e in errors]
    browser.close()

print("screenshots in", OUT)
print("FAIL\n" + "\n".join(failures) if failures else "PASS: two-column layout, fonts, bibtex copy, mobile stacking, no console errors")
sys.exit(1 if failures else 0)
