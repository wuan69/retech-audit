"""Public product pages only. One sequential queue per shop."""
import csv
import gzip
import time
import urllib.request as request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
SHOPS = {"www.songtuanmobile.vn":"Song Tuấn Mobile","dienthoaigiakho.vn":"Điện Thoại Giá Kho","cellphones.com.vn":"CellphoneS","didongviet.vn":"Di Động Việt",
         "www.xtmobile.vn":"XTmobile","dienthoaivui.com.vn":"Điện Thoại Vui",
         "clickbuy.com.vn":"Clickbuy","www.didongmy.com":"Di Động Mỹ","mobilecity.vn":"MobileCity"}
AGENT = "ReTechAudit/4.0 (student research)"
LIMIT = 6000000


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url):
    req = request.Request(url, headers={"User-Agent":AGENT,"Accept-Encoding":"gzip"})
    with request.build_opener(NoRedirect).open(req, timeout=14) as response:
        if response.status != 200:
            raise ValueError("HTTP "+str(response.status))
        stream = gzip.GzipFile(fileobj=response) if response.headers.get("Content-Encoding")=="gzip" else response
        body=stream.read(LIMIT+1)
        if len(body)>LIMIT:
            raise ValueError("Trang quá lớn")
        return body.decode("utf-8",errors="replace")


def targets():
    with (DATA/"market_sources.csv").open(encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    extra=DATA/"verified_extra.json"
    if extra.is_file():
        import json
        seen={r["url"] for r in rows}
        for r in json.loads(extra.read_text(encoding="utf8")):
            u=urlsplit(r["url"])
            if u.scheme=="https" and u.netloc in SHOPS and not u.query and not u.fragment and r["url"] not in seen:
                rows.append(dict(model=r["model"],url=r["url"]))
                seen.add(r["url"])
    return rows


def collect(handle, chosen=None, *, sources=None):
    groups = {}
    for item in (targets() if sources is None else sources):
        if chosen and chosen!=item["model"]:
            continue
        url=urlsplit(item["url"])
        if url.scheme!="https" or url.netloc not in SHOPS or url.query or url.fragment:
            raise ValueError("Nguồn giá không hợp lệ")
        groups.setdefault(url.netloc,[]).append(item)
    if not groups:
        raise ValueError("Không có cấu hình cho máy này")

    def shop(pair):
        domain, items=pair
        policy=RobotFileParser()
        try:
            policy.parse(fetch("https://"+domain+"/robots.txt").splitlines())
        except Exception as e:
            return [dict(i,network_error=True,error="robots.txt "+str(e)[:80]) for i in items]
        rows=[]
        paused=False
        for item in items:
            url=item["url"]
            if paused or not policy.can_fetch(AGENT,url):
                rows.append(dict(item,network_error=True,error="Tạm dừng nguồn"))
                continue
            time.sleep(max(2,policy.crawl_delay(AGENT) or 0))
            try:
                body=fetch(url)
            except Exception as e:
                if getattr(e,"code",None) in (403,429):
                    paused=True
                rows.append(dict(item,network_error=getattr(e,"code",None) not in (404,410),error=str(e)[:110]))
            else:
                rows.append(handle(item,body))
        return rows
    with ThreadPoolExecutor(max_workers=4) as pool:
        return [r for group in pool.map(shop,groups.items()) for r in group]
