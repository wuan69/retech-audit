"""Quang's Vision v4.1 contract tests; provider and retailer data are synthetic."""
import json
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.services import live_pricing, market, market_fetch, local_store
from backend.ai_engine import vision_auditor as vision
from tests.contracts import MOCK_AI_BATTERY_RESULT, MOCK_AI_EXTERIOR_RESULT
from .test_measured import files, report, begin, URL

@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","real")
    monkeypatch.setenv("GEMINI_API_KEY","offline-test")
    monkeypatch.setenv("PRICE_SOURCE","market")
    monkeypatch.setenv("PASSPORT_BASE_URL","https://example.test")
    # Two exact capacities, two synthetic sources each.
    monkeypatch.setattr(market,"targets",lambda:[
        {"model":f"iPhone 14 Pro {cap}GB","url":f"https://{host}/fixture-{cap}"}
        for cap in (128,256) for host in ("cellphones.com.vn","clickbuy.com.vn")
    ])
    monkeypatch.setattr(live_pricing,"predict",lambda *_:None)
    return TestClient(app)

@pytest.mark.parametrize("cap,base",[(128,15000000),(256,17000000)])
def test_new_vision_full_route(api, cap, base, monkeypatch):
    calls=[]
    def collect(parse,model):
        calls.append(model)
        return [dict(row,price=base,kind="Niêm yết",at=market.now().isoformat())
                for row in market.targets() if row["model"]==model]
    monkeypatch.setattr(market_fetch,"collect",collect)
    info=dict(is_valid_phone_image=True,error_reason=None,device_model="iPhone 14 Pro",storage_gb=cap)
    exterior=dict(MOCK_AI_EXTERIOR_RESULT,is_valid_phone_image=True,error_reason=None)
    battery=dict(MOCK_AI_BATTERY_RESULT,battery_health_percent=None)
    with patch("backend.ai_engine.audit_device_info",return_value=info), patch("backend.ai_engine.analyze_phone_images",return_value=dict(exterior=exterior,battery=battery)):
        model=begin(api,files={"info":files()["front"]})
        assert model==f"iPhone 14 Pro {cap}GB"
        wrong=api.post(URL,data=report(phone_model=f"iPhone 14 Pro {384-cap}GB"),files=files())
        assert wrong.status_code==409 and not calls
        response=api.post(URL,data=report(phone_model=model),files=files())
    assert response.status_code==200,response.text
    r=response.json()
    assert calls==[model]
    assert r["phone_model"]==model and r["original_market_price"]==base
    assert r["battery_health"] is None
    assert not any("Thương hiệu" in x for x in r["circular"]["flags"])
    assert api.get(response.headers["X-Passport-Path"]).status_code==200
    assert api.get("/api/v1/audits/"+r["audit_id"]).json()["valuation"]==r["valuation"]
    with local_store.transaction() as db:
        details=json.loads(db.query("SELECT payload FROM khmt2_snapshots").fetchone()[0])["details"]
        assert details["source"]=="live" and details["visual_brand"] is None
        assert details["vision_validity"]["exterior"]["is_valid_phone_image"] is True

def test_invalid_identity_reason(api):
    with patch("backend.ai_engine.audit_device_info",return_value={"is_valid_phone_image":False,"error_reason":"Không phải ảnh Giới thiệu","device_model":None,"storage_gb":None}):
        r=api.post("/api/v1/device-session",files={"info":files()["front"]})
    assert r.status_code==422 and "Không phải ảnh Giới thiệu" in r.json()["detail"]
    assert "session_id" not in r.json()

@pytest.mark.parametrize("exterior,status",[
    ({"is_valid_phone_image":False,"error_reason":"Ảnh bị lóa"},422),
    ({"is_valid_phone_image":"false"},502),
    ({"is_valid_phone_image":True,"is_valid":False},502),
    ({"error_reason":"Thiếu cờ"},502),
    ({"is_valid_phone_image":True,"error_reason":"Mâu thuẫn"},502),
])
def test_rejected_exterior_never_prices(api,exterior,status):
    with patch("backend.ai_engine.audit_device_info",return_value=dict(is_valid_phone_image=True,error_reason=None,device_model="iPhone 14 Pro",storage_gb=128)):
        model=begin(api,files={"info":files()["front"]})
    with patch("backend.ai_engine.analyze_phone_images",return_value=dict(exterior=exterior,battery=None)), patch.object(live_pricing,"price") as price:
        r=api.post(URL,data=report(phone_model=model),files=files())
        price.assert_not_called()
    assert r.status_code==status and "x-passport-path" not in r.headers
    if status==422:
        assert "Ảnh bị lóa" in r.json()["detail"]
    with local_store.transaction() as db:
        assert db.query("SELECT COUNT(*) FROM audits").fetchone()[0]==0

def test_provider_schema_rejects_implicit_or_ill_typed():
    for payload in ({"device_model":"iPhone 14 Pro","storage_gb":128},
                    {"is_valid_phone_image":"true","device_model":"iPhone 14 Pro","storage_gb":128}):
        with pytest.raises(ValueError):
            vision.DeviceInfoSchema.model_validate(payload)
    assert vision.DeviceInfoSchema.model_validate({"is_valid_phone_image":False,"error_reason":"Mờ"}).storage_gb is None
    assert vision.ExteriorAuditSchema.model_validate({"is_valid_phone_image":False}).grade is None

def test_provider_does_not_ocr_after_rejected_exterior():
    with patch.object(vision,"audit_exterior",return_value={"is_valid_phone_image":False,"error_reason":"Mờ"}),patch.object(vision,"audit_battery_ocr") as battery:
        result=vision.analyze_phone_images([],[])
    assert result["battery"] is None
    battery.assert_not_called()

@pytest.mark.parametrize("payload,status",[
    ({"is_valid_phone_image":True,"error_reason":None,"device_model":"iPhone 14 Pro","storage_gb":256},200),
    ({"is_valid_phone_image":False,"error_reason":"Không phải ảnh Giới thiệu"},422),
])
def test_device_info_sdk_boundary(api,payload,status):
    from types import SimpleNamespace
    with patch.object(vision,"_get_client") as provider:
        provider.return_value.models.generate_content.return_value=SimpleNamespace(text=json.dumps(payload))
        r=api.post("/api/v1/device-session",files={"info":files()["front"]})
        assert provider.return_value.models.generate_content.call_count==1
    assert r.status_code==status,r.text
    if status==200:
        assert r.json()["phone_model"]=="iPhone 14 Pro 256GB"
    else:
        assert "Không phải ảnh Giới thiệu" in r.json()["detail"] and "session_id" not in r.json()
