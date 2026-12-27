"""Daily retail listings, kept separate from the audit market and its medians."""
from contextlib import closing
from datetime import datetime
from urllib.parse import urlsplit
import json
import re

from backend.services import market as m, market_fetch as fetch, market_history as history

WEAR = {"tray-xuoc":"Trầy xước","xuoc-can":"Xước cấn"}


def variants():
    return [dict(item, url=item["url"].replace("cu-dep.html","cu-"+slug+".html"), wear=label)
            for item in m.targets() if item["url"].startswith("https://cellphones.com.vn/")
            and item["url"].endswith("-cu-dep.html")
            for slug,label in WEAR.items()]


def parse(item, html):
    try:
        return m.extract(item, html, wear=item["wear"])
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        return dict(item, error=str(exc)[:100])


def save(db, items):
    allowed = {i["url"]:(i["model"],i.get("wear")) for i in [*m.targets(),*variants()]}
    for item in items:
        if (item.get("warning") or item.get("error") or item.get("network_error") or
            item.get("kind")!="Niêm yết" or not item.get("at") or
            allowed.get(item["url"]) != (item["model"],item.get("wear")) or
            not isinstance(item.get("price"),int) or not 200000<=item["price"]<=100000000):
            continue
        stamp = datetime.fromisoformat(item["at"]).astimezone(m.LOCAL)
        if stamp>m.now():
            continue
        model = item["model"]
        capacity = re.search(r"(\d+)\s*GB$",model,re.I)
        if capacity is None:
            continue
        db.execute("""INSERT INTO listings VALUES (?,?,?,?,?,?,?,?)
            ON CONFLICT(day,url) DO UPDATE SET price=excluded.price,at=excluded.at
            WHERE excluded.at>listings.at""",
            (stamp.date().isoformat(),item["url"],model,int(capacity[1]),
             item.get("wear","Đẹp / Like New"),urlsplit(item["url"]).hostname,
             item["price"],stamp.isoformat()))


def update(items=()):
    with closing(history.connect()) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS listings(
            day TEXT,url TEXT,model TEXT,gb INTEGER,wear TEXT,shop TEXT,
            price INTEGER,at TEXT,PRIMARY KEY(day,url))""")
        if not db.execute("SELECT 1 FROM listings LIMIT 1").fetchone():
            for name in ("market_seed_20261222.json","ml_seed.json"):
                path=m.DATA/name
                if path.is_file():
                    save(db,json.loads(path.read_text(encoding="utf8"))["rows"])
        save(db,m.read_snapshot()["rows"])
        save(db,items)
        return [dict(r) for r in db.execute("SELECT * FROM listings ORDER BY day,model,wear,shop")]


def collect_wear(model=None):
    selected = [s for s in variants() if not model or s["model"]==model]
    if not selected:
        return
    ready={row["model"] for row in m.dashboard()["models"] if row["ready"]}
    if not model:
        selected=[s for s in selected if s["model"] in ready]
    if not selected:
        return
    items=fetch.collect(parse,sources=selected)
    update(items)
    valid=sum(not r.get("error") and bool(r.get("price")) for r in items)
    print("ML wear listings:",valid,"/",len(items),flush=True)
