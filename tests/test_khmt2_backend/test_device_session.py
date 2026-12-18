"""Regression checks for the KHMT2 device lock. No real OCR calls."""
import json
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.services import device_session as devices
from tests.contracts import MOCK_CLIENT_INPUT as INPUT
from tests.test_khmt2_backend.run_replay import files

SESSION = "/api/v1/device-session"
AUDIT = "/api/v1/audit"
HEADER = "X-Device-Session"


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","mock")
    with TestClient(app) as client:
        yield client


def test_session_required_and_opaque(api):
    assert api.post(AUDIT,json=INPUT).status_code==401
    assert api.post(AUDIT,json=INPUT,headers={HEADER:"arbitrary"}).status_code==401
    start=api.post(SESSION,json={"phone_model":"iPhone 14 Pro 512GB"})
    assert start.headers["cache-control"]=="no-store"
    assert start.json()["phone_model"]==INPUT["phone_model"]
    token=start.json()["session_id"]
    reply=api.post(AUDIT,json=INPUT,headers={HEADER:token})
    assert reply.status_code==200 and token not in reply.text


@pytest.mark.parametrize("model",["iPhone 13 256GB","iPhone 14 Pro 128GB"])
def test_mismatch_before_pricing(api,model):
    token=api.post(SESSION).json()["session_id"]
    with patch("backend.main.calculate_final_audit") as calculate:
        result=api.post(AUDIT+"?share=true",json=dict(INPUT,phone_model=model),headers={HEADER:token})
        assert result.status_code==409 and "X-Passport-Path" not in result.headers
        calculate.assert_not_called()


def test_rotation_expiration_and_close(api,monkeypatch):
    first=api.post(SESSION).json()["session_id"]
    second=api.post(SESSION,headers={HEADER:first}).json()["session_id"]
    assert api.post(AUDIT,json=INPUT,headers={HEADER:first}).status_code==401
    assert api.delete(SESSION,headers={HEADER:second}).status_code==204
    assert api.post(AUDIT,json=INPUT,headers={HEADER:second}).status_code==401
    third=api.post(SESSION).json()["session_id"]
    now=devices.monotonic()
    monkeypatch.setattr(devices,"monotonic",lambda:now+devices.TTL+1)
    assert api.post(AUDIT,json=INPUT,headers={HEADER:third}).status_code==401


def test_no_mode_crossover(api,monkeypatch):
    token=api.post(SESSION).json()["session_id"]
    monkeypatch.setenv("AUDIT_MODE","real")
    with patch("backend.main.process_images") as process:
        for headers in ({},{HEADER:token}):
            reply=api.post(AUDIT+"/images",files=files(),data={"client_input":json.dumps(INPUT)},headers=headers)
            assert reply.status_code==401
        process.assert_not_called()


def test_real_needs_ocr(api,monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","real")
    with patch("backend.ai_engine.audit_device_info",None,create=True):
        assert not api.get("/health").json()["device_ocr_ready"]
        assert api.post(SESSION).status_code==422
        assert api.post(SESSION,files={"info":files()["battery"]}).status_code==503


@pytest.mark.parametrize("raw,expected",[
    ({"device_model":"iPhone 13","storage_gb":128},200),
    ({"device_model":"iPhone 14 Pro","storage_gb":256},404),
    ({"device_model":"iPhone 13"},422),
    ({"device_model":"iPhone 13","storage_gb":"128"},422),
    ({"device_model":"iPhone 13 128GB","storage_gb":128},422),
])
def test_ocr_adapter_and_temp_cleanup(api,monkeypatch,raw,expected):
    monkeypatch.setenv("AUDIT_MODE","real")
    with patch("backend.ai_engine.audit_device_info",return_value=raw,create=True) as reader:
        assert api.get("/health").json()["device_ocr_ready"]
        response=api.post(SESSION,files={"info":files()["battery"]})
        assert response.status_code==expected
        assert not Path(reader.call_args.args[0]).exists()
        if expected==200:
            assert response.json()["phone_model"]==INPUT["phone_model"]
        else:
            assert "session_id" not in response.json()
