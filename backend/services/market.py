"""Public asking prices for used phones. Never substitute another capacity."""
import json
import re
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from statistics import median
from urllib.parse import urlsplit
from bs4 import BeautifulSoup
from backend.services.market_fetch import DATA, SHOPS, targets

SNAPSHOT = DATA / "market.json"
MAX_AGE = 14
LOCAL = timezone(timedelta(hours=7))


def now():
    return datetime.now(LOCAL).replace(microsecond=0)


def key(name):
    text = unicodedata.normalize("NFKC", name).lower().strip()
    text = re.sub(r"^apple\s+", "", text)
    text = re.sub(r"\b1\s*tb\b", "1024gb", text)
    return re.sub(r"[\s-]", "", text)


def extract(item, html, at=None, *, wear=None):
    """Read the main Product offer only, never related items or crossed-out prices."""
    stamp = at or now()
    soup = BeautifulSoup(html, "html.parser")
    h1 = soup.find("h1")
    title = unicodedata.normalize("NFC"," ".join(h1.stripped_strings)) if h1 else ""
    clean = re.sub(r"(?i)^realme c21y 4gb ", "realme c21y ", title.strip())
    if urlsplit(item["url"]).netloc=="www.songtuanmobile.vn":
        name=re.fullmatch(r"(.+?\d+GB) Chính Hãng - Likenew 99%",title,re.I)
        price=soup.select_one("span.pro-main-price.bk-product-price")
        if not name or key(name[1])!=key(item["model"]) or not price:
            raise ValueError("Không khớp máy hoặc giá")
        amount=price.get_text(strip=True)
        if not re.fullmatch(r"\d{1,2}(,\d{3}){2}",amount):
            raise ValueError("Giá sai định dạng")
        stock=any(x.upper()=="CÒN HÀNG" for x in h1.parent.parent.parent.parent.stripped_strings)
        return dict(item,title=title,price=int(amount.replace(",","")),kind="Niêm yết",
                    at=stamp.isoformat(),error="" if stock else "Chưa rõ tồn kho")
    match = re.fullmatch(r"(.+?\d+\s*(?:GB|TB))\s*[-–]?\s*(?:Cũ(?:\s*(?:Đẹp|99%|\(LikeNew\)|LikeNew))?|LikeNew)", clean, re.I)
    if wear is not None:
        if wear not in ("Trầy xước","Xước cấn"):
            raise ValueError("Sai phân loại")
        match = re.fullmatch(r"(.+?\d+\s*(?:GB|TB))\s*[-–]?\s*Cũ\s+"+re.escape(wear),clean,re.I)
    if not match or key(match[1]) != key(item["model"]):
        raise ValueError("Sai máy, dung lượng hoặc tình trạng")
    if title.lower().endswith(" cũ") and "đẹp" not in (soup.title.get_text().lower() if soup.title else ""):
        # A plain used listing may be worn, so require explicit evidence of condition.
        if not any(x.lower().startswith(match[1].lower()+" likenew ") for x in soup.stripped_strings):
            raise ValueError("Chưa rõ phân hạng máy cũ")
    offers=[]
    for tag in soup.select('script[type="application/ld+json"]'):
        try:
            obj=json.loads(tag.string or "")
        except ValueError:
            continue
        if isinstance(obj,dict) and obj.get("@type")=="Product":
            offer=obj.get("offers")
            if isinstance(offer,dict) and offer.get("url","").rstrip("/")==item["url"].rstrip("/"):
                offers.append(offer)
    if len(offers)!=1:
        raise ValueError("Thiếu báo giá khớp URL")
    o=offers[0]
    if o.get("priceCurrency")!="VND":
        raise ValueError("Không phải VND")
    aggregate=o.get("@type")=="AggregateOffer"
    raw=o.get("lowPrice" if aggregate else "price")
    if not re.fullmatch(r"[0-9]{5,9}(?:\.0+)?",str(raw)):
        raise ValueError("Giá không hợp lệ")
    price=int(Decimal(str(raw)))
    status=o.get("availability","").rsplit("/",1)[-1]
    reason=""
    if status!="InStock":
        reason={"OutOfStock":"Hết hàng","PreOrder":"Đặt trước"}.get(status,"Chưa rõ tồn kho")
    elif o.get("priceValidUntil") and o["priceValidUntil"][:10]<stamp.date().isoformat():
        reason="Hết hạn báo giá"
    elif not 200000<=price<=100000000:
        reason="Ngoài khoảng giá"
    elif any(x.lower() in ("tạm hết hàng","ngừng kinh doanh") for x in soup.stripped_strings):
        reason="Cần xác minh tồn kho"
    return dict(item,title=title,price=price,kind="Từ" if aggregate else "Niêm yết",
                at=stamp.isoformat(),error=reason)


def read_snapshot():
    if not SNAPSHOT.exists():
        return {"rows":[],"updated":None}
    return json.loads(SNAPSHOT.read_text(encoding="utf8"))


def summarize(rows,when=None):
    when=when or now()
    seen=set()
    accepted=[]
    for r in rows:
        r["reason"]=r.get("error","")
        host=urlsplit(r["url"]).netloc
        r["shop"]=SHOPS[host]
        if r["reason"]:
            continue
        age=(when-datetime.fromisoformat(r["at"])).total_seconds()/86400
        if not 0<=age<=MAX_AGE:
            r["reason"]="Quá hạn hoặc sai ngày"
        elif host in seen:
            r["reason"]="Trùng cửa hàng"
        else:
            seen.add(host)
            accepted.append(r)
    if len(accepted)>=3:
        mid=median(r["price"] for r in accepted)
        for r in accepted:
            if abs(r["price"]-mid)>0.25*mid:
                r["reason"]="Lệch trên 25% so với trung vị"
    valid=[r for r in accepted if not r["reason"]]
    prices=[r["price"] for r in valid]
    n=len(prices)
    center=round(median(prices)) if prices else None
    spread=(max(prices)-min(prices))/center if prices else None
    ready=n>=2 and spread<=0.30
    level="Thấp"
    if ready:
        level="Trung bình"
        if (n>=3 and spread<=.10 and len(set(prices))>=2
            and all(r["kind"]=="Niêm yết" and when-datetime.fromisoformat(r["at"])<=timedelta(days=7) for r in valid)):
            level="Khá"
    return dict(count=n,confidence=level,ready=ready,price=center if ready else None,
                low=min(prices,default=None),high=max(prices,default=None),
                note="Trung vị giá bán lẻ máy cũ" if ready else ("Chênh lệch trên 30%" if n>=2 else "Cần ít nhất 2 cửa hàng"),
                rows=rows)


def dashboard():
    snapshot=read_snapshot()
    possible={i["url"]:i["model"] for i in targets()}
    groups=defaultdict(list)
    for name in possible.values():
        groups[name]
    for r in snapshot["rows"]:
        if possible.get(r["url"])==r["model"]:
            groups[r["model"]].append(r)
    return {"updated":snapshot["updated"],"models":[dict(model=k,**summarize(v)) for k,v in groups.items()]}


def quote(model):
    return next((m for m in dashboard()["models"] if key(m["model"])==key(model)),None)
