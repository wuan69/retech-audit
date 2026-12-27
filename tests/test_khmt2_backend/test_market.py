"""Offline market tests. Fixtures below do not enter the public snapshot."""
import json
from datetime import timedelta
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.services import market as m, pricing_engine as prices
from backend import market_refresh as sync
from tests.contracts import MOCK_AI_EXTERIOR_RESULT,MOCK_AI_BATTERY_RESULT,MOCK_CLIENT_INPUT

MODEL="iPhone 14 Pro 128GB"
SOURCES=[{"model":MODEL,"url":f"https://{host}/item"} for host in m.SHOPS if host!="www.songtuanmobile.vn"]


def rows(*values):
    return [dict(s,price=v,kind="Niêm yết",error="",at=m.now().isoformat()) for v,s in zip(values,SOURCES)]


def html(title=MODEL+" - Cũ đẹp",**kwargs):
    offer={"@type":"Offer","url":SOURCES[0]["url"],"priceCurrency":"VND",
           "price":"15000000.00","availability":"https://schema.org/InStock",**kwargs}
    data=json.dumps({"@type":"Product","offers":offer})
    return f'<h1>{title}</h1><del>22.000.000</del><script type="application/ld+json">{data}</script>'


@pytest.fixture
def market(tmp_path,monkeypatch):
    monkeypatch.setattr(m,"SNAPSHOT",tmp_path/"market.json")
    monkeypatch.setattr(m,"DATA",tmp_path)
    monkeypatch.setattr(m,"targets",lambda:SOURCES)
    monkeypatch.setattr(prices,"REAL_CSV",tmp_path/"prices.csv")
    # Deliberately exercise a model with no independent reference data.
    from backend.services import evidence
    monkeypatch.setattr(evidence,"references",lambda:{"as_of":"2026-12-23","repairs":{},"production":{}})
    sync.publish(rows(13000000,15000000))
    return TestClient(app)


def test_filtering_and_expiry():
    r=rows(13000000,13500000,14000000,45000000)
    r.append(dict(r[0]))
    summary=m.summarize(r)
    assert summary["count"]==3 and summary["price"]==13500000 and summary["confidence"]=="Khá"
    assert "Trùng" in r[-1]["reason"] and "25%" in r[-2]["reason"]
    assert not m.summarize(r,m.now()+timedelta(days=15))["ready"]
    assert not m.summarize(rows(5000000,10000000))["ready"]


def test_html():
    assert m.extract(SOURCES[0],html())["price"]==15000000
    assert m.extract(SOURCES[0],html(availability="OutOfStock"))["error"]
    assert m.extract(SOURCES[0],html(priceValidUntil="2000-01-01"))["error"]
    assert m.extract(SOURCES[0],html(**{"@type":"AggregateOffer","lowPrice":14000000}))["price"]==14000000


@pytest.mark.parametrize("options",[{"title":"iPhone 14 Pro Max 128GB Cũ đẹp"},
   {"title":"iPhone 14 Pro 256GB Cũ đẹp"},{"title":"iPhone 14 Pro 128GB Cũ trầy xước"},
   {"priceCurrency":"USD"},{"url":"https://example.org/other"},{"price":"-100"}])
def test_bad_fields(options):
    with pytest.raises(ValueError):
        m.extract(SOURCES[0],html(**options))


def test_dashboard(market):
    assert market.get("/market").status_code==200
    assert market.get("/api/v1/market").json()["models"][0]["price"]==14000000
    res=market.get("/api/v1/market/preview",params={"model":MODEL,"grade":"B"})
    assert res.json()["estimate"]==13020000
    assert market.get("/api/v1/market/preview",params={"model":"iPhone 14 128GB"}).status_code==404


def test_live_pricing_without_substitution(market,monkeypatch):
    monkeypatch.setenv("PRICE_SOURCE","market")
    assert prices.price_source("real")==prices.MARKET
    assert prices.price_source("replay")==prices.DEMO_CSV
    model="Apple iPhone 14 Pro 128 GB"
    result=prices.calculate_final_audit(dict(MOCK_CLIENT_INPUT,phone_model=model),
               MOCK_AI_EXTERIOR_RESULT,MOCK_AI_BATTERY_RESULT,price_csv=prices.MARKET,source="real")
    assert result["suggested_price"]==13020000 and result["co2_saved_kg"] is None
    assert "Thiếu chi phí" in result["ai_advice"]
    with pytest.raises(prices.UnknownPhoneModel):
        prices.load_phone_price("iPhone 14 Pro 256GB",prices.MARKET)
    prices.REAL_CSV.write_text(prices.DEMO_CSV.read_text().replace("iPhone 13 128GB",MODEL),encoding="utf8")
    row=prices.load_phone_price(MODEL,prices.MARKET)
    assert row["market_price_vnd"]==14000000 and row["battery_cost_vnd"]==1000000


def test_refresh_failure(market):
    failures=[dict(s,network_error=True,error="offline") for s in SOURCES]
    with pytest.raises(RuntimeError):
        sync.publish(failures)
    assert m.quote(MODEL)["price"]==14000000
    sync.publish([dict(SOURCES[0],error="Hết hàng",price=13000000)])
    assert m.quote(MODEL)["price"] is None
    assert (m.DATA/"market_review.csv").exists()


def test_real_market_ocr_lock(market,monkeypatch):
    from tests.test_khmt2_backend.test_measured import report,files
    import backend.ai_engine as ai
    from backend.services import market_fetch, live_pricing
    monkeypatch.setattr(market_fetch,"collect",lambda parse,model:rows(13000000,15000000))
    monkeypatch.setattr(live_pricing,"predict",lambda *args:None)
    monkeypatch.setenv("AUDIT_MODE","real")
    monkeypatch.setenv("PRICE_SOURCE","market")
    monkeypatch.setenv("GEMINI_API_KEY","offline-test")
    monkeypatch.setattr(ai,"audit_device_info",lambda path:dict(device_model="Apple iPhone 14 Pro",storage_gb=128))
    monkeypatch.setattr(ai,"analyze_phone_images",lambda *args:dict(exterior=MOCK_AI_EXTERIOR_RESULT,battery=MOCK_AI_BATTERY_RESULT))
    start=market.post("/api/v1/device-session",files={"info":files()["front"]}).json()
    assert start["phone_model"]==MODEL
    market.headers["X-Device-Session"]=start["session_id"]
    url="/api/v1/audit/measured"
    assert market.post(url,data=report(),files=files()).status_code==409
    audit=market.post(url,data=report(phone_model=MODEL),files=files()).json()
    assert audit["suggested_price"]==13020000
