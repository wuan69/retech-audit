"""Exercise the KHMT1 SDK-to-storage boundary without a key or external requests."""
import json
from types import SimpleNamespace
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.services import local_store, live_pricing
from tests.contracts import (VISION_DEVICE_OK, VISION_EXTERIOR_OK, VISION_REJECTED,
                             MOCK_AI_BATTERY_RESULT, MOCK_CLIENT_INPUT)
from .test_measured import files, report, SESSION, URL


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","real")
    monkeypatch.setenv("GEMINI_API_KEY","offline-test")
    monkeypatch.setenv("PASSPORT_BASE_URL","https://example.test")
    with TestClient(app) as client, patch("backend.ai_engine.vision_auditor._get_client") as sdk:
        yield client, sdk.return_value.models.generate_content


def answers(*rows):
    return [SimpleNamespace(text=json.dumps(row)) for row in rows]


def start(c):
    res=c.post(SESSION,files={"info":files()["battery"]})
    assert res.status_code==200,res.text
    data=res.json()
    assert (data["device_model"],data["storage_gb"],data["phone_model"])==("iPhone 13",128,"iPhone 13 128GB")
    c.headers["X-Device-Session"]=data["session_id"]


@pytest.mark.parametrize("payload",[VISION_REJECTED,dict(VISION_DEVICE_OK,**VISION_REJECTED),
                                    dict(VISION_DEVICE_OK,storage_gb=None),dict(VISION_DEVICE_OK,storage_gb="128")])
def test_no_invalid_session(server,payload):
    c,generate=server
    generate.side_effect=answers(payload)
    res=c.post(SESSION,files={"info":files()["battery"]})
    assert res.status_code==422 and "session_id" not in res.json()
    if payload.get("error_reason"):
        assert res.json()["detail"]==payload["error_reason"]


@pytest.mark.parametrize("path",[URL,"/api/v1/audit/images?share=true"])
def test_refusal_before_battery_market_and_qr(server,path,monkeypatch):
    c,generate=server
    generate.side_effect=answers(VISION_DEVICE_OK,VISION_REJECTED)
    monkeypatch.setenv("PRICE_SOURCE","market")
    start(c)
    body=report() if path==URL else {"client_input":json.dumps(MOCK_CLIENT_INPUT)}
    with patch.object(live_pricing,"price") as price, patch.object(local_store,"save_audit") as save, patch("backend.main.issue") as issue:
        res=c.post(path,data=body,files=files())
        assert generate.call_count==2
        assert res.status_code==422 and res.json()["detail"]==VISION_REJECTED["error_reason"]
        assert res.headers["x-audit-rejection"]=="image" and "x-passport-path" not in res.headers
        price.assert_not_called()
        save.assert_not_called()
        issue.assert_not_called()


@pytest.mark.parametrize("brand",[True,False])
def test_retry_valid_and_original_result(server,brand):
    c,generate=server
    exterior=VISION_EXTERIOR_OK.copy()
    if not brand:
        exterior.pop("visual_brand")
    battery=dict(MOCK_AI_BATTERY_RESULT,battery_health_percent=None)
    generate.side_effect=answers(VISION_DEVICE_OK,VISION_REJECTED,exterior,battery)
    start(c)
    assert c.post(URL,data=report(),files=files()).status_code==422
    assert c.post(URL,data=report(phone_model="iPhone 13 256GB"),files=files()).status_code==409
    res=c.post(URL,data=report(),files=files())
    assert res.status_code==200,res.text[:180]
    obj=res.json()
    assert obj["battery_health"] is None and obj["circular"]["health_score"] is None
    assert "vision" not in obj and "identity" not in obj
    assert c.get(res.headers["x-passport-path"]).status_code==200
    with local_store.transaction() as db:
        detail=json.loads(db.query("SELECT payload FROM khmt2_snapshots").fetchone()[0])["details"]
        assert detail["identity"]==VISION_DEVICE_OK
        assert detail["vision"]["exterior"]["is_valid_phone_image"] is True
        assert detail["visual_brand"]==exterior.get("visual_brand")
        assert detail["vision"]["battery"]["battery_health_percent"] is None
        assert db.query("select count(*) from audits").fetchone()[0]==1


def test_legacy_rejection(server):
    c,generate=server
    generate.side_effect=answers(dict(device_model="iPhone 13",storage_gb=128,is_valid=True),dict(is_valid=False))
    start(c)
    assert c.post(URL,data=report(),files=files()).status_code==422


def test_locked_14_pro_to_market_and_ml(server, monkeypatch):
    from backend.services import market_fetch
    from .test_live31 import quotes
    c,generate=server
    monkeypatch.setenv("PRICE_SOURCE","market")
    generate.side_effect=answers(dict(VISION_DEVICE_OK,device_model="iPhone 14 Pro"),
                                VISION_EXTERIOR_OK,MOCK_AI_BATTERY_RESULT)
    name="iPhone 14 Pro 128GB"
    with patch.object(market_fetch,"collect",side_effect=lambda _,m: quotes(m,12_000_000)) as fetch, \
            patch.object(live_pricing,"predict",return_value={"rf":11_000_000,"xgb":12_000_000}):
        session=c.post(SESSION,files={"info":files()["battery"]}).json()
        assert session["phone_model"]==name
        c.headers["X-Device-Session"]=session["session_id"]
        res=c.post(URL,data=report(phone_model=name,platform_hint="iOS"),files=files())
        assert res.status_code==200,res.text[:200]
        obj=res.json()
        assert fetch.call_count==1 and fetch.call_args.args[1]==name
        assert obj["phone_model"]==name and obj["valuation"]["ml_percent"]==20
        assert obj["original_market_price"]==11_900_000
        assert obj["circular"]["environment"]["mass_g"]==206
        assert obj["suggested_price"]==11_900_000+sum(x["amount"] for x in obj["price_deductions"])


@pytest.mark.parametrize("flags", [{}, {"is_valid_phone_image":True,"is_valid":False},
                                  {"is_valid_phone_image":"false"}])
def test_sdk_invalid_status(server,flags):
    c,generate=server
    generate.side_effect=answers(dict(device_model="iPhone 13",storage_gb=128,**flags))
    res=c.post(SESSION,files={"info":files()["battery"]})
    assert res.status_code==502 and "session_id" not in res.json()
