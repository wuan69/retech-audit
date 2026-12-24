"""Offline experimental listing price estimation. Never imported by audit handlers."""
import csv
import base64
from html import escape
import json
import math
import pickle
from collections import Counter
from datetime import date
from pathlib import Path
from statistics import median
from backend.services import ml_data

OUT=Path(__file__).resolve().parents[1]/"ml_output"


def features(row):
    return {"model":row["model"],"capacity":row["gb"],"condition":row["wear"],
            "shop":row["shop"],"day":date.fromisoformat(row["day"]).toordinal()}


def split(rows):
    days=sorted({r["day"] for r in rows})
    if len(days)<2:
        return rows,[]
    cut=days[-math.ceil(len(days)*.2)]
    return [r for r in rows if r["day"]<cut],[r for r in rows if r["day"]>=cut]


def metrics(actual,predicted):
    diff=[float(y)-float(p) for y,p in zip(actual,predicted,strict=True)]
    return {"MAE":round(sum(map(abs,diff))/len(diff)),
            "RMSE":round(math.sqrt(sum(d*d for d in diff)/len(diff)))}


def compare(train,test,models):
    # Fixed origin. No target from the evaluation period enters the baseline.
    last={}
    for r in sorted(train,key=lambda x:x["day"]):
        k=r["model"],r["wear"]
        if k not in last or last[k][0]!=r["day"]:
            last[k]=(r["day"],[])
        last[k][1].append(r["price"])
    common=[r for r in test if (r["model"],r["wear"]) in last]
    if not common:
        return 0,{}
    y=[r["price"] for r in common]
    scores={"Trung vị gần nhất":metrics(y,[median(last[r["model"],r["wear"]][1]) for r in common])}
    for name,model in models.items():
        scores[name]=metrics(y,model.predict([features(r) for r in common]))
    return len(common),scores


def fit(rows):
    from sklearn.pipeline import make_pipeline
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.ensemble import RandomForestRegressor
    from xgboost import XGBRegressor
    engines={"Random Forest":RandomForestRegressor(n_estimators=120,min_samples_leaf=2,random_state=42,n_jobs=2),
             "XGBoost":XGBRegressor(n_estimators=100,learning_rate=.08,max_depth=4,random_state=42,n_jobs=2)}
    return {name:make_pipeline(DictVectorizer(sparse=False),engine).fit(
        [features(r) for r in rows],[r["price"] for r in rows]) for name,engine in engines.items()}


def panel(rows):
    groups={}
    for r in rows:
        groups.setdefault((r["model"],r["shop"],r["day"]),{})[r["wear"]]=r
    choices=[k for k,g in groups.items() if len(g)>1]
    choices.sort(key=lambda k:(k[2],k[0]=="iPhone 14 Pro 128GB",len(groups[k])),reverse=True)
    if not choices:
        return ""
    options=[]
    charts=[]
    for idx,k in enumerate(choices[:60]):
        options.append(f'<option value="{idx}">{escape(" · ".join(k))}</option>')
        group=groups[k]
        peak=max(r["price"] for r in group.values())
        bars=[]
        for wear in ("Đẹp / Like New","Trầy xước","Xước cấn"):
            if wear not in group:
                continue
            r=group[wear]
            price=f'{r["price"]:,}'.replace(",",".")
            bars.append(f'<p><a href="{escape(r["url"])}" target="_blank" rel="noreferrer">{wear} ↗</a>'
                        f'<strong style="float:right">{price} đ</strong></p>'
                        f'<aside style="background:#e4efe8;border-radius:6px"><i style="display:block;height:10px;'
                        f'border-radius:6px;background:#198662;width:{100*r["price"]/peak:.2f}%"></i></aside>')
        charts.append('<article style="display:block" data-index="'+str(idx)+'"'+(' hidden' if idx else '')+'>'+''.join(bars)+'</article>')
    return """<section><h2>So sánh giá theo ngoại quan</h2>
    <select aria-label="Chọn máy, cửa hàng và ngày" style="width:100%;padding:10px;font:inherit;border:1px solid #a7bfb0;border-radius:8px"
    onchange="document.querySelectorAll('[data-index]').forEach(el=>el.hidden=el.dataset.index!==this.value)">"""+''.join(options)+"""</select>
    <style>[hidden]{display:none!important}</style>"""+''.join(charts)+"""
    <p>Giá cùng cửa hàng, cùng ngày. Chạm tên tình trạng để xem nguồn. Đây là giá thu thập được, chưa qua dự đoán.</p></section>"""


def main():
    rows=ml_data.update()
    if not rows:
        raise SystemExit("Chưa có giá niêm yết đủ điều kiện.")
    OUT.mkdir(exist_ok=True)
    with (OUT/"listings.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    train,test=split(rows)
    days=sorted({r["day"] for r in rows})
    trial=fit(train) if test else {}
    n,scores=compare(train,test,trial)
    seen={(r["model"],r["wear"]) for r in train}
    examples=[r for r in test if (r["model"],r["wear"]) in seen][:10]
    predictions={k:model.predict([features(r) for r in examples]) for k,model in trial.items()} if examples else {}
    preview=""
    for i,row in enumerate(examples):
        label=escape(row["model"]+" · "+row["wear"]+" · "+row["shop"]+" · "+row["day"])
        preview+=f"<tr><td>{label}</td><td>{row['price']:,}</td>"
        preview+="".join(f"<td>{round(values[i]):,}</td>" for values in predictions.values())+"</tr>"
    listing_csv=base64.b64encode((OUT/"listings.csv").read_bytes()).decode("ascii")
    enough=len(days)>=30 and n>=100
    report=dict(rows=len(rows),days=len(days),start=days[0],end=days[-1],
                models=len({r["model"] for r in rows}),conditions=Counter(r["wear"] for r in rows),
                train=len(train),test=len(test),comparable=n,
                evaluation="experimental" if enough else "smoke_only",
                metrics_vnd=scores if enough else {})
    with (OUT/"models.pkl").open("wb") as f:
        pickle.dump(fit(rows),f)
    (OUT/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    cards="".join(f'<div><b>{v}</b>{k}</div>' for k,v in report["conditions"].items())
    table="".join(f'<tr><td>{k}</td><td>{v["MAE"]:,}</td><td>{v["RMSE"]:,}</td></tr>'
                  for k,v in report["metrics_vnd"].items())
    note=("Sai số thử nghiệm trên các mẫu có cùng dòng máy và tình trạng trong tập huấn luyện."
          if enough else "Đã chạy thử hai mô hình. Tạm ẩn sai số đến khi có ít nhất 30 ngày và 100 giá so sánh được trong tập kiểm tra.")
    page=f"""<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ReTech · Thử nghiệm ML</title><style>
body{{background:#edf5f0;color:#143931;font:16px/1.55 system-ui;margin:5vh auto;padding:16px;max-width:820px}}
header,section{{background:white;border-radius:20px;padding:24px;margin-bottom:16px}}header{{background:#103e34;color:white}}
h1,h2{{line-height:1.15}}small{{letter-spacing:2px;color:#b6ebbc}}article{{display:flex;flex-wrap:wrap;gap:12px}}
div{{background:#e8f6ec;border-radius:14px;padding:16px;flex:1;min-width:120px}}b{{display:block;font-size:28px}}
table{{width:100%;text-align:left}}td,th{{padding:8px 0;border-bottom:1px solid #ddd}}a{{color:#10694c}}
</style><header><small>RETECH AUDIT / KHMT2 · 3.0</small><h1>Giá niêm yết máy cũ</h1>
{len(rows)} quan sát · {report['models']} phiên bản · {len(days)} ngày<br>{days[0]} → {days[-1]}</header>
<section><h2>Ngoại quan theo cửa hàng</h2><article>{cards}</article>
<p>Một quan sát tương ứng với một trang bán hàng trong một ngày. Cùng một giá có thể lặp lại qua nhiều ngày.</p>
<a href="data:text/csv;base64,{listing_csv}" download="listings.csv">Tải bảng dữ liệu CSV</a></section>
{panel(rows)}
<section><h2>Random Forest và XGBoost</h2>
<p>Huấn luyện {len(train)} dòng · Kiểm tra {len(test)} dòng mới hơn · So sánh được {n} dòng.</p>
<p>{note}</p><table {'hidden' if not enough else ''}><tr><th>Phương pháp</th><th>MAE (đ)</th><th>RMSE (đ)</th></tr>{table}</table>
<p>Hai mô hình được huấn luyện lại trên toàn bộ dữ liệu sau bước kiểm tra. Giá chứng chỉ vẫn theo công thức hiện hành.</p></section>
<section {'hidden' if not examples else ''}><h2>Thử dự đoán trên ngày chưa học</h2>
<p>Tối đa 10 giá niêm yết đầu tiên có cùng phiên bản và tình trạng đã thấy khi huấn luyện. Đơn vị đồng. Chưa dùng để định giá máy của bạn.</p>
<div style="overflow:auto;background:white;padding:0"><table style="min-width:540px">
<tr><th>Phiên bản và nguồn</th><th>Giá đọc được</th><th>Random Forest</th><th>XGBoost</th></tr>{preview}</table></div>
</section></html>"""
    (OUT/"report.html").write_text(page,encoding="utf8")


if __name__=="__main__":
    main()
