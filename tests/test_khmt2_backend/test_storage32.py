"""Persistence and public-contract checks. Isolated SQLite by default."""
from unittest.mock import patch
import json
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.services import local_store as store, passports
from tests.contracts import MOCK_CLIENT_INPUT as C, MOCK_FINAL_API_RESPONSE as R
from .test_measured import report, files


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","mock")
    monkeypatch.setenv("PASSPORT_BASE_URL","https://example.test")
    with TestClient(app) as c:
        token=c.post("/api/v1/device-session").json()["session_id"]
        c.headers["X-Device-Session"]=token
        yield c


def test_snapshot_and_contract(client):
    r=client.post("/api/v1/audit?share=true",json=C)
    assert r.status_code==200,r.text[:100]
    out=r.json()
    for k in set(R)-{"audit_id","qr_code_base64"}:
        assert out[k]==R[k],k
    aid=out["audit_id"]
    with store.transaction() as db:
        assert db.query("SELECT device_model,storage_gb FROM phone_models").fetchone()==("iPhone 13",128)
        assert db.query("SELECT token_hash FROM device_sessions").fetchone()[0]==store.digest(client.headers["X-Device-Session"])
        assert db.query("SELECT line_no,amount FROM price_deductions ORDER BY line_no").fetchall()==[(1,-735000),(2,-800000)]
        assert db.query("SELECT confidence,battery_health_percent FROM ai_results").fetchone()==(.92,82)
        assert db.query("SELECT count(*) FROM green_passports").fetchone()[0]==1
    lookup=client.get("/api/v1/audits/"+aid).json()
    assert lookup["system_log_note"] is None and "raw_warning_text" not in lookup
    assert client.post("/api/v1/audits/"+aid+"/passport").status_code==200
    assert client.delete("/api/v1/device-session").status_code==204
    with store.transaction() as db:
        assert db.query("SELECT revoked_at FROM device_sessions").fetchone()[0]
        assert db.query("SELECT count(*) FROM green_passports").fetchone()[0]==2


def test_failure_rolls_back_all_tables_and_qr(client):
    before=set(passports._records)
    with store.transaction() as db:
        db.query("""CREATE TRIGGER test_fail BEFORE INSERT ON khmt2_snapshots
                    BEGIN SELECT RAISE(ABORT,'intentional'); END""")
    r=client.post("/api/v1/audit?share=true",json=C)
    assert r.status_code==503 and "x-passport-path" not in r.headers
    assert set(passports._records)==before
    with store.transaction() as db:
        for table in ("brands","phone_models","phone_prices","pricing_rules","device_sessions","audits",
                      "ai_results","hardware_tests","green_passports","price_deductions","khmt2_snapshots"):
            assert not db.query(f"SELECT 1 FROM {table}").fetchone()


def test_measurement_detail(client):
    r=client.post("/api/v1/audit/measured",data=report())
    assert r.status_code==200
    with store.transaction() as db:
        details=json.loads(db.query("SELECT payload FROM khmt2_snapshots").fetchone()[0])["details"]
        assert details["measurements"]==json.loads(report()["measurements"])
        assert details["statuses"]["front"]=="PASS"
        assert details["rules"]["version"]==2
        assert details["battery"]["has_reset_counter"] is True
        assert "measurements" not in r.json()


def test_invalid_before_pricing(client,monkeypatch):
    monkeypatch.setenv("AUDIT_MODE","real")
    monkeypatch.setenv("GEMINI_API_KEY","fake")
    with patch("backend.ai_engine.audit_device_info",return_value=dict(device_model="iPhone 13",storage_gb=128)):
        start=client.post("/api/v1/device-session",files={"info":files()["front"]})
    client.headers["X-Device-Session"]=start.json()["session_id"]
    with patch("backend.ai_engine.analyze_phone_images",return_value={"is_valid":False}),patch("backend.services.image_audit.calculate_final_audit") as calc:
        r=client.post("/api/v1/audit/images?share=true",data={"client_input":json.dumps(C)},files=files())
    assert r.status_code==422 and "x-passport-path" not in r.headers
    calc.assert_not_called()


def test_legacy_redaction(client):
    store.STORE_DIR.mkdir(exist_ok=True,parents=True)
    (store.STORE_DIR/(R["audit_id"]+".json")).write_text(json.dumps(R),encoding="utf8")
    assert client.get("/api/v1/audits/"+R["audit_id"]).json()["system_log_note"] is None
    assert client.post("/api/v1/audits/"+R["audit_id"]+"/passport").status_code==200
    with store.transaction() as db:
        assert db.query("SELECT origin,session_id FROM audits").fetchone()==("legacy",None)
        assert db.query("SELECT COUNT(*) FROM hardware_tests").fetchone()==(0,)


def test_unknown_battery_and_private_warning(client, monkeypatch):
    from tests.contracts import MOCK_AI_BATTERY_RESULT
    monkeypatch.setitem(MOCK_AI_BATTERY_RESULT,"battery_health_percent",None)
    r=client.post("/api/v1/audit",json=C)
    assert r.status_code==200 and r.json()["battery_health"] is None
    with store.transaction() as db:
        assert db.query("SELECT battery_health_percent,raw_warning_text FROM ai_results").fetchone()==(
            None,MOCK_AI_BATTERY_RESULT["raw_warning_text"])
