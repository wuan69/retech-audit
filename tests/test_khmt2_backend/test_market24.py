from datetime import timedelta
import pytest
from backend import market_refresh as sync
from backend.services import market as m, market_history as h
from .test_market import market, rows, MODEL, SOURCES


def test_daily_series(market,monkeypatch):
    now=m.now()
    sync.publish(rows(14_000_000,14_000_000))
    assert len(h.series(MODEL,7)["points"])==1
    monkeypatch.setattr(m,"now",lambda:now+timedelta(days=1))
    sync.publish(rows(12_600_000,12_600_000))
    out=market.get("/api/v1/market/history",params={"model":MODEL,"days":7}).json()
    assert out["change"]==-1_400_000 and out["percent"]==-10
    assert len(out["points"])==2
    monkeypatch.setattr(m,"now",lambda:now+timedelta(days=7))
    assert h.series(MODEL,7)["change"] is None
    assert len(h.series(MODEL,30)["points"])==2


def test_skip_and_lock(market,monkeypatch):
    calls=[]
    def collect(*args):
        calls.append(1)
        return rows(13_000_000,15_000_000)
    monkeypatch.setattr(sync,"collect",collect)
    sync.run(due=True)
    sync.run(due=True)
    assert len(calls)==1
    with h.exclusive_refresh(),pytest.raises(RuntimeError):
        sync.run()
    assert h.series(MODEL,7)["last_run"]["status"]=="ok"


def test_network_and_missing(market,monkeypatch):
    old=m.read_snapshot()
    now=m.now()
    monkeypatch.setattr(m,"now",lambda:now+timedelta(days=1))
    bad=[dict(r,network_error=True) for r in SOURCES]
    monkeypatch.setattr(sync,"collect",lambda *_:bad)
    with pytest.raises(RuntimeError):
        sync.run(due=True)
    assert old==m.read_snapshot()
    assert h.series(MODEL,30)["last_run"]["status"]=="failed"
    monkeypatch.setattr(sync,"collect",lambda *_:rows(13_000_000)+bad[1:])
    sync.run(due=True)
    assert len(h.series(MODEL,30)["points"])==1
    assert h.series(MODEL,30)["last_run"]["status"]=="partial"


def test_history_validation(market):
    for name,days,status in [(MODEL,0,422),("foo",7,404)]:
        assert market.get("/api/v1/market/history",params={"model":name,"days":days}).status_code==status
