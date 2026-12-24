"""Never write test audits to the team's lookup directory."""
import pytest


@pytest.fixture(autouse=True)
def isolated_store(tmp_path,monkeypatch):
    from backend.services import local_store
    monkeypatch.delenv("RETECH_AUDIT_DSN",raising=False)
    monkeypatch.delenv("RETECH_PRICE_DSN",raising=False)
    monkeypatch.setattr(local_store,"STORE_DIR",tmp_path/"audits")
    monkeypatch.setenv("PRICE_SOURCE","demo")
    monkeypatch.delenv("LIVE_REPLAY",raising=False)
    monkeypatch.delenv("REPLAY_MARKET",raising=False)
