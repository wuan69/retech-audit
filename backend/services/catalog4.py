"""Read-only retail observations. Promote only product pages verified by the live parser."""
from collections import Counter,defaultdict
import csv
import json
import re
from urllib.parse import urlsplit,urljoin
from bs4 import BeautifulSoup
from backend.services import market, market_fetch
from backend.market_refresh import write_atomic

DATA=market.DATA
SOURCE=DATA/"retail_20261224.csv"


def observations():
    with SOURCE.open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            name=row["model"]
            if not row["storage_gb"].isdigit():
                continue
            yield dict(model=f"{name} {row['storage_gb']}GB",brand=row["brand"],price=int(row["price_vnd"]),
                       seller=row["seller"],condition=row["condition_raw"],url=row["source_url"],
                       stock=row["stock_status"],conflict=row["price_conflict"]=="1",day=row["collected_date"],
                       product=row["record_type"]=="product_page")


def catalog():
    items=list(observations())
    stats=defaultdict(Counter)
    snapshot=market.read_snapshot()
    for r in snapshot["rows"]:
        host=urlsplit(r["url"]).hostname
        stats[host]["total"]+=1
        if r.get("error") or r.get("warning"):
            stats[host]["issues"]+=1
    for counts in stats.values():
        counts["success_pct"]=round(100*(1-counts["issues"]/counts["total"]))
    return dict(items=items,variants=len({i["model"] for i in items}),stats=stats,updated=snapshot["updated"])


def links(item,body,names):
    result=[]
    for a in BeautifulSoup(body,"html.parser").select("a[href]"):
        url=urljoin(item["url"],a["href"]).split("#")[0]
        u=urlsplit(url)
        if u.scheme!="https" or u.netloc!=urlsplit(item["url"]).netloc or u.query:
            continue
        for label in (a.get("title",""),a.get_text(" ",strip=True)):
            match=re.fullmatch(r"(.+?\d+\s*(?:GB|TB))\s*[-–]?\s*(?:cũ đẹp|likenew|cũ 99%|cũ)",label.strip(),re.I)
            if match and market.key(match[1]) in names:
                result.append(dict(url=url,model=names[market.key(match[1])]))
                break
    return dict(links=result)


def discover():
    rows=list(observations())
    names={market.key(i["model"]):i["model"] for i in rows}
    allowed=[i for i in rows if urlsplit(i["url"]).netloc in market_fetch.SHOPS
             and not urlsplit(i["url"]).query and not i["conflict"]]
    pages=sorted({i["url"] for i in allowed if not i["product"]})
    inputs=[dict(model="catalog",url=u) for u in pages]
    candidates=[dict(model=i["model"],url=i["url"]) for i in allowed if i["product"]]
    if inputs:
        for page in market_fetch.collect(lambda i,h: links(i,h,names),sources=inputs):
            candidates.extend(page.get("links",[]))
    old={r["url"]:r for r in market_fetch.targets()}
    pending={i["url"]:i for i in candidates if i["url"] not in old}
    from backend.market_refresh import parse
    from backend.services.market_history import exclusive_refresh
    report=[]
    if pending:
        report=market_fetch.collect(parse,sources=list(pending.values()))
    accepted=[dict(model=r["model"],url=r["url"]) for r in report
              if not r.get("error") and not r.get("warning") and r.get("kind")=="Niêm yết" and r.get("price")]
    with exclusive_refresh():
        with (DATA/"market_sources.csv").open(encoding="utf-8-sig") as f:
            builtin={r["url"] for r in csv.DictReader(f)}
        extra={i["url"]:i for i in market_fetch.targets()+accepted if i["url"] not in builtin}
        write_atomic(DATA/"verified_extra.json",lambda f:json.dump(list(extra.values()),f,ensure_ascii=False))
        write_atomic(DATA/"discovery_report.json",lambda f:json.dump(report,f,ensure_ascii=False,indent=2))
    print(f"{len(pages)} trang danh mục · {len(pending)} URL mới · {len(accepted)} nguồn đạt")
    print("Chi tiết trong data/discovery_report.json")


if __name__=="__main__":
    discover()
