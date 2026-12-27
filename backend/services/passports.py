"""Optional, short-lived read-only demo passports. Single local worker."""
from collections import OrderedDict
from html import escape
from datetime import datetime, timezone, timedelta
from backend.services import local_store
from os import getenv
from secrets import token_urlsafe
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit

from fastapi import HTTPException
from fastapi.responses import HTMLResponse

from backend.services.qr_generator import generate_qr_code, co2_label
from backend.services.reuse import vnd

_records = OrderedDict()
_lock = Lock()
TTL = 1800
LIMIT = 128


def _expire(now):
    while _records and next(iter(_records.values()))[0] <= now:
        _records.popitem(last=False)


def issue(result, response, share=False, *, commit):
    base = getenv("PASSPORT_BASE_URL", "").strip().rstrip("/")
    if not share or not base:
        commit(result,None)
        return result
    try:
        url = urlsplit(base)
        if (url.scheme not in {"http","https"} or not url.hostname or url.username is not None
                or url.path or url.query or url.fragment or len(base)>240 or not base.isascii()
                or any(c.isspace() for c in base) or url.port == 0):
            raise ValueError
    except ValueError as exc:
        raise HTTPException(500,"Kiểm tra PASSPORT_BASE_URL.") from exc
    token = token_urlsafe(24)
    path = "/passport/" + token
    qr = generate_qr_code(base + path)
    final={**result,"qr_code_base64":qr}
    stamp=datetime.now(timezone.utc)
    commit(final,dict(token_hash=local_store.digest(token),issued_at=stamp.isoformat(),
                      expires_at=(stamp+timedelta(seconds=TTL)).isoformat()))
    public = {k:v for k,v in final.items() if k not in ("system_log_note","qr_code_base64")}
    with _lock:
        now = monotonic()
        _expire(now)
        if len(_records) >= LIMIT:
            _records.popitem(last=False)
        _records[token] = (now + TTL, public)
    response.headers["X-Passport-Path"] = path
    response.headers["Cache-Control"] = "no-store"
    return final


def passport(token: str):
    with _lock:
        _expire(monotonic())
        record = _records.get(token)
    headers = {"Cache-Control":"no-store", "Referrer-Policy":"no-referrer",
               "Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'",
               "X-Robots-Tag":"noindex, nofollow"}
    if not record:
        return HTMLResponse("<meta charset=utf-8><p>Hộ chiếu không tồn tại hoặc đã hết hạn. Hãy tạo lại mã QR.</p>",404,headers=headers)
    _, r = record
    rows = "".join(f"<li><span>{escape(d['reason'])}</span><b>{vnd(d['amount'])}</b></li>" for d in r["price_deductions"])
    battery = "Chưa rõ" if r["battery_health"] is None else str(r["battery_health"]) + "%"
    parts = "Không ghi nhận cảnh báo" if r["is_genuine_parts"] else "Cần xác minh"
    defects = "".join(f"<li>{escape(x)}</li>" for x in r.get("exterior_defects",[]))
    c=r.get("circular") or {}
    notice=""
    if c:
        env=c["environment"]
        score=c["reuse_score"]
        notice="<aside>"+escape(c["action"])+" · "+(str(score)+"/100" if score is not None else "Chưa đủ dữ liệu")
        if env.get("mass_g"):
            notice+=f"<br>Khối lượng thiết bị · {int(env['mass_g'])} g"
        notice+="<br>"+escape(" · ".join(c["flags"]))+"</aside>"
    html = f"""<!doctype html><html lang="vi"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ReTech · Hộ chiếu thiết bị xanh</title>
<style>
body{{background:#eff5f1;color:#143c33;font:16px/1.55 system-ui;margin:16px}}
main{{max-width:620px;margin:5vh auto;background:white;border-radius:24px;overflow:hidden}}
header,section{{padding:24px}}header{{background:#103c34;color:white;border-top:6px solid #8be0ae}}
small{{letter-spacing:.08em}}h1,h2,p{{margin:.4em 0}}h1{{font-size:1.6rem}}h2{{font-size:1.15rem}}
strong{{font-size:2rem;color:#9fefc4}}ul{{padding:0}}li{{display:flex;justify-content:space-between;gap:10px;padding:10px 0;border-bottom:1px solid #dae9df}}
b{{white-space:nowrap}}aside{{background:#e1f5e8;padding:16px;border-radius:16px;margin:16px 0}}
footer{{padding:0 24px 24px;color:#556b61;font-size:.85rem}}main{{overflow-wrap:anywhere}}
</style><main><header><small>RETECH / HỘ CHIẾU THIẾT BỊ XANH · DEMO</small>
<h1>{escape(r['phone_model'])}</h1>Giá bán lại tham khảo<br><strong>{vnd(r['suggested_price'])}</strong>
<p>{escape(r['audit_id'])}</p></header><section>
<h2>Ngoại quan {r['overall_grade']} · Pin {battery}</h2>
<ul>{defects}</ul><p>{escape(r['hardware_summary'])}</p><p>Linh kiện · {parts}</p>
<ul><li>Giá tham chiếu<b>{vnd(r['original_market_price'])}</b></li>{rows}</ul>
<h2>Khả năng tái sử dụng</h2>{notice}<p>{escape(r['ai_advice'])}</p>
<aside>CO₂e tham khảo theo kịch bản dùng lại · <b>{co2_label(r)}</b><br>Ước tính theo kịch bản, chưa đo lường thực tế.</aside>
</section><footer>Bản thử nghiệm. Kiểm tra theo phương pháp ghi ở trên. Không chứng nhận chất lượng hoặc quyền sở hữu. Liên kết tạm thời có hiệu lực tối đa 30 phút.</footer></main></html>"""
    return HTMLResponse(html,headers=headers)
