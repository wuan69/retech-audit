import json
import pytest
from backend import ml_train as ml
from backend.services import market as m, ml_data as data
from .test_market import market, rows, SOURCES


def html(item, title):
    product={"@type":"Product","offers":{"@type":"Offer","url":item["url"],"price":"12890000","priceCurrency":"VND","availability":"https://schema.org/InStock"}}
    return f'<h1>{title}</h1><script type="application/ld+json">{json.dumps(product)}</script>'


def test_strict_condition():
    item=next(i for i in data.variants() if i["model"]=="iPhone 14 Pro 128GB")
    body=html(item,"iPhone 14 Pro 128GB - Cũ Trầy Xước")
    assert not data.parse(item,body)["error"]
    with pytest.raises(ValueError):
        m.extract(item,body)
    for bad in ("iPhone 14 Pro 256GB - Cũ Trầy Xước","iPhone 14 Pro 128GB - Cũ Đẹp",
                "iPhone 14 Pro 128GB - Cũ Xước Cấn"):
        assert data.parse(item,html(item,bad))["error"]
    assert data.parse(item,body.replace("InStock","OutOfStock"))["error"]


def test_isolation_and_dedup(market):
    first=data.update()
    assert len(first)==2
    bad=rows(1_000_000,2_000_000,3_000_000,4_000_000)
    bad[0]["error"]="Hết hàng"
    bad[1]["warning"]="cached"
    bad[2]["kind"]="Từ"
    bad[3]["wear"]="Trầy xước"
    assert data.update(bad)==first
    assert data.update()==first


def test_time_split():
    rows=[dict(model="iPhone 14 Pro 128GB",gb=128,day=f"2026-12-{day:02}",wear="Đẹp",shop="a",price=day*1000)
          for day in range(1,11)]
    train,test=ml.split(rows[::-1])
    assert max(r["day"] for r in train)<min(r["day"] for r in test)
    assert "price" not in ml.features(rows[0])
    n,scores=ml.compare(train,test+[dict(test[0],wear="Khác")],{})
    assert n==2 and scores["Trung vị gần nhất"]["MAE"]==1500
    assert ml.split(rows[:1])[1]==[]


def test_condition_panel():
    r=dict(model="Example 64GB",shop="example",day="2026-12-22",
           url="https://example.org/sale",wear="Trầy xước",price=1000000)
    assert not ml.panel([r,dict(r,day="2026-12-23",wear="Xước cấn")])
    assert not ml.panel([r,dict(r,shop="another",wear="Xước cấn")])
    assert "1.000.000" in ml.panel([r,dict(r,wear="Xước cấn",price=900000)])
