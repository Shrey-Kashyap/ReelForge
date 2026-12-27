from playwright.sync_api import sync_playwright
from pathlib import Path
import os

key = next(
    x.split("=", 1)[1]
    for x in Path(".dev.vars").read_text().splitlines()
    if x.startswith("OWNER_KEY=")
)
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.getenv("CHROME"), args=["--no-sandbox"])
    page = b.new_page(viewport={"width": 1360, "height": 865})
    page.set_default_timeout(6000)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto("http://127.0.0.1:8787")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click()

    page.get_by_text("Try demo").wait_for()
    page.screenshot(path="/tmp/home.png")
    click("Try demo")
    click("Choose series")
    click("Open editor")
    page.get_by_label("Narration 1", exact=True).fill("A different world")
    click("Undo")
    assert (
        page.get_by_label("Narration 1", exact=True).input_value().startswith("Earth")
    )
    click("Exit demo")
    page.get_by_label("Owner key").fill(key)
    click("Sign in")
    click("Series")
    page.get_by_label("Series name / wordmark").fill("Local demo")
    click("Next")
    click("Next")
    click("Save series")
    page.get_by_text("Render preview").wait_for()
    page.screenshot(path="/tmp/studio.png")
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth<=390")
    click("Calendar")
    if page.locator(".item").count():
        page.locator(".item").first.click()
        if page.locator("video").count():
            page.locator("video").evaluate(
                "(v)=>v.readyState>=1 || new Promise(resolve=>v.addEventListener('loadedmetadata',()=>resolve(true),{once:true}))"
            )
            assert page.locator("video").evaluate("(v)=>v.duration>0")
    click("Settings")
    click("Sign out and clear draft")
    page.get_by_text("Try demo").wait_for()
    assert not errors, errors
    print("Browser flow passed")
