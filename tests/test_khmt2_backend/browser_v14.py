"""Integration smoke with simulated browser devices. Run against a local mock server."""
import os
from playwright.sync_api import sync_playwright, expect

url = os.environ.get("TEST_BASE_URL","http://127.0.0.1:8001")
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"),
                                args=["--use-fake-device-for-media-stream"])
    page = browser.new_page(viewport={"width":393,"height":852},is_mobile=True,has_touch=True,
                            permissions=["microphone","geolocation"],
                            geolocation={"latitude":10.123456,"longitude":106.234567,"accuracy":45})
    errors = []
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.goto(url.rstrip("/")+"/tests/test_khmt2_backend/test_hardware.html")
    def button(k):
        return page.locator(f'[data-action="{k}"]')
    def el(k):
        return page.locator(f'[data-el="{k}"]')
    button("play").click()
    expect(button("speakerPass")).to_be_disabled()
    expect(button("speakerPass")).to_be_enabled(timeout=11000)
    button("speakerPass").click()
    page.evaluate("""async () => {
      const ctx = new AudioContext(); await ctx.resume();
      const osc = ctx.createOscillator(), out = ctx.createMediaStreamDestination();
      osc.connect(out); osc.start(); window.mockDevice = {ctx, osc, out};
      navigator.mediaDevices.getUserMedia = async () => out.stream;
    }""")
    button("mic").click()
    expect(el("wave")).to_be_visible()
    expect(button("play")).to_be_disabled()
    expect(el("recording")).to_be_visible(timeout=9000)
    expect(button("micPass")).to_be_enabled()
    assert el("recording").evaluate("async node=>{await node.play();node.pause();return node.src.startsWith('blob:')}")
    button("micPass").click()
    page.evaluate("""() => {
        window.DeviceOrientationEvent = class extends Event {};
        window.tilt = (beta,gamma) => window.dispatchEvent(Object.assign(new Event('deviceorientation'),{beta,gamma}));
    }""")
    button("orientation").click()
    page.evaluate("tilt(0,0);tilt(20,0)")
    assert page.evaluate("tester.getStatus().orientation") is None
    page.evaluate("tilt(20,25)")
    assert page.evaluate("tester.getStatus().orientation")
    button("location").click()
    expect(el("locationMsg")).to_contain_text("45 m")
    assert "10.123456" not in page.locator("body").inner_text()
    page.evaluate("tester.set('touch',true);tester.set('deadPixel',false)")
    page.check("#share")
    with page.expect_response("**/api/v1/audit?share=true") as req:
        page.click("#submit")
    assert set(req.value.request.post_data_json)=={"phone_model","screen_touch_ok","screen_dead_pixel","speaker_mic_ok","gyro_gps_ok"}
    expect(page.locator("#price")).to_contain_text("8.965.000")
    if req.value.headers.get("x-passport-path"):
        with page.expect_popup() as popup:
            page.click("#open")
        expect(popup.value.locator("body")).to_contain_text("8.965.000")
        assert popup.value.evaluate("document.documentElement.scrollWidth <= innerWidth")
        popup.value.close()
    page.check("#badTouch")
    page.check("#badScreen")
    page.click("#mock")
    expect(page.locator("#price")).to_contain_text("6.465.000")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    button("reset").click()
    assert el("recording").get_attribute("src") is None
    expect(page.locator("#card")).to_be_hidden()
    page.evaluate("""() => {
        navigator.mediaDevices.getUserMedia = async () => {throw new DOMException('','NotAllowedError')};
        navigator.geolocation.getCurrentPosition = (ok,fail) => fail({code:1});
        window.DeviceOrientationEvent.requestPermission = async () => 'denied';
    }""")
    for key in ("mic","orientation","location"):
        button(key).click()
        expect(button(key+"Fail")).to_be_disabled()
        assert page.evaluate("tester.getStatus()")[key] is None
    assert not errors,errors
    browser.close()
print("PASS simulated speaker, mic playback, motion, location, audit, sharing configuration, combined fault, reset and denied permissions")
