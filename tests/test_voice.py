import os

import pytest
from playwright.sync_api import expect, sync_playwright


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
            stop(){ this.stops=(this.stops||0)+1 }
            abort(){ this.aborted=true }
            result(...parts) {
              this.onresult({results:parts.map(([transcript,isFinal]) =>
                Object.assign([{transcript}],{isFinal}))})
            }
          };
          window.said=[];
          speechSynthesis.speak=u=>said.push(u.text);
          speechSynthesis.cancel=()=>window.stopped=true;
        """)
        page.reload()
        field = page.get_by_label("Message Genie")
        mic = page.get_by_label("Dictate message")
        finish = page.get_by_role("button", name="Stop Recording")
        field.fill("Please")
        mic.click()
        assert page.evaluate("rec.continuous && rec.interimResults")
        expect(page.get_by_text("Listening…")).to_be_visible()
        page.evaluate("rec.result(['Find',true])")
        page.evaluate("rec.onspeechend()")
        expect(page.get_by_text("Processing speech…")).to_be_visible()
        assert page.evaluate("!rec.aborted && !rec.stops")
        page.evaluate("rec.result(['Find',true],['vegetable',false])")
        expect(field).to_have_value("Please Find vegetable")
        page.evaluate("rec.result(['Find',true],['vegetarian',true],['bir',false])")
        expect(field).to_have_value("Please Find vegetarian bir")
        finish.click()
        assert page.evaluate("rec.stops===1 && !rec.aborted")
        expect(page.get_by_label("Send")).to_be_disabled()
        page.evaluate("""() => {
          for(let i=0;i<2;i++) rec.result(['Find',true],['vegetarian',true],['biryani',true]);
          rec.onend();
        }""")
        expect(field).to_have_value("Please Find vegetarian biryani")
        expect(field).to_be_editable()
        expect(page.locator(".mine")).to_have_count(0)
        mic.click()
        page.evaluate("rec.result(['discard this',false])")
        page.get_by_label("Cancel dictation").click()
        page.evaluate("rec.onresult({results:[[{transcript:'Confirm order'}]]})")
        expect(field).to_have_value("Please Find vegetarian biryani")
        for error, message in [
            ("no-speech", "No speech detected"),
            ("network", "Speech network error"),
        ]:
            mic.click()
            page.evaluate("error=>rec.onerror({error})", error)
            expect(page.get_by_text(message, exact=False)).to_be_visible()
        if width == 1280:
            mic.click()
            expect(page.get_by_text("Finishing recording…")).to_be_visible(
                timeout=12000
            )
            page.evaluate("rec.onend()")
            expect(
                page.get_by_text("Recording stopped after silence", exact=False)
            ).to_be_visible()
        field.fill("")
        mic.click()
        page.evaluate("rec.onerror({error:'not-allowed'})")
        expect(
            page.get_by_text("Microphone permission denied", exact=False)
        ).to_be_visible()
        mic.click()
        page.evaluate("rec.onresult({results:[[{transcript:'Confirm order'}]]})")
        page.evaluate("rec.onend()")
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


@pytest.mark.parametrize("width", [390, 1280])
def test_conversation(server, user, call, width):
    h = user(diet="veg", budget=500)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "msedge"))
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.set_default_timeout(10000)
        posts = []
        page.on(
            "request",
            lambda req: (
                posts.append(req.post_data_json)
                if req.url.endswith("/api/chat")
                else None
            ),
        )
        page.goto(str(server.base_url))
        page.evaluate("v=>sessionStorage.token=v", h["Authorization"][7:])
        page.add_init_script("""
            window.starts=0;
            window.SpeechRecognition=class{
              start(){window.rec=this;starts++}
              abort(){this.aborted=true}
              stop(){this.onend();this.onend()}
              result(...words){this.onresult({results:words.map(t=>Object.assign([{transcript:t}],{isFinal:true}))})}
            };
            speechSynthesis.speak=u=>window.audioReply=u;
            speechSynthesis.cancel=()=>{};
        """)
        page.reload()
        start = page.get_by_role("button", name="Voice Conversation", exact=True)
        end = page.get_by_role("button", name="End Voice Conversation")
        field = page.get_by_label("Message Genie")
        page.get_by_label("Speech pause").select_option("1000")
        start.click()
        page.evaluate(
            "rec.result('Find');rec.onspeechend();rec.result('Find','vegetarian biryani')"
        )
        expect(field).to_have_value("Find vegetarian biryani")
        page.wait_for_function("window.audioReply!==undefined")
        assert posts == [{"text": "Find vegetarian biryani", "voice": True}]
        assert page.evaluate("starts===1 && !!audioReply.text")
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        page.evaluate("audioReply.onend();audioReply.onend()")
        page.wait_for_function("starts===2")
        page.evaluate("rec.result('Confirm order');rec.onend()")
        expect(page.get_by_text("Awaiting confirmation", exact=True)).to_be_visible()
        assert len(posts) == 1
        end.click()
        field.fill("")
        start.click()
        page.evaluate(
            "rec.onresult({results:[Object.assign([{transcript:'Find dosa'}],{isFinal:false})]});rec.onend()"
        )
        page.get_by_role("button", name="Resume").click()
        page.evaluate("rec.onerror({error:'not-allowed'})")
        expect(
            page.get_by_text("Microphone permission denied", exact=False)
        ).to_be_visible()
        page.get_by_role("button", name="Resume").click()
        page.evaluate("rec.result('Find dosa');rec.onspeechend()")
        end.click()
        page.evaluate("rec.onend();audioReply.onend()")
        expect(field).to_be_editable()
        assert len(posts) == 1 and not call(h, "track_order")["orders"]
        assert not call(h, "view_cart")["cart"]["items"]
        field.fill("")
        start.click()
        page.evaluate("window.audioReply=null;rec.result('View cart');rec.onend()")
        page.wait_for_function("!!window.audioReply")
        end.click()
        page.evaluate("audioReply.onend()")
        expect(start).to_be_visible()
        page.evaluate("window.before=starts")
        page.wait_for_timeout(500)
        assert page.evaluate("starts===before")
        assert len(posts) == 2
        browser.close()


def exercise_order(page, base, token, state, *, approve=False):
    """Mock only speech. Verify server state with independent authenticated reads."""
    page.set_default_timeout(45000)
    requests = []
    page.on(
        "request",
        lambda r: (
            requests.append(r.post_data_json["text"])
            if r.url.endswith("/api/chat")
            else None
        ),
    )
    page.goto(base)
    page.evaluate("v=>sessionStorage.token=v", token)
    page.add_init_script("""
      window.starts=0;
      window.SpeechRecognition=class {
        start(){window.rec=this; starts++}
        abort(){this.aborted=true}
        stop(){this.onend();this.onend()}
        say(text){this.onresult({results:[Object.assign([{transcript:text}],{isFinal:true})]});this.onspeechend()}
      };
      speechSynthesis.speak=u=>window.reply=u;
      speechSynthesis.cancel=()=>{};
    """)
    page.reload()
    page.get_by_label("Speech pause").select_option("1000")
    page.get_by_role("button", name="Voice Conversation", exact=True).click()

    def phase(name):
        expect(page.locator(".conversation strong")).to_have_text(name, timeout=45000)

    def cart():
        return state("view_cart")["cart"]

    def say(text, manual=False):
        n = len(requests)
        starts = page.evaluate("starts")
        if manual:
            page.get_by_label("Message Genie").fill(text)
            page.get_by_label("Send").click()
        else:
            phase("Listening")
            page.evaluate("text=>rec.say(text)", text)
        if text == "Preview order":
            expect(page.locator(".modal")).to_be_visible(timeout=45000)
            phase("Awaiting confirmation")
        else:
            phase("Speaking")
            assert page.evaluate("starts") == starts
            assert page.evaluate("!!reply.text")
            page.evaluate("reply.onend();reply.onend()")
            phase("Listening")
            assert page.evaluate("starts") == starts + 1
        assert requests[n:] == [text]

    before = cart()
    say("Find vegetarian biryani under 300 rupees without peanuts")
    cards = page.locator(".dish")
    ids = cards.evaluate_all("els=>els.map(el=>el.dataset.dishId)")
    assert ids and len(ids) == len(set(ids))
    assert cart() == before
    say("Add the first option to my cart")
    added = cart()
    assert [(d["id"], d["quantity"]) for d in added["items"]] == [(ids[0], 1)]
    assert added["version"] == before["version"] + 1 and added["budget"] == 300
    assert "peanut" in added["limits"]["avoid"] and "veg" in added["limits"]["diets"]
    assert str(added["total"]) in page.evaluate("reply.text")
    say("Make it two")
    assert cart() == added and "budget" in page.evaluate("reply.text").lower()
    say("Replace it with something less spicy")
    assert cards.evaluate_all("els=>els.map(el=>el.dataset.dishId)") == ids
    current = cart()
    if current != added:
        assert current["version"] == added["version"] + 1
        line = current["items"][0]
        assert (
            line["spice_level"] < added["items"][0]["spice_level"]
            and line["restaurant_id"] == added["items"][0]["restaurant_id"]
        )
        assert (
            line["veg_type"] == "veg"
            and "peanut" not in line["allergens"]
            and current["total"] <= 300
        )
    else:
        assert "?" in page.evaluate("reply.text")
    say("Show my cart")
    assert cart() == current and str(current["total"]) in page.evaluate("reply.text")
    say("Preview order")
    assert cart() == current and not state("track_order")["orders"]
    count = len(requests)
    page.evaluate("rec.say('Confirm order');rec.onend()")
    page.get_by_label("Close").click()
    page.get_by_role("button", name="Resume").click()
    phase("Listening")
    page.evaluate("rec.say('Confirm order')")
    phase("Awaiting confirmation")
    assert len(requests) == count and not state("track_order")["orders"]
    say("Show my cart", manual=True)
    assert cart() == current and not state("track_order")["orders"]
    assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
    if approve:
        say("Preview order")
        page.get_by_role("button", name="Confirm order").click()
        expect(page.locator(".current")).to_have_text("PLACED", timeout=15000)
        assert len(state("track_order")["orders"]) == 1 and not cart()["items"]
    else:
        page.get_by_role("button", name="End Voice Conversation").click()
    return len(requests), len(ids), current["total"]


@pytest.mark.parametrize("width", [390, 1280])
def test_voice_checkout(server, user, call, width):
    h = user(city="Hyderabad", budget=2000)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "msedge"))
        page = browser.new_page(viewport={"width": width, "height": 850})
        exercise_order(
            page,
            str(server.base_url),
            h["Authorization"][7:],
            lambda name: call(h, name),
            approve=True,
        )
        browser.close()
