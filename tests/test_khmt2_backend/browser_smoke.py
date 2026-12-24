"""Optional browser smoke test, requires playwright + Chromium and a running server.
Run: python -m tests.test_khmt2_backend.browser_smoke
Can set CHROMIUM_PATH to system Chromium instead of downloaded browser.
Tests UI events and API only, not the physical components.
"""
import os
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

URL = os.getenv("TEST_BASE_URL", "http://127.0.0.1:8000")

with sync_playwright() as p:
    kwargs = {"headless": True}
    if os.getenv("CHROMIUM_PATH"):
        kwargs["executable_path"] = os.environ["CHROMIUM_PATH"]
    browser = p.chromium.launch(**kwargs)
    page = browser.new_page(viewport={"width":390,"height":844}, device_scale_factor=2, has_touch=True, is_mobile=True)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    if os.getenv("OFFLINE_SMOKE") == "1":
        # No navigation: test the DOM with a response obtained from FastAPI TestClient.
        from fastapi.testclient import TestClient
        from backend.main import app
        from tests.contracts import MOCK_CLIENT_INPUT
        with TestClient(app) as client:
            session = client.post("/api/v1/device-session").json()
            client.headers["X-Device-Session"]=session["session_id"]
            result = client.post("/api/v1/audit", json=MOCK_CLIENT_INPUT)
            assert result.status_code == 200
            body = result.json()
        root = Path(__file__).resolve().parents[2]
        html = Path(__file__).with_name("test_hardware.html").read_text(encoding="utf-8")
        js = (root / "frontend/assets/hardware_test.js").read_text(encoding="utf-8")
        fixture = json.dumps(body, ensure_ascii=True).replace("<", "\\u003c")
        script = ("const fixtures=" + json.dumps({"/health":{"audit_mode":"mock"},"/api/v1/device-session":session,"/api/v1/audit":body}).replace("<","\\u003c")
                  + ";window.fetch=async url=>new Response(JSON.stringify(fixtures[url]));\n" + js)
        html = html.replace('<script src="../../frontend/assets/hardware_test.js?v=160"></script>', '<script>' + script + '</script>')
        page.set_content(html, wait_until="load")
    else:
        page.goto(URL.rstrip("/")+"/tests/test_khmt2_backend/test_hardware.html", wait_until="networkidle")
    expect(page.locator("#model")).to_have_text("iPhone 13 128GB")
    assert page.locator("select#model").count()==0
    expect(page.locator("#submit")).to_be_disabled()
    canvas = page.locator('[data-el="canvas"]')
    canvas.scroll_into_view_if_needed()
    rect = canvas.bounding_box()
    for y in range(10):
        for x in range(6):
            page.touchscreen.tap(rect["x"]+(x+.5)*rect["width"]/6,rect["y"]+(y+.5)*rect["height"]/10)
    expect(page.locator('[data-status="touch"]')).to_have_text("Đạt")
    def action(name):
        return page.locator(f'[data-action="{name}"]')

    def hold():
        page.mouse.move(2, 2)
        page.mouse.down()
        page.wait_for_timeout(1100)
        page.mouse.up()

    progress = page.locator('[data-el="touchCount"]')
    action("touchFull").click()
    expect(progress).to_contain_text("0/60")
    page.touchscreen.tap(2, 2)
    page.touchscreen.tap(2, 2)
    expect(progress).to_contain_text("1/60")
    hold()
    expect(page.locator('[data-status="touch"]')).to_have_text("Chưa xác định")
    expect(canvas).to_have_css("height", "340px")
    canvas.tap(position={"x":125, "y":140})
    expect(page.locator('[data-el="touchCount"]')).to_contain_text("1/60")
    # Exercise browsers with no native fullscreen API.
    page.evaluate("document.querySelector('[data-el=touchStage]').requestFullscreen = undefined")
    action("touchFull").click()
    expect(progress).to_contain_text("0/60")
    page.touchscreen.tap(388, 842)
    expect(progress).to_contain_text("1/60")
    page.set_viewport_size({"width":844, "height":390})
    expect(progress).to_contain_text("0/60")
    page.set_viewport_size({"width":390, "height":844})
    expect(canvas).to_have_css("height", "844px")
    assert canvas.bounding_box() == dict(x=0, y=0, width=390, height=844)
    session = page.context.new_cdp_session(page)
    for i in range(6):
        session.send("Input.dispatchTouchEvent", {
            "type": "touchMove" if i else "touchStart",
            "touchPoints": [{"x": 32 + 65*i, "y": 33}],
        })
    session.send("Input.dispatchTouchEvent", {"type":"touchEnd", "touchPoints":[]})
    expect(progress).to_contain_text("6/60")
    session.detach()
    for y in range(1, 10):
        for x in range(6):
            page.touchscreen.tap(65*(x+.5), 84.4*(y+.5))
    expect(progress).to_contain_text("60/60")
    expect(canvas).to_have_css("height", "340px")
    expect(page.locator('[data-status="touch"]')).to_have_text("Đạt")
    assert page.evaluate("document.body.style.overflow") == ""
    page.locator('[data-action="screenStart"]').click()
    hold()
    expect(action("screenPass")).to_be_disabled()
    action("screenStart").click()
    screen = page.locator('[data-el="screen"]')
    for color in ["255, 0, 0","0, 255, 0","0, 0, 255","255, 255, 255","0, 0, 0"]:
        expect(screen).to_have_css("background-color", f"rgb({color})")
        expect(screen).to_be_empty()
        screen.tap()
    expect(screen).to_be_hidden()
    page.locator('[data-action="screenPass"]').click()
    expect(page.locator('[data-status="deadPixel"]')).to_have_text("Không thấy lỗi")
    expect(page.locator("#submit")).to_be_disabled()
    page.locator("#mock").click()
    expect(page.locator("#apiStatus")).to_contain_text("HTTP 200")
    expect(page.locator("#response")).to_contain_text('8965000')
    expect(page.locator("#qr")).to_be_visible()
    assert not errors, errors
    page.locator('[data-action="reset"]').click()
    expect(page.locator('[data-status="touch"]')).to_have_text("Chưa xác định")
    expect(page.locator('[data-status="deadPixel"]')).to_have_text("Chưa xác định")
    if os.getenv("OFFLINE_SMOKE")!="1":
        old=page.evaluate("device.session_id")
        page.once("dialog",lambda dialog:dialog.accept())
        page.click("#start")
        page.wait_for_function("old => device && device.session_id !== old",arg=old)
        expect(page.locator("#summary")).to_contain_text("0/6")
        assert page.request.post(URL+"/api/v1/audit",headers={"X-Device-Session":old},data=page.evaluate("({...mock,phone_model:device.phone_model})")).status==401
    browser.close()
print("Browser smoke: PASS (touch events, 5 colors, incomplete-result guard, mock API/QR, reset). Mode: " + ("offline response fixture" if os.getenv("OFFLINE_SMOKE") == "1" else "live local server"))
