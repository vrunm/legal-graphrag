"""Drive the running app in a real browser and save screenshots. Used by CI."""
import pathlib
import sys

from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8501"
OUT = pathlib.Path("screenshots")
OUT.mkdir(exist_ok=True)
NASTY = ("This letter has no numbered headings. <script>alert(1)</script> Fees are $5 to $10 *per* seat, "
         "and either party may terminate for convenience on thirty days written notice.")


def settle(page):
    page.wait_for_timeout(2500)
    page.wait_for_selector('[data-testid="stStatusWidget"]', state="detached", timeout=60000)


def check(page, name):
    settle(page)
    page.screenshot(path=OUT / f"{name}.png")
    if page.locator('[data-testid="stException"]').count():
        sys.exit(f"exception on screen: {name}")


with sync_playwright() as p:
    browser = p.chromium.launch()
    maker = browser.new_page()
    maker.set_content("<h3>1. Term</h3><p>This Agreement shall automatically renew for successive one year terms "
                      "unless either party gives ninety days written notice.</p><h3>2. Law</h3><p>This Agreement "
                      "shall be governed by the laws of the State of New York.</p>")
    maker.pdf(path=OUT / "text.pdf")
    maker.set_content("")
    maker.pdf(path=OUT / "blank.pdf")

    page = browser.new_page(viewport={"width": 1440, "height": 950})
    dialogs = []
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    page.goto(URL)
    page.get_by_text("Review and compare contracts").wait_for(timeout=90000)
    check(page, "0-start")
    page.get_by_role("button", name="Load sample contracts").click()
    page.get_by_role("tab", name="Portfolio").wait_for(timeout=90000)
    check(page, "1-portfolio")
    page.get_by_role("tab", name="Review").click()
    check(page, "2-review")
    page.get_by_role("tab", name="Ask").click()
    page.get_by_label("Question").fill("How can either party terminate, and on what notice?")
    page.get_by_label("Question").press("Enter")
    check(page, "3-ask")
    page.get_by_role("tab", name="Graph").click()
    check(page, "4-graph")
    page.get_by_role("tab", name="Accuracy and limits").click()
    check(page, "5-accuracy")

    nasty = OUT / "nasty.txt"
    nasty.write_text(NASTY)
    page.get_by_role("button", name="Remove all contracts").click()
    settle(page)
    page.locator('input[type="file"]').set_input_files([str(nasty), str(OUT / "text.pdf"), str(OUT / "blank.pdf")])
    page.get_by_role("tab", name="Portfolio").wait_for(timeout=90000)
    page.get_by_text("no readable text").wait_for(timeout=30000)
    check(page, "6-uploads")
    page.get_by_role("tab", name="Review").click()
    check(page, "7-nasty-review")
    page.get_by_role("tab", name="Graph").click()
    check(page, "8-no-sections")
    assert not dialogs, "script from an uploaded file ran"
    browser.close()
