import os
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright


@pytest.mark.skipif(
    not Path("web/dist/index.html").exists(), reason="build frontend first"
)
@pytest.mark.parametrize("width", [1280, 390])
def test_browser(server, width):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel=os.getenv("BROWSER_CHANNEL", "msedge"), headless=True
        )
        page = browser.new_page(viewport={"width": width, "height": 850})
        page.set_default_timeout(15000)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(str(server.base_url))

        def click(text):
            page.get_by_text(text, exact=False).first.click()

        click("New to Twiggy")
        for k, v in dict(
            email=f"browser{width}@example.org",
            password="test-pass",
            address="City centre",
            budget="5000",
        ).items():
            page.locator(f'[name="{k}"]').fill(v)
        page.get_by_role("button", name="Create account", exact=True).click()
        page.get_by_label("Profile").click()
        page.locator("[name=budget]").fill("10000")
        click("Save preferences")
        expect(page.locator(".modal")).not_to_be_visible()
        page.get_by_label("Profile").click()
        expect(page.locator("[name=budget]")).to_have_value("10000")
        click("Sign out")
        page.locator("[name=email]").fill(f"browser{width}@example.org")
        page.locator("[name=password]").fill("test-pass")
        page.get_by_role("button", name="Sign in", exact=True).click()
        click("Find me a dosa")
        page.locator(".kitchens button").first.click()
        expect(page.get_by_text("get menu")).to_be_visible()
        page.locator(".dish button").last.click()
        expect(page.get_by_text("add to cart")).to_be_visible()
        if width < 800:
            page.locator(".mobile").click()
        page.get_by_role("button", name="decrease").click()
        expect(page.get_by_text("Your cart is empty").last).to_be_visible()
        if width < 800:
            page.get_by_label("Close").click()
        page.locator(".dish button").last.click()
        if width < 800:
            page.locator(".mobile").click()
        page.get_by_role("button", name="increase").click()
        if width < 800:
            page.get_by_label("Close").click()
        page.get_by_label("Message Genie").fill("make it 20")
        page.get_by_label("Send").click()
        expect(page.get_by_text("edit cart")).to_be_visible()
        if width < 800:
            page.locator(".mobile").click()
        page.get_by_role("button", name="Review order").click()
        expect(page.get_by_text("Orders over")).to_be_visible()
        click("Confirm order")
        expect(page.locator(".modal")).to_be_visible()
        page.get_by_role("button", name="Confirm again").click()
        expect(page.locator(".current")).to_have_text("PLACED")
        expect(page.locator(".tracking")).to_contain_text("placed")
        click("Cancel order")
        expect(page.get_by_text("Cancelled", exact=True)).to_be_visible()
        expect(page.locator(".tracking")).to_contain_text("cancelled")
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        assert not errors
        browser.close()
