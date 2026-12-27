"""Local supervised resale benchmark. Never feeds estimates back in as labels."""
import csv
from datetime import date
from functools import lru_cache
from pathlib import Path
from statistics import mean
from threading import Lock

ROOT=Path(__file__).resolve().parents[2]
SALES=ROOT/"private"/"sales.csv"
FIELDS="sale_id,sold_on,phone_model,grade,battery_health,genuine,display_issue,age_months,market_vnd,sold_vnd".split(",")
_guard=Lock()


def read(path):
    rows=[]
    ids=set()
    if not path.exists():
        return rows
    with path.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=FIELDS:
            raise ValueError("Sai cột sales.csv")
        for n,r in enumerate(reader,2):
            try:
                day=date.fromisoformat(r["sold_on"])
                name=r["phone_model"].strip()
                uid=r["sale_id"].strip()
                grade="ABC".index(r["grade"])
                battery,genuine,screen,age,market,sold=map(int,[r[k] for k in FIELDS[4:]])
                if (not uid or uid in ids or day>date.today() or len(r["grade"])!=1 or not name
                    or not 0<=battery<=100 or genuine not in (0,1) or screen not in (0,1)
                    or not 0<=age<=240 or not 0<sold<=2*market<=200000000):
                    raise ValueError
            except (ValueError,TypeError,AttributeError) as e:
                raise ValueError(f"Giao dịch sai hoặc trùng tại dòng {n}") from e
            ids.add(uid)
            rows.append((day,name,[grade,battery,genuine,screen,age,market],sold))
    return sorted(rows)


@lru_cache(maxsize=1)
def train(path,stamp):
    from sklearn.ensemble import RandomForestRegressor
    rows=read(path)
    report={}
    for name in sorted({r[1] for r in rows}):
        group=[r for r in rows if r[1]==name]
        days=sorted({r[0] for r in group})
        info=report[name]=dict(count=len(group),days=len(days),model=None)
        if len(group)<60 or len(days)<10 or (days[-1]-days[0]).days<30:
            continue
        cut=group[int(.8*len(group))][0]
        fit=[r for r in group if r[0]<cut]
        check=[r for r in group if r[0]>=cut]
        if len(fit)<40 or len(check)<10:
            continue
        def build(data):
            return RandomForestRegressor(n_estimators=80,min_samples_leaf=3,random_state=42).fit(
                [r[2] for r in data],[r[3]/r[2][-1] for r in data])
        predicted=build(fit).predict([r[2] for r in check])
        errors=[abs(p*r[2][-1]-r[3]) for p,r in zip(predicted,check)]
        baseline=mean(r[3]/r[2][-1] for r in fit)
        mae=mean(errors)
        naive=mean(abs(baseline*r[2][-1]-r[3]) for r in check)
        info.update(mae=round(mae),baseline_mae=round(naive),holdout=len(check),
                    rmse=round(mean(e*e for e in errors)**.5))
        if mae<naive:
            info.update(model=build(group),support=[r[2] for r in group])
    return report


def models():
    if not SALES.exists():
        return {}
    with _guard:
        return train(SALES,SALES.stat().st_mtime_ns)


def estimate(r,d):
    age=d["measurements"].get("age_months")
    if age is None or r["battery_health"] is None:
        return None
    try:
        info=models().get(r["phone_model"])
        if not info or info["model"] is None:
            return None
        base=r["original_market_price"]
        x=["ABC".index(r["overall_grade"]),r["battery_health"],int(r["is_genuine_parts"]),
           int(d["hardware"]["screen_dead_pixel"]),age,base]
        if not any(all(s[i]==x[i] for i in (0,2,3)) for s in info["support"]):
            return None
        for i in (1,4,5):
            values=[s[i] for s in info["support"]]
            if not min(values)<=x[i]<=max(values):
                return None
        return dict(vnd=round(base*float(info["model"].predict([x])[0])),mae=info["mae"],count=info["count"])
    except (ValueError,ImportError,OSError):
        return None


if __name__=="__main__":
    SALES.parent.mkdir(exist_ok=True)
    if not SALES.exists():
        SALES.write_text(",".join(FIELDS)+"\n",encoding="utf8")
    try:
        results=models()
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print("Dữ liệu giao dịch riêng ·",SALES)
    if not results:
        print("Chưa có giao dịch thật. Chưa huấn luyện mô hình giá bán.")
    for name,row in results.items():
        print(name,{k:v for k,v in row.items() if k not in {"model","support"}},
              "Đủ điều kiện so sánh" if row["model"] else "Chưa dùng")
