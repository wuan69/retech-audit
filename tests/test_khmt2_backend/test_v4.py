from datetime import date,timedelta
from unittest.mock import patch
from fastapi.testclient import TestClient
import pytest

from backend.main import app
from backend.services import circular,catalog4,resale,market_fetch
from tests.contracts import MOCK_AI_BATTERY_RESULT,MOCK_AI_EXTERIOR_RESULT
from .test_measured import begin,report,files,URL


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","mock")
    monkeypatch.setenv("PASSPORT_BASE_URL","https://example.test")
    monkeypatch.setattr(circular,"_seen",circular.OrderedDict())
    with TestClient(app) as client:
        yield client


def test_roundtrip(api):
    begin(api)
    res=api.post(URL,data=report(max_contacts=3))
    assert res.status_code==200
    r=res.json()
    info=r["circular"]
    assert info["demo"] and info["confidence"] is None
    assert "3 điểm" in info["metrics"][0]
    assert info["environment"]["mass_g"]==174
    assert info["environment"]["production_kg"] is None
    assert api.get("/api/v1/audits/"+r["audit_id"]).json()["circular"]==info
    assert info["action"] in api.get(res.headers["X-Passport-Path"]).text


def test_incomplete(api):
    begin(api)
    info=api.post(URL,data=report(audio="unsupported")).json()["circular"]
    assert info["reuse_score"] is None and info["health_score"] is None
    assert info["action"]=="Kiểm tra bổ sung"


@pytest.mark.parametrize("patches",[dict(max_contacts=33),dict(age_months=-1),dict(platform_hint="forged")])
def test_invalid(api,patches):
    begin(api)
    assert api.post(URL,data=report(**patches)).status_code==422


def test_cross_session(api,monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","real")
    monkeypatch.setenv("GEMINI_API_KEY","offline-test")
    info=dict(device_model="iPhone 13",storage_gb=128)
    ai=dict(exterior=dict(MOCK_AI_EXTERIOR_RESULT,visual_brand="Samsung"),
            battery=dict(MOCK_AI_BATTERY_RESULT,has_reset_counter=False,raw_warning_text=None))
    with patch("backend.ai_engine.audit_device_info",return_value=info),patch("backend.ai_engine.analyze_phone_images",return_value=ai):
        for i in range(2):
            model=begin(api,files={"info":files()["front"]})
            response=api.post(URL,data=report(phone_model=model,platform_hint="Android"),files=files())
            assert response.status_code==200
            result=response.json()["circular"]
            assert any("Thương hiệu" in f for f in result["flags"])
            assert any("Nền tảng" in f for f in result["flags"])
            assert any("trùng phiên" in f for f in result["flags"])==bool(i)
            assert "_images" not in response.text


def test_catalog(api):
    data=api.get("/api/v1/retail-observations").json()
    assert data["variants"]==201 and len(data["items"])==274
    assert sum(x["conflict"] for x in data["items"])==4
    assert any(x["stock"]=="out_of_stock" for x in data["items"])


def test_approved_only():
    source={"url":"https://cellphones.com.vn/hang-cu"}
    html='''<a href="/a">iPhone 13 128GB Cũ đẹp</a>
            <a href="https://other.example/a">iPhone 13 128GB Cũ đẹp</a>
            <a href="/b">iPhone 13 256GB Cũ đẹp</a>
            <a href="/c">iPhone 13 128GB Cũ Trầy xước</a>'''
    assert catalog4.links(source,html,{"iphone13128gb":"iPhone 13 128GB"})["links"]==[
        {"url":"https://cellphones.com.vn/a","model":"iPhone 13 128GB"}]


def test_carbon():
    assert circular.environment("iPhone 14 Pro 128GB",52.65,2)["net_kg"]==50.65
    assert circular.environment("iPhone 14 Pro 256GB",52.65,2)["net_kg"] is None
    assert circular.environment("Other 128GB",52.65)["mass_g"] is None


def test_labels(tmp_path,monkeypatch):
    p=tmp_path/"sales.csv"
    monkeypatch.setattr(resale,"SALES",p)
    assert resale.models()=={}
    header=",".join(resale.FIELDS)+"\n"
    rows=[f"id{i},{date.today()-timedelta(days=90-i)},Sample 128GB,{'AB'[i%2]},88,1,0,20,5000000,{4000000-i%2*1000000}\n" for i in range(80)]
    p.write_text(header+"".join(rows[:20]))
    assert resale.models()["Sample 128GB"]["model"] is None
    p.write_text(header+"".join(rows))
    run=resale.models()["Sample 128GB"]
    assert run["holdout"]==16 and run["mae"]<run["baseline_mae"]
    r=dict(phone_model="Sample 128GB",original_market_price=5000000,overall_grade="B",battery_health=88,is_genuine_parts=True)
    d=dict(measurements=dict(age_months=20),hardware=dict(screen_dead_pixel=False))
    assert resale.estimate(r,d)["vnd"]==3000000
    assert resale.estimate(dict(r,phone_model="Sample 256GB"),d) is None
    p.write_text(header+rows[0]*2)
    with pytest.raises(ValueError):
        resale.read(p)


def test_discovery_only_valid_offers(tmp_path,monkeypatch):
    from .test_market import html,MODEL,SOURCES
    from backend.services import market
    monkeypatch.setattr(market_fetch,"DATA",tmp_path)
    monkeypatch.setattr(catalog4,"DATA",tmp_path)
    monkeypatch.setattr(market,"DATA",tmp_path)
    (tmp_path/"market_sources.csv").write_text("model,url\n")
    a,b=SOURCES[:2]
    rows=[dict(model=MODEL,url=i["url"],product=True,conflict=False) for i in (a,b)]
    monkeypatch.setattr(catalog4,"observations",lambda: iter(rows))
    def collect(handle,*,sources):
        return [handle(x,html()) for x in sources]
    monkeypatch.setattr(market_fetch,"collect",collect)
    catalog4.discover()
    assert market_fetch.targets()==[a]
