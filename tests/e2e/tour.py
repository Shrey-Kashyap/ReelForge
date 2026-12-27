"""Run against the static demo. No credentials needed."""
import json
import os
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROME"), args=["--no-sandbox"])
    for width in [360, 390, 1360]:
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.set_default_timeout(6000)
        errors, traffic = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: traffic.append(r.url))
        page.goto("http://127.0.0.1:8788")

        def click(name):
            page.get_by_role("button", name=name, exact=True).click()

        def check(step):
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), step
            assert page.locator(".tourBar .green").bounding_box()["y"] < 800
            if os.getenv("SHOTS"):
                page.screenshot(path=f"/tmp/tour-{width}-{step}.png")

        click("Try demo")
        check(1)
        page.get_by_label("Try your channel name").fill("My channel")
        click("Choose series")
        check(2)
        page.get_by_role("button", name="An echo in the machine", exact=False).click()
        click("Open editor")
        check(3)
        assert "You tap" in page.get_by_label("Narration 1", exact=True).input_value()
        page.get_by_label("Narration 1", exact=True).fill("My new hook")
        click("Review Short")
        check(4)
        page.get_by_text("Read edited narration").click()
        page.get_by_text("My new hook").wait_for()
        click("Plan upload")
        check(5)
        page.get_by_label("Made for kids?").select_option("No")
        with page.expect_download() as reminder:
            click("Download reminder (.ics)")
        assert "Made for kids? No" in reminder.value.path().read_text()
        click("View analytics")
        check(6)
        assert page.get_by_text("Unavailable", exact=True).count()==6
        with page.expect_download() as draft:
            click("Download script JSON")
        assert json.loads(draft.value.path().read_text())["scenes"][0]["text"]=="My new hook"
        click("Back")
        click("3 Studio")
        assert page.get_by_label("Narration 1",exact=True).input_value()=="My new hook"
        click("Exit demo")
        page.get_by_text("Try demo").wait_for()
        assert not errors, errors
        assert not any("/api/" in url for url in traffic)
        print(width,"passed")
        page.close()
