"""Per-audit price lookup. Only catalog URLs and canonical device names leave the server."""
import logging
import os
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from datetime import datetime
from statistics import median
from threading import Lock
from urllib.parse import urlsplit

from fastapi import HTTPException
from backend.services import market, market_fetch, ml_data
from backend.market_refresh import parse

_pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="live-prices")
_pending = {}
_guard = Lock()
_train_lock = Lock()
_cached = None
WEIGHT = 20
TIMEOUT = 45


def enabled(mode):
    return ((mode=="real" and os.getenv("PRICE_SOURCE","market")=="market")
            or (mode=="replay" and os.getenv("REPLAY_MARKET")=="1"
                and os.getenv("LIVE_REPLAY")=="1"))


def canonical(model):
    matches = {i["model"] for i in market.targets() if market.key(i["model"])==market.key(model)}
    if len(matches)!=1:
        raise HTTPException(404,"Chưa có nguồn giá đúng model và dung lượng "+model+".")
    name=matches.pop()
    if len({urlsplit(i["url"]).hostname for i in market.targets() if i["model"]==name})<2:
        raise HTTPException(422,"Chưa cấu hình đủ hai cửa hàng cho "+name+".")
    return name


def _fetch(name):
    start=market.now()
    items=market_fetch.collect(parse,name)
    now=market.now()
    urls={r["url"] for r in market.targets() if r["model"]==name}
    fresh=[]
    for r in items:
        if (r.get("model")!=name or r.get("url") not in urls or r.get("error")
                or r.get("warning") or r.get("network_error") or not r.get("at")
                or r.get("kind")!="Niêm yết" or not isinstance(r.get("price"),int)
                or not 200000<=r["price"]<=100000000):
            continue
        at=datetime.fromisoformat(r["at"])
        if start<=at<=now:
            fresh.append(dict(r))
    info=market.summarize(fresh,now)
    if not info["ready"]:
        raise HTTPException(503,f"{name} chưa đủ giá mới đáng tin cậy ({info['note']}). Hãy thử lại sau. Chưa cấp QR.")
    return dict(info,model=name)


def _release(name,job):
    with _guard:
        if _pending.get(name) is job:
            del _pending[name]


def latest(name):
    # Only overlap requests share a job. A finished audit never seeds a price cache.
    with _guard:
        job=_pending.get(name)
        created=job is None or job.done()
        if created:
            if len(_pending)>=3:
                raise HTTPException(503,"Đang tra giá cho nhiều máy. Hãy thử lại sau.")
            job=_pool.submit(_fetch,name)
            _pending[name]=job
    if created:
        job.add_done_callback(lambda done:_release(name,done))
    try:
        return job.result(timeout=TIMEOUT)
    except TimeoutError as exc:
        raise HTTPException(504,"Tra giá quá thời gian. Chưa cấp QR, hãy thử lại.") from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503,"Chưa đọc được giá mới. Hãy thử lại.") from exc


def predict(model,valid):
    # Same features and estimators as TRAIN_ML. Refit on dataset changes, never load pickle.
    global _cached
    from backend.ml_train import features, fit
    with _train_lock:
        rows=ml_data.update()
        prior={r["shop"]:r for r in rows if r["model"]==model and r["wear"]=="Đẹp / Like New"}
        inputs=[]
        for source in valid:
            shop=urlsplit(source["url"]).hostname
            if shop in prior:
                inputs.append(features(dict(prior[shop],day=source["at"][:10])))
        if len(inputs)<2:
            return None
        signature=tuple((r["url"],r["day"],r["price"],r["model"],r["wear"]) for r in rows)
        if _cached is None or _cached[0]!=signature:
            _cached=(signature,fit(rows))
        return {k:round(median(float(v) for v in estimator.predict(inputs)))
                for k,estimator in _cached[1].items()}


def price(model):
    info=latest(canonical(model))
    valid=[r for r in info["rows"] if not r["reason"]]
    center=info["price"]
    weight=0
    estimate=None
    note="Chưa học đủ hai nguồn cùng phiên bản."
    try:
        scores=predict(info["model"],valid)
        if scores:
            estimate=round(median(scores.values()))
            if all(abs(p-center)<=.20*center for p in scores.values()):
                weight=WEIGHT
                note="Random Forest và XGBoost · thử nghiệm"
            else:
                note="Dự đoán lệch quá 20% so với giá mới."
    except Exception:
        logging.getLogger(__name__).exception("ML inference unavailable")
        note="Mô hình chưa sẵn sàng."
    base=round((center*(100-weight)+(estimate or 0)*weight)/100)
    detail=dict(median_vnd=center,ml_vnd=estimate,ml_percent=weight,note=note,
                sources=[dict(shop=r["shop"],url=r["url"],at=r["at"],price=r["price"]) for r in valid])
    return dict(info,price=base,valuation=detail)
