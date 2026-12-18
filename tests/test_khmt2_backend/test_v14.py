import base64
import io
import json

import zxingcpp
from PIL import Image
from fastapi.testclient import TestClient
from backend.main import app
from backend.services import passports
from backend.services.pricing_engine import calculate_final_audit
from tests.contracts import (MOCK_CLIENT_INPUT as C, MOCK_AI_EXTERIOR_RESULT as E,
                             MOCK_AI_BATTERY_RESULT as B, MOCK_FINAL_API_RESPONSE as R)
from tests.test_khmt2_backend.run_replay import files


def read_qr(result):
    raw = base64.b64decode(result["qr_code_base64"].split(",")[1])
    with Image.open(io.BytesIO(raw)) as image:
        return zxingcpp.read_barcode(image).bytes.decode()


def test_share(monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","mock")
    monkeypatch.setenv("PASSPORT_BASE_URL","https://example.test/")
    with TestClient(app) as client:
        client.headers["X-Device-Session"]=client.post("/api/v1/device-session").json()["session_id"]
        res=client.post("/api/v1/audit?share=true",json=C)
        path=res.headers["X-Passport-Path"]
        assert set(res.json())==set(R)
        assert read_qr(res.json())=="https://example.test"+path
        page=client.get(path)
        assert res.json()["audit_id"] in page.text and "8.965.000" in page.text
        assert B["raw_warning_text"] not in page.text
        assert page.headers["cache-control"]=="no-store"
        assert client.get(path+"x").status_code==404
        now=passports.monotonic()
        monkeypatch.setattr(passports,"monotonic",lambda:now+1801)
        assert client.get(path).status_code==404


def test_offline_default(monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","mock")
    monkeypatch.setenv("PASSPORT_BASE_URL","https://example.test")
    with TestClient(app) as client:
        client.headers["X-Device-Session"]=client.post("/api/v1/device-session").json()["session_id"]
        res=client.post("/api/v1/audit",json=C)
        assert "X-Passport-Path" not in res.headers
        text=read_qr(res.json())
        assert "8,965,000" in text and B["raw_warning_text"] not in text
        monkeypatch.delenv("PASSPORT_BASE_URL")
        assert "X-Passport-Path" not in client.post("/api/v1/audit?share=true",json=C).headers


def test_replay_link(monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","replay")
    monkeypatch.setenv("PASSPORT_BASE_URL","http://example.test:8001")
    with TestClient(app) as client:
        client.headers["X-Device-Session"]=client.post("/api/v1/device-session").json()["session_id"]
        res=client.post("/api/v1/audit/images?share=true",data={"client_input":json.dumps(C)},files=files())
        path=res.headers["X-Passport-Path"]
        assert read_qr(res.json())=="http://example.test:8001"+path
        assert "8.765.000" in client.get(path).text


def test_review_only_cosmetic():
    low=calculate_final_audit(C,dict(E,confidence=.69),B)
    assert low["suggested_price"]==9700000
    assert "dưới 70%" in low["ai_advice"]
    assert calculate_final_audit(C,dict(E,confidence=.70),B)["suggested_price"]==8965000


def test_repair_comparison():
    r=calculate_final_audit(dict(C,screen_dead_pixel=True),E,dict(B,has_reset_counter=False,raw_warning_text=None))
    assert "thấp hơn bán ngay 1.000.000 đ" in r["ai_advice"]
    assert "60%" in r["price_deductions"][-1]["reason"]
