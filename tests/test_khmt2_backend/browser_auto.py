"""Live local mock/replay UI. Synthetic browser signals, no actual hardware or AI."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
    page=browser.new_page(viewport={'width':393,'height':852},is_mobile=True,has_touch=True)
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.set_default_timeout(7000)
    page.goto(os.getenv('TEST_BASE_URL','http://127.0.0.1:8001'),wait_until='networkidle')
    loc=page.locator
    assert page.evaluate("auditMode") in ("mock","replay")
    page.get_by_text('Kiểm định',exact=True).click()
    loc('#btnStartSession').click()
    for name in ['front','back','left','right','battery']:
        loc('#f_'+name).set_input_files(Path('tests/sample_phones/phone_01')/(name+'.jpg'))
    expect(loc('#btnToHardware')).to_be_enabled(timeout=20000)
    loc('#btnToHardware').click()
    expect(loc('#btnSubmit')).to_be_disabled()
    assert not loc('#viewHardware input[type=checkbox]').count()
    loc('[data-el=canvas]').scroll_into_view_if_needed()
    box=loc('[data-el=canvas]').bounding_box()
    for y in range(10):
        for x in range(6):
            page.mouse.click(box['x']+(x+.5)*box['width']/6,box['y']+(y+.5)*box['height']/10)
    loc('[data-action=screenStart]').click()
    for i in range(5):
        loc('[data-el=screen]').tap()
    loc('[data-action=screenPass]').click()
    page.evaluate("""()=>{
        navigator.mediaDevices.getUserMedia=async q=>{
          if(q.audio || q.video.facingMode.exact==='user')throw new DOMException('', 'NotAllowedError');
          const c=document.createElement('canvas'),ctx=c.getContext('2d');
          c.width=c.height=240;
          const s=c.captureStream(20);
          const timer=setInterval(()=>{
            if(!s.active)clearInterval(timer);
            ctx.fillStyle='#aaa';ctx.fillRect(0,0,240,240);
            ctx.fillStyle='#222';ctx.font='30px sans-serif';ctx.fillText('TEST',30,120);
          },40);
          return s;
        };
        navigator.geolocation.getCurrentPosition=ok=>ok({coords:{accuracy:20}});
    }""")
    if page.evaluate("auditMode")== "mock":
        # Route oscillator output into a synthetic input for the three-band test.
        page.evaluate("""()=>{
          const native=window.AudioContext, original=navigator.mediaDevices.getUserMedia;
          window.AudioContext=class extends native {
            constructor(){
              super();
              const loop=this.createMediaStreamDestination();
              navigator.mediaDevices.getUserMedia=async()=>loop.stream;
              this.createGain=()=>{const g=super.createGain();g.connect(loop);return g;};
            }
          };
          window.restoreAudio=()=>{window.AudioContext=native;navigator.mediaDevices.getUserMedia=original;};
        }""")
        loc('#audio').click()
        page.wait_for_function("diagnostics.values.audio?.tones?.length===3")
        assert page.evaluate("Math.min(...diagnostics.values.audio.tones)>=10")
        page.evaluate("restoreAudio()")
        loc('[data-action=reset]').click()
        expect(loc('#progress')).to_have_js_property('value',0)
        loc('[data-el=canvas]').click()
        loc('[data-action=touchFail]').click()
        loc('[data-action=screenStart]').click()
        for i in range(5):
            loc('[data-el=screen]').tap()
        loc('[data-action=screenPass]').click()
    loc('#audio').click()
    page.evaluate("""()=>{window.DeviceOrientationEvent.requestPermission=async()=>"granted";}""")
    loc('#motion').click()
    expect(loc("#motion + p")).to_contain_text("Nghiêng máy")
    page.evaluate("""()=>{for(const n of [0,10,25])window.dispatchEvent(
      new DeviceOrientationEvent('deviceorientation',{beta:n,gamma:n}));}""")
    loc('#location').click()
    loc('[data-cam=environment]').click()
    loc('[data-cam=snap]').click()
    expect(loc('[data-cam=results]')).to_contain_text('Đã lấy 3 mẫu')
    loc('[data-cam=user]').click()
    expect(loc('#btnSubmit')).to_be_enabled()
    if page.evaluate("auditMode")=="replay":
        # A rejected upload can be replaced without repeating seven measurements.
        page.route("**/audit/measured*",lambda route: route.fulfill(status=422,
             headers={"X-Audit-Rejection":"image"},json={"detail":"Ảnh bị lóa."}),times=1)
        loc("#btnSubmit").click()
        expect(loc("#visionError")).to_have_text("Ảnh bị lóa.")
        loc("#f_front").set_input_files(Path("tests/sample_phones/phone_01/front.jpg"))
        expect(loc("#btnToHardware")).to_be_enabled(timeout=20000)
        loc("#btnToHardware").click()
        expect(loc("#progress")).to_have_js_property("value",7)
        expect(loc("#btnSubmit")).to_be_enabled()
    with page.expect_response('**/audit/measured*',timeout=70000) as response:
        loc('#btnSubmit').click()
    assert response.value.ok, response.value.text()[:150]
    expect(loc('#resHw')).to_contain_text('1/60' if page.evaluate('auditMode')=='mock' else '60/60')
    for k in ('Mic: Chưa rõ','Camera sau: Đạt','Camera trước: Chưa rõ','Xoay: Đạt','Định vị: Đạt'):
        expect(loc('#resHw')).to_contain_text(k)
    expect(loc('#reusePanel')).to_be_visible()
    assert response.value.json()["circular"]["health_score"] is None
    assert page.evaluate('document.body.scrollWidth<=innerWidth')
    audit=response.value.json()['audit_id']
    if response.value.json().get('valuation'):
        expect(loc('#priceMethod')).to_be_visible()
        expect(loc('#methodTitle')).to_contain_text('ML thử nghiệm')
        loc('#quoteSummary').click()
        assert loc('#quotedShops a').count()>=2
        assert page.evaluate('document.body.scrollWidth<=innerWidth')
    carbon=loc('#resCo2').inner_text()
    assert carbon in ("68.5 kg","51.84 kg")
    page.evaluate('()=>{renderResult({...lastResult,co2_saved_kg:null});openCardModal()}')
    expect(loc('#mStats')).to_contain_text('Đang cập nhật')
    expect(loc('#resCo2')).to_have_text('Đang cập nhật')
    with page.expect_download():
        page.get_by_text('Tải xuống ảnh thẻ').click()
    page.get_by_text('Đóng',exact=True).click()
    loc('#viewResult .nav-back').click()
    loc('#viewHome button').first.click()
    loc('#lookupInput').fill(audit)
    page.evaluate('doLookup()')
    expect(loc('#resCo2')).to_have_text(carbon)
    with page.expect_response("**/audits/*/passport") as renewed:
        loc("#newQr").click()
    assert renewed.value.ok
    expect(loc("#qrStatus")).to_contain_text("QR mới")
    assert not errors,errors[:2]
    print('PASS 5 images, measurements, missing CO2, card download and lookup')
    browser.close()
