from datetime import timedelta
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app
from backend.services import live_pricing as live, market, market_fetch, local_store
from .test_measured import files, report


def start(monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","replay")
    monkeypatch.setenv("REPLAY_MARKET","1")
    monkeypatch.setenv("LIVE_REPLAY","1")
    client=TestClient(app)
    assert client.get("/health").json()["live_ml"]
    session=client.post("/api/v1/device-session").json()
    client.headers["X-Device-Session"]=session["session_id"]
    return client


def quotes(model,amount):
    return [dict(r,price=amount,kind="Niêm yết",at=market.now().isoformat())
            for r in market.targets() if r["model"]==model][:2]


def submit(c):
    return c.post("/api/v1/audit/measured",data=report(),files=files())


def test_fresh_each_audit_and_no_revaluation_on_lookup(monkeypatch):
    calls=[]
    def collect(parse,name):
        calls.append(name)
        return quotes(name,9_000_000+len(calls)*1_000_000)
    monkeypatch.setattr(market_fetch,"collect",collect)
    monkeypatch.setattr(live,"predict",lambda *_:{"rf":10_000_000,"xgb":11_000_000})
    with patch.object(market,"quote",side_effect=AssertionError("snapshot reused")):
        c=start(monkeypatch)
        first=submit(c).json()
        assert first["original_market_price"]==10_100_000
        assert first["valuation"]["ml_percent"]==20
        assert first["suggested_price"]==10_100_000+sum(d["amount"] for d in first["price_deductions"])
        assert submit(c).json()["original_market_price"]==10_900_000
        assert c.get("/api/v1/audits/"+first["audit_id"]).json()["valuation"]==first["valuation"]
        assert calls==["iPhone 13 128GB"]*2


def test_reject_stale_or_wrong_capacity(monkeypatch):
    c=start(monkeypatch)
    def collect(parse,name):
        a,b=quotes(name,10_000_000)
        b["at"]=(market.now()-timedelta(minutes=1)).isoformat()
        return [a,b,*quotes("iPhone 13 256GB",10_000_000)]
    monkeypatch.setattr(market_fetch,"collect",collect)
    res=submit(c)
    assert res.status_code==503 and "QR" in res.json()["detail"]
    assert not list(local_store.STORE_DIR.glob("*.json"))


def test_fallback_and_no_cross_device_request(monkeypatch):
    c=start(monkeypatch)
    with patch.object(market_fetch,"collect",side_effect=lambda _,n:quotes(n,10_000_000)) as get:
        assert c.post("/api/v1/audit/measured",data=report(phone_model="iPhone 13 256GB"),files=files()).status_code==409
        get.assert_not_called()
        for value in (None,{"rf":13_000_000,"xgb":10_000_000},RuntimeError):
            with patch.object(live,"predict",return_value=value,side_effect=RuntimeError if value is RuntimeError else None):
                result=submit(c).json()
                assert result["original_market_price"]==10_000_000
                assert result["valuation"]["ml_percent"]==0
