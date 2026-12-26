import os
from playwright.sync_api import expect, sync_playwright
import pytest


@pytest.mark.parametrize("width", [390, 1280])
def test_voice(server, user, call, width):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "msedge"))
        page = browser.new_page(viewport={"width": width, "height": 850})
        page.set_default_timeout(6000)
        page.goto(str(server.base_url))
        h = user()
        page.evaluate("v=>sessionStorage.token=v", h["Authorization"][7:])
        page.add_init_script("""
          window.SpeechRecognition=class {
            start(){ window.rec=this }
            abort(){ this.aborted=true }
          };
          window.said=[];
          speechSynthesis.speak=u=>said.push(u.text);
          speechSynthesis.cancel=()=>window.stopped=true;
        """)
        page.reload()
        field = page.get_by_label("Message Genie")
        mic = page.get_by_label("Dictate message")
        mic.click()
        expect(page.get_by_text("Listening…")).to_be_visible()
        page.evaluate("rec.onspeechend()")
        expect(page.get_by_text("Processing speech…")).to_be_visible()
        page.get_by_label("Cancel dictation").click()
        page.evaluate("rec.onresult({results:[[{transcript:'Confirm order'}]]})")
        expect(field).to_have_value("")
        mic.click()
        page.evaluate("rec.onerror({error:'not-allowed'})")
        expect(
            page.get_by_text("Microphone permission denied", exact=False)
        ).to_be_visible()
        mic.click()
        page.evaluate("rec.onresult({results:[[{transcript:'Confirm order'}]]})")
        expect(field).to_have_value("Confirm order")
        expect(page.locator(".mine")).to_have_count(0)
        field.fill("View cart")
        page.get_by_label("Send").click()
        page.get_by_label("Read reply aloud").click()
        assert page.evaluate("said.length===1 && said[0].startsWith('Cart total')")
        page.get_by_label("Stop playback").click()
        assert page.evaluate("stopped")
        page.get_by_label("Auto-read replies").check()
        field.fill("Show cart")
        page.get_by_label("Send").click()
        page.wait_for_function("said.length===2")
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        page.add_init_script(
            "window.SpeechRecognition=window.webkitSpeechRecognition=undefined"
        )
        page.reload()
        expect(field).to_be_editable()
        expect(mic).to_have_count(0)
        hour = page.evaluate("new Date().getHours()")
        meal = (
            "Breakfast"
            if 5 <= hour < 11
            else "Lunch"
            if 11 <= hour < 16
            else "Evening snack"
            if 16 <= hour < 19
            else "Dinner"
        )
        page.get_by_role("button", name=meal + " ideas").click()
        expect(page.locator(".reply")).to_be_visible()
        if width == 1280:
            # Place outside the page so only the existing SSE feed can update the banner.
            assert call(h, "add_to_cart", dish_id="D0006")["ok"]
            key = call(h, "preview_order")["confirmation_id"]
            assert call(h, "place_order", confirmation_id=key)["ok"]
            expect(page.locator(".tracking")).to_contain_text("placed", timeout=18000)
        browser.close()
