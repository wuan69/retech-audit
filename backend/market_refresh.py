"""Run manually or in a separate daily process, never inside an HTTP handler."""
import argparse
from contextlib import closing
from backend.services import market_history as history
import csv
import json
import time
from pathlib import Path
from tempfile import NamedTemporaryFile
from backend.services import market as m
from backend.services.market_fetch import collect


def write_atomic(path, writer, encoding="utf8"):
    with NamedTemporaryFile("w",newline="",encoding=encoding,dir=path.parent,delete=False) as f:
        writer(f)
    Path(f.name).replace(path)


def export(dash):
    def csv_writer(f):
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow(["Model","Trung vị đủ điều kiện","Độ tin cậy","Số nguồn","Cửa hàng","Tiêu đề","Giá VND","Loại","Thời điểm","Trạng thái","URL"])
        for info in dash["models"]:
            for r in info["rows"]:
                values=[info["model"],info["price"],info["confidence"],info["count"],r["shop"],r.get("title"),
                        r.get("price"),r.get("kind"),r.get("at"),r["reason"] or "Dùng",r["url"]]
                writer.writerow(["'"+x if isinstance(x,str) and x.lstrip().startswith(("=","+","-","@")) else x for x in values])
    write_atomic(m.DATA/"market_review.csv",csv_writer,"utf-8-sig")


def publish(items):
    prior=m.read_snapshot()
    rows={r["url"]:r for r in prior["rows"]}
    stamp=m.now().isoformat()

    for item in items:
        url=item["url"]
        if item.get("network_error") and url in rows and rows[url].get("price"):
            rows[url]["warning"]="Cập nhật lỗi, dùng lần đọc trước"
            continue
        rows[url]={"at":stamp,**item}
    if all(item.get("network_error") for item in items):
        raise RuntimeError("Không cập nhật được nguồn nào. Giữ nguyên dữ liệu cũ.")
    data={"updated":stamp,"rows":list(rows.values())}
    with closing(history.connect()) as db, db:
        history.seed(db)
        history.record(db,prior)
        history.record(db,data)
        write_atomic(m.SNAPSHOT,lambda f:json.dump(data,f,ensure_ascii=False,indent=2))
    dash=m.dashboard()
    export(dash)
    return dash


def parse(item,html):
    try:
        return m.extract(item,html)
    except (ValueError,TypeError,KeyError,AttributeError) as e:
        return dict(item,error=str(e)[:120])


def run(model=None, due=False, wear=False):
    scope=model or "*"
    with history.exclusive_refresh(), closing(history.connect()) as db:
        if due and db.execute("""SELECT 1 FROM runs WHERE scope=? AND substr(at,1,10)=?
                AND status IN ('ok','partial')""",(scope,m.now().date().isoformat())).fetchone():
            print("Da cap nhat hom nay.")
            return
        items=[]
        valid=0
        status="failed"
        try:
            items=collect(parse,model)
            for i in items:
                if i.get("network_error"):
                    i["error"]="Lỗi truy cập nguồn"
            valid=sum(bool(i.get("price") and not i.get("error")) for i in items)
            if not valid:
                raise RuntimeError("Không đọc được giá hợp lệ. Giữ nguyên bảng giá.")
            from backend.services import ml_data
            ml_data.update()
            dash=publish(items)
            ml_data.update(items)
            if wear:
                try:
                    ml_data.collect_wear(model)
                except Exception as exc:
                    print("ML wear skipped:",type(exc).__name__,flush=True)
            status="partial" if any(i.get("network_error") for i in items) else "ok"
        finally:
            with db:
                db.execute("INSERT INTO runs VALUES(?,?,?,?,?)",
                           (m.now().isoformat(),scope,status,valid,len(items)))
    print(dash["updated"],"Ready:",sum(x["ready"] for x in dash["models"]),"/",len(dash["models"]),flush=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--model",help="Exact model in data/market_sources.csv")
    cli.add_argument("--daily",action="store_true")
    cli.add_argument("--if-due",action="store_true",help="Skip if already refreshed today (UTC+7)")
    cli.add_argument("--wear", action="store_true",help="Collect worn listings for ML only")
    args=cli.parse_args()
    while True:
        try:
            run(args.model,args.if_due,args.wear)
        except Exception as exc:
            if not args.daily:
                raise
            print(str(exc),flush=True)
        if not args.daily:
            break
        time.sleep(86400)
