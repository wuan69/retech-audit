"""Sourced repair scenarios and production footprints for exact SKUs."""
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

EVIDENCE=Path(__file__).resolve().parents[2]/"data/khmt2_evidence.json"


def references():
    return json.loads(EVIDENCE.read_text(encoding="utf-8"))


def supplement(row, today=None):
    evidence=references()
    model=row["phone_model"]
    family=model.rsplit(" ",1)[0]
    when=date.fromisoformat(evidence["as_of"])
    if 0 <= ((today or date.today())-when).days <= 90:
        for kind,entry in evidence["repairs"].get(family,{}).items():
            if kind not in ("battery","screen") or type(entry[0]) is not int or entry[0]<=0:
                raise ValueError("Chi phí tham khảo sai định dạng")
            row[kind+"_cost_vnd"]=entry[0]
            row.setdefault("repair_basis",[]).append(f"{entry[1]} {entry[0]:,} đ".replace(",","."))
    if model in evidence["production"]:
        total,share,_=evidence["production"][model]
        if not 0<total<1000 or not 0<share<=100:
            raise ValueError("Hệ số CO₂e không hợp lệ")
        row["co2_kg"]=Decimal(str(total))*Decimal(str(share))/100
        row["carbon_basis"]=f"Apple · {total} kg CO₂e × {share}% sản xuất"
    return row
