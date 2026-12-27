"""Browser signals, locked session, offline OCR boundary and optional carbon data."""
import json
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.services import pricing_engine as prices
from backend.services.qr_generator import build_passport_text
from tests.contracts import MOCK_AI_EXTERIOR_RESULT, MOCK_AI_BATTERY_RESULT
from tests.test_khmt2_backend.run_replay import files

SESSION = "/api/v1/device-session"
URL = "/api/v1/audit/measured?share=true"


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","mock")
    monkeypatch.setenv("PASSPORT_BASE_URL","https://example.org")
    with TestClient(app) as client:
        yield client


def report(**changes):
    frames = [dict(brightness=100,detail=200)]*3
    data = dict(phone_model="iPhone 13 128GB",touch=list(range(60)),colors=5,display="clear",
                audio=dict(active=.6,clipped=.01,tones=[12,20,22]),
                motion=dict(pitch=20,roll=30,samples=6), location=[12,15],front=frames,rear=frames)
    return {"measurements":json.dumps({**data,**changes})}


def begin(api, **kwargs):
    response = api.post(SESSION,**kwargs)
    assert response.status_code == 200, response.text
    api.headers["X-Device-Session"] = response.json()["session_id"]
    return response.json()["phone_model"]


@pytest.mark.parametrize("changes", [dict(touch=[0,0]),dict(colors=4),dict(touch=[60]),
                                    dict(rear=True),dict(screen_touch_ok=True),dict(location=[-1])])
def test_strict(api,changes):
    begin(api)
    assert api.post(URL,data=report(**changes)).status_code==422


def test_lock(api):
    assert api.post(URL,data=report()).status_code==401
    begin(api)
    assert api.post(URL,data=report(phone_model="POCO F2 Pro 256GB")).status_code==409
    api.delete(SESSION)
    assert api.post(URL,data=report()).status_code==401


def test_unknowns_and_observed(api):
    begin(api)
    good=api.post(URL,data=report()).json()
    assert "Loa: Đạt" in good["hardware_summary"]
    pending=api.post(URL,data=report(touch=[0],audio="denied",location="timeout",front="unsupported",
                                      rear="interrupted",motion="denied")).json()
    assert "Mic: Chưa rõ" in pending["hardware_summary"]
    assert "Camera trước: Không hỗ trợ" in pending["hardware_summary"]
    assert "đo lại" in pending["ai_advice"]
    assert good["suggested_price"]==pending["suggested_price"]
    issue=api.post(URL,data=report(display="issue")).json()
    assert issue["suggested_price"] < good["suggested_price"]
    weak=api.post(URL,data=report(audio=dict(active=.5,clipped=.01,tones=[15,0,12]))).json()
    assert "Mic: Đạt" in weak["hardware_summary"] and "Loa: Chưa rõ" in weak["hardware_summary"]


@pytest.mark.parametrize("value,expected,label",[("  ",None,"Đang cập nhật"),("0",0,"0 kg")])
def test_carbon(api,tmp_path,monkeypatch,value,expected,label):
    path=tmp_path/"prices.csv"
    path.write_text(prices.DEMO_CSV.read_text().replace(",68.5,",","+value+","),encoding="utf8")
    monkeypatch.setattr(prices,"DEMO_CSV",path)
    begin(api)
    res=api.post(URL,data=report())
    result=res.json()
    assert result["co2_saved_kg"]==expected
    assert label in build_passport_text(result)
    assert label in api.get(res.headers["X-Passport-Path"]).text
    lookup=api.get("/api/v1/audits/"+result["audit_id"]).json()
    assert lookup["co2_saved_kg"]==expected and lookup["system_log_note"] is None


def test_replay(api,monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","replay")
    begin(api)
    assert api.post(URL,data=report()).status_code==422
    replay=api.post(URL,data=report(),files=files()).json()
    assert replay["suggested_price"]==10_500_000 - 735_000 - 1_000_000  # Grade B 7%, pin 68%


def test_real_adapter(api,monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","real")
    monkeypatch.setenv("GEMINI_API_KEY","offline-test")
    assert api.post(SESSION).status_code==422
    info=dict(device_model="POCO F2 Pro",storage_gb=256)
    with patch("backend.ai_engine.audit_device_info",return_value=info):
        model=begin(api,files={"info":files()["front"]})
    assert model=="POCO F2 Pro 256GB"
    with patch("backend.ai_engine.analyze_phone_images",return_value={
            "exterior":MOCK_AI_EXTERIOR_RESULT,"battery":MOCK_AI_BATTERY_RESULT}):
        res=api.post(URL,data=report(phone_model=model),files=files())
    assert res.status_code==200,res.text[:200]
    assert res.json()["original_market_price"]==3500000
