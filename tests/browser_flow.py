"""Run against a disposable local instance. Creates then deletes test drafts."""

import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def exercise(page, base):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("dialog", lambda dialog: dialog.accept())
    page.goto(base, wait_until="networkidle")

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def capture(name):
        if os.environ.get("SCREEN_DIR"):
            page.screenshot(
                path=os.path.join(os.environ["SCREEN_DIR"], name + ".png"), full_page=True
            )

    page.locator(".printPhoto").click()
    button("Step 3").click()
    expect(page.locator(".look")).to_contain_text("orange")
    button("Cook mode").click()
    button("Next step").click()
    expect(page.locator(".readStep")).to_contain_text("Warm")
    page.keyboard.press("Escape")
    with page.expect_download() as download:
        button("Export JSON").click()
    assert download.value.suggested_filename.endswith(".json")
    page.locator(".toolbar a").click()
    for width in (320, 390, 768, 1024, 1440):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert page.evaluate(
            "document.querySelector('nav').getBoundingClientRect().bottom<=document.querySelector('header').getBoundingClientRect().bottom"
        )
    button("Upload video").click()
    capture("dialog")
    page.locator("input[type=file]").set_input_files(
        Path(__file__).parent / "fixtures/speech.mp4"
    )
    page.get_by_label("Recipe name").fill("Test chai")
    page.get_by_label("Cook’s name").fill("Test kitchen")
    page.locator("select").select_option("en")
    if not os.getenv("BROWSER_ASR"):
        page.locator("input[type=checkbox]").check()
        page.locator("textarea").fill(
            "00:00 Add two cups of milk.\n00:03 Stir until it starts to boil.\n00:06 Add a little sugar."
        )
    button("Create recipe").click()
    expect(page.locator(".editor")).to_be_visible(timeout=90000)
    expect(page.get_by_label("Recipe name")).to_have_value("Test chai")
    page.wait_for_timeout(350)
    print("Media state", page.locator("video").evaluate("el=>[el.readyState,el.error?.message]"))
    assert page.locator("video").evaluate("el=>!el.error")
    button("½× speed").click()
    assert page.locator("video").evaluate("el=>el.playbackRate") == 0.5
    page.locator(".compare summary").click()
    assert page.locator(".compare img").count() == 2
    page.locator(".compare summary").click()
    capture("editor")
    button("Step 2").click()
    page.locator(".filmstrip button").first.click()
    page.get_by_label("What to look for").fill("Watch for small bubbles.")
    page.get_by_label("I checked this step").check()
    page.locator("details.ingredients summary").click()
    button("Add ingredient").click()
    page.locator(".ingredient").last.locator("input").first.fill("Tea")
    button("Save").click()
    expect(button("Saved")).to_be_visible()
    page.reload(wait_until="networkidle")
    button("Step 2").click()
    expect(page.get_by_label("What to look for")).to_have_value("Watch for small bubbles.")
    page.set_viewport_size({"width": 390, "height": 856})
    capture("editor-mobile")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    button("Cook mode").click()
    button("Next step").click()
    expect(page.locator(".readStep")).to_contain_text("small bubbles")
    page.keyboard.press("Escape")
    page.locator(".toolbar a").click()
    page.get_by_label("Search cookbook").fill("Test chai")
    page.get_by_role("button", name="Delete Test chai").first.click()
    expect(page.locator(".shelf article")).to_have_count(0)
    page.locator("header .brand").click()
    print("Recipe creation, review, save, export, cooking and removal passed")
    button("Record").click()
    page.locator("button", has_text="Start recording").click(timeout=7000)
    page.wait_for_timeout(2200)
    page.locator("button", has_text="Stop").click()
    expect(page.locator(".filename")).to_contain_text("kitchen.")
    page.get_by_label("Recipe name").fill("Test recording")
    page.locator("input[type=checkbox]").check()
    page.locator("textarea").fill("00:00 Mix a little ghee.")
    button("Create recipe").click()
    expect(page.locator(".editor")).to_be_visible(timeout=15000)
    page.locator(".toolbar a").click()
    page.get_by_role("button", name="Delete Test recording").first.click()
    expect(page.locator(".shelf article")).to_have_count(0)
    print("MediaRecorder and WebM processing passed")
    assert not errors, errors


if __name__ == "__main__":
    with sync_playwright() as runner:
        browser = runner.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH"),
            args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"],
        )
        exercise(browser.new_page(), os.getenv("BASE_URL", "http://127.0.0.1:8000"))
        browser.close()
