"""Local daily market observations. No imports from user audits."""
import sqlite3
import json
from collections import defaultdict
from contextlib import closing, contextmanager
from datetime import datetime, timedelta
from backend.services import market as m


@contextmanager
def exclusive_refresh():
    # A separate lock database lets readers use the chart during a slow crawl.
    with closing(sqlite3.connect(m.DATA / "refresh.sqlite3", timeout=0)) as lock:
        try:
            lock.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            raise RuntimeError("Không thể lấy khóa cập nhật. Kiểm tra tiến trình khác và quyền ghi.") from exc
        yield


def connect():
    db = sqlite3.connect(m.DATA / "market_history.sqlite3")
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS daily(
            model TEXT, day TEXT, at TEXT, price INTEGER, low INTEGER,
            high INTEGER, sources INTEGER, evidence TEXT, PRIMARY KEY(model,day));
        CREATE TABLE IF NOT EXISTS runs(
            at TEXT, scope TEXT, status TEXT, valid INTEGER, total INTEGER);
    """)
    return db


def record(db, snapshot):
    if not snapshot.get("updated"):
        return
    when = datetime.fromisoformat(snapshot["updated"]).astimezone(m.LOCAL)
    allowed = {r["url"]:r["model"] for r in m.targets()}
    groups = defaultdict(list)
    for r in snapshot["rows"]:
        if (allowed.get(r["url"]) != r["model"] or r.get("warning") or
                r.get("error") or not r.get("price") or not r.get("at")):
            continue
        stamp = datetime.fromisoformat(r["at"]).astimezone(m.LOCAL)
        if stamp <= when:
            groups[r["model"],stamp.date()].append(dict(r))
    for (model, day), rows in groups.items():
        end = max(datetime.fromisoformat(r["at"]).astimezone(m.LOCAL) for r in rows)
        result = m.summarize(rows, end)
        if not result["ready"]:
            continue
        evidence = [{k:r[k] for k in ("url","at","price","shop")} for r in rows if not r["reason"]]
        db.execute("""INSERT INTO daily VALUES(?,?,?,?,?,?,?,?)
            ON CONFLICT(model,day) DO UPDATE SET at=excluded.at,price=excluded.price,
            low=excluded.low,high=excluded.high,sources=excluded.sources,evidence=excluded.evidence
            WHERE excluded.at>=daily.at""", (model,day.isoformat(),end.isoformat(),
            result["price"],result["low"],result["high"],result["count"],json.dumps(evidence)))


def seed(db):
    if db.execute("SELECT 1 FROM daily LIMIT 1").fetchone():
        return
    baseline = m.DATA / "market_seed_20261222.json"
    if baseline.is_file():
        record(db, json.loads(baseline.read_text(encoding="utf8")))
    record(db, m.read_snapshot())


def series(model, days):
    today = m.now().date()
    start = today - timedelta(days=days-1)
    with closing(connect()) as db, db:
        seed(db)
        points = [dict(r) for r in db.execute("""SELECT day,at,price,low,high,sources FROM daily
            WHERE model=? AND day BETWEEN ? AND ? ORDER BY day""",
            (model,start.isoformat(),today.isoformat()))]
        last = db.execute("SELECT * FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
    values = [p["price"] for p in points]
    delta = values[-1]-values[0] if len(values)>1 else None
    return dict(model=model,days=days,points=points,change=delta,
                percent=round(100*delta/values[0],2) if delta is not None else None,
                minimum=min(values,default=None),maximum=max(values,default=None),
                last_run=dict(last) if last else None)
