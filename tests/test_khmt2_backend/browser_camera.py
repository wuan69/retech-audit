"""Simulate camera controls with canvas streams on a local mock sandbox."""
import os
from playwright.sync_api import sync_playwright, expect

URL = os.environ.get("TEST_BASE_URL","http://127.0.0.1:8001")
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    page = browser.new_page(viewport={"width":393,"height":852}, is_mobile=True, has_touch=True)
    errors, posts = [], []
    page.on("pageerror",lambda err: errors.append(str(err)))
    page.on("request",lambda r: posts.append(r.url) if r.method=="POST" else None)
    page.goto(URL.rstrip("/")+"/tests/test_khmt2_backend/test_hardware.html",wait_until="networkidle")
    def cam(key):
        return page.locator(f'[data-cam="{key}"]')
    expect(cam("results")).to_be_visible()
    posts.clear()
    page.evaluate("""() => {
      window.tracks=[];
      window.scenario="denied";
      navigator.mediaDevices.getUserMedia=async opts=>{
        if(opts.audio!==false)throw Error("Unexpected microphone");
        if(scenario==="denied")throw new DOMException("","NotAllowedError");
        const side=opts.video.facingMode.exact;
        const c=document.createElement("canvas");
        c.width=480; c.height=360;
        const ctx=c.getContext("2d");
        const draw=()=>{
          ctx.fillStyle=side==="environment"?"#aaa":"#111";
          ctx.fillRect(0,0,480,360);
          if(side==="environment"){
            ctx.fillStyle="#202020";ctx.font="bold 50px sans-serif";ctx.fillText("ReTech",120,180);
          }
        };
        draw();
        const stream=c.captureStream(20), track=stream.getVideoTracks()[0];
        const timer=setInterval(()=>track.readyState==="ended"?clearInterval(timer):draw(),70);
        tracks.push(track);
        const settings={deviceId:side,facingMode:scenario==="wrong"?"user":side,torch:false,zoom:1};
        track.getSettings=()=>({...settings});
        track.getCapabilities=()=>side==="environment"?{torch:true,zoom:{min:1,max:4,step:.5},focusMode:["continuous"]}:{};
        track.applyConstraints=async options=>Object.assign(settings,options.advanced[0]);
        if(scenario==="slow")await new Promise(resolve=>window.continueCam=resolve);
        return stream;
      };
    }""")
    cam("environment").click()
    expect(cam("message")).to_contain_text("Chưa cấp quyền")
    assert page.evaluate("tester.getCameraStatus().rear_camera_ok") is None
    page.evaluate("scenario='wrong'")
    cam("environment").click()
    expect(cam("message")).to_contain_text("Không phân biệt")
    assert page.evaluate("tracks.every(t=>t.readyState==='ended')")
    page.evaluate("scenario='slow'")
    cam("environment").click()
    cam("stop").click()
    page.evaluate("continueCam();scenario='ok'")
    page.wait_for_function("tracks.every(t=>t.readyState==='ended')")
    cam("environment").click()
    expect(cam("snap")).to_be_visible()
    cam("torch").click()
    expect(cam("torch")).to_have_text("Tắt đèn")
    cam("focus").click()
    cam("zoom").evaluate("el=>{el.value=2;el.dispatchEvent(new Event('change'));}")
    expect(cam("factor")).to_contain_text("2×")
    assert page.evaluate("tracks.at(-1).getSettings().focusMode==='continuous'")
    cam("user").click()
    expect(cam("snap")).to_be_visible()
    expect(cam("torch")).to_be_hidden()
    assert page.evaluate("tracks.at(-2).readyState==='ended'")
    cam("snap").click()
    expect(cam("metrics")).to_contain_text("Ảnh tối")
    cam("again").click()
    cam("snap").click()
    cam("fail").click()
    cam("environment").click()
    cam("snap").click()
    expect(cam("metrics")).to_contain_text("Có chi tiết")
    cam("pass").click()
    expect(page.locator("#summary")).to_contain_text("Camera 2/2")
    assert page.evaluate("tester.getCameraStatus()")==dict(front_camera_ok=False,rear_camera_ok=True)
    assert cam("still").evaluate("c=>c.width===0")
    assert page.evaluate("tracks.every(t=>t.readyState==='ended')")
    assert not posts, posts
    page.evaluate("""() => {
      for(const key of Object.keys(tester.getStatus()))tester.set(key,key!=='deadPixel');
    }""")
    with page.expect_response("**/api/v1/audit") as req:
        page.click("#submit")
    assert set(req.value.request.post_data_json)=={"phone_model","screen_touch_ok","screen_dead_pixel","speaker_mic_ok","gyro_gps_ok"}
    expect(page.locator("#cameraResult")).to_contain_text("Camera trước · Không đạt")
    expect(page.locator("#price")).to_contain_text("8.965.000")
    page.click("#mock")
    expect(page.locator("#cameraResult")).to_be_hidden()
    cam("user").click()
    expect(cam("live")).to_be_visible()
    page.click('[data-action="reset"]')
    expect(page.locator("#summary")).to_contain_text("Camera 0/2")
    assert page.evaluate("tracks.every(t=>t.readyState==='ended')")
    cam("environment").click()
    expect(cam("live")).to_be_visible()
    page.evaluate("window.dispatchEvent(new Event('pagehide'))")
    assert page.evaluate("tracks.every(t=>t.readyState==='ended')")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errors,errors
    browser.close()
print("PASS simulated camera permissions, wrong side, cancel, controls, switch, capture, results, privacy and cleanup")
