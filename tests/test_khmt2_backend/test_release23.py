from datetime import date
from decimal import Decimal
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app
from backend.services import evidence, market, passports, local_store, pricing_engine
from tests.test_khmt2_backend.test_measured import report,files
from tests.test_khmt2_backend.test_v14 import read_qr


def test_exact_carbon_and_price_age():
    item=evidence.supplement(dict(phone_model="iPhone 14 Pro 128GB"),date(2026,12,23))
    assert item["co2_kg"]==Decimal("52.65")
    assert item["battery_cost_vnd"]==1295000 and item["screen_cost_vnd"]==3500000
    assert "co2_kg" not in evidence.supplement(dict(phone_model="iPhone 14 Pro 256GB"))
    assert "battery_cost_vnd" not in evidence.supplement(dict(phone_model="iPhone 14 Pro 128GB"),date(2027,5,1))


def test_market_replay_renew_after_restart(monkeypatch,tmp_path):
    monkeypatch.setenv("AUDIT_MODE","replay")
    monkeypatch.setenv("REPLAY_MARKET","1")
    monkeypatch.setenv("PASSPORT_BASE_URL","https://example.test")
    monkeypatch.setattr(pricing_engine,"REAL_CSV",tmp_path/"none.csv")
    quote=dict(ready=True,model="iPhone 13 128GB",price=9240000,count=2,confidence="Trung bình",
               rows=[dict(reason="",shop=s,at="2026-12-23") for s in ["Shop A","Shop B"]])
    monkeypatch.setattr(market,"quote",lambda model:quote)
    supplement=evidence.supplement
    monkeypatch.setattr(evidence,"supplement",lambda row:supplement(row,date(2026,12,23)))
    with TestClient(app) as client,patch("backend.ai_engine.vision_auditor._get_client",side_effect=AssertionError):
        assert client.get("/health").json()["market"]
        client.headers["X-Device-Session"]=client.post("/api/v1/device-session").json()["session_id"]
        res=client.post("/api/v1/audit/measured?share=true",data=report(),files=files())
        assert res.status_code==200
        r=res.json()
        assert r["suggested_price"]==9240000-646800-1050000
        assert r["co2_saved_kg"]==51.84
        assert local_store.get_audit(r["audit_id"])["system_log_note"] is None
        old=res.headers["X-Passport-Path"]
        passports._records.clear()
        assert client.get(old).status_code==404
        new=client.post("/api/v1/audits/"+r["audit_id"]+"/passport")
        assert new.status_code==200 and new.json()["system_log_note"] is None
        path=new.headers["X-Passport-Path"]
        assert path!=old and read_qr(new.json())=="https://example.test"+path
        assert "7.543.200" in client.get(path).text
        assert client.post("/api/v1/audits/invalid/passport").status_code==404


def test_missing_base(monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","mock")
    monkeypatch.delenv("PASSPORT_BASE_URL",raising=False)
    with TestClient(app) as c:
        c.headers["X-Device-Session"]=c.post("/api/v1/device-session").json()["session_id"]
        r=c.post("/api/v1/audit/measured",data=report()).json()
        assert c.post("/api/v1/audits/"+r["audit_id"]+"/passport").status_code==409
