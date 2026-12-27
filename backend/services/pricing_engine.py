"""Provisional KHMT2 rules. All fixture costs are illustrative, not market research."""
import csv
import os
from backend.services.diagnostics import Measurements
import json
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from uuid import uuid4

from backend.schemas import ClientInput, AIExteriorResult, AIBatteryResult, FinalAuditResponse
from backend.services.reuse import reuse_advice
from backend.services.qr_generator import generate_qr_code

ROOT = Path(__file__).resolve().parents[2]
DEMO_CSV = ROOT / "tests/test_khmt2_backend/fixtures/phone_prices_demo.csv"
REAL_CSV = ROOT / "data/phone_prices.csv"
RULES_PATH = ROOT / "data/pricing_rules.json"
MONEY_FIELDS = ("market_price_vnd", "battery_cost_vnd", "screen_cost_vnd", "speaker_mic_cost_vnd", "sensor_cost_vnd")
REQUIRED_FIELDS = {"phone_model", "co2_kg", *MONEY_FIELDS}

MARKET = ROOT / "data/market.json"


def price_source(mode):
    if mode=="replay" and os.getenv("REPLAY_MARKET")=="1":
        return MARKET
    if mode=="real" and os.getenv("PRICE_SOURCE","market")=="market":
        return MARKET
    if mode == "real" and os.getenv("PRICE_SOURCE","demo") == "catalog":
        return REAL_CSV
    return DEMO_CSV


class UnknownPhoneModel(ValueError):
    pass

class PriceDataError(ValueError):
    pass


def load_pricing_rules(path: Path) -> dict:
    percentages = {"grade_b_pct", "grade_c_pct", "display_pct", "touch_pct",
                   "audio_pct", "sensor_pct", "parts_pct"}
    numbers = percentages | {"battery_full_at", "battery_zero_at"}
    try:
        cfg = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        if set(cfg) != numbers | {"version", "verified_model_costs_vnd"} or cfg["version"] != 2:
            raise ValueError
        if any(type(cfg[k]) is not int or not 0 <= cfg[k] <= 100 for k in numbers):
            raise ValueError
        if (cfg["grade_b_pct"] > cfg["grade_c_pct"] or cfg["display_pct"] > cfg["touch_pct"]
                or cfg["battery_full_at"] >= cfg["battery_zero_at"]):
            raise ValueError
        overrides = cfg["verified_model_costs_vnd"]
        if not isinstance(overrides, dict):
            raise ValueError
        for model, costs in overrides.items():
            if not model.strip() or not isinstance(costs, dict) or set(costs) - {"B", "C", "front_glass"}:
                raise ValueError
            if any(type(v) is not int or v <= 0 for v in costs.values()):
                raise ValueError
        return cfg
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise PriceDataError("Cấu hình định giá không hợp lệ.") from exc


def _percent(amount, pct):
    return _money(Decimal(amount) * pct / 100)


def _front_damage(defects):
    """Only classify explicit front damage. Free text is not a parts diagnosis."""
    front = other = ambiguous = False
    for text in defects:
        text = text.casefold()
        if re.search(r"không (có )?(bị )?(nứt|vỡ|bể|trầy|xước)", text):
            ambiguous = True
            continue
        other |= bool(re.search(r"viền|khung|lưng|camera|cạnh|vỏ", text))
        front |= bool(re.search(r"màn hình|kính trước|mặt trước|kính mặt trước", text))
        if "kính" in text and not re.search(r"màn hình|trước|sau|lưng|camera", text):
            ambiguous = True
    return front, other, ambiguous


def _parts_overlap(text, charged):
    groups = {"battery": r"\bpin\b|battery", "screen": r"màn hình|display|screen",
              "audio": r"\bloa\b|\bmic\b|microphone|speaker",
              "sensor": r"cảm biến|gps|gyro", "camera": r"camera"}
    found = {k for k, pattern in groups.items() if re.search(pattern, text, re.I)}
    return bool(charged) and (len(found) != 1 or bool(found & charged))


def _money(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def load_phone_price(phone_model: str, csv_path: Path, *, live_info=None) -> dict:
    """Exact model match ignoring surrounding spaces and letter case."""
    if Path(csv_path)==MARKET:
        from backend.services.market import quote
        info=live_info if live_info is not None else quote(phone_model)
        if live_info is not None and info["model"]!=phone_model:
            raise PriceDataError("Phiên bản báo giá không khớp.")
        if not info or not info["ready"]:
            raise UnknownPhoneModel("Thiếu giá thị trường đủ tin cậy cho "+phone_model)
        model=info["model"]
        row=dict.fromkeys(MONEY_FIELDS,0)
        row.update(phone_model=model,co2_kg=None,missing_costs=True)
        if os.getenv("RETECH_PRICE_DSN") or (REAL_CSV.exists() and REAL_CSV.stat().st_size):
            try:
                row=load_phone_price(model,REAL_CSV)
            except UnknownPhoneModel:
                pass
        if row.get("missing_costs"):
            from backend.services.evidence import supplement
            try:
                supplement(row)
            except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
                raise PriceDataError("Kiểm tra dữ liệu tham chiếu.") from exc
        row.update(market_price_vnd=info["price"],market_info=info)
        return row
    if Path(csv_path)==REAL_CSV and os.getenv("RETECH_PRICE_DSN"):
        from backend.services.price_repository import postgres_price
        return postgres_price(phone_model)
    return csv_price(phone_model,csv_path)


def csv_price(phone_model, csv_path):
    try:
        with Path(csv_path).open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not REQUIRED_FIELDS.issubset(reader.fieldnames or []):
                raise PriceDataError("CSV thiếu cột theo định dạng demo. Cần thống nhất với KTPM.")
            matches = [r for r in reader if (r.get("phone_model") or "").strip().casefold() == phone_model.strip().casefold()]
        if not matches:
            raise UnknownPhoneModel(f"Chưa có dữ liệu giá cho {phone_model}.")
        if len(matches) != 1:
            raise PriceDataError("Bảng giá chứa model trùng lặp.")
        row = matches[0]
        out = {"phone_model": row["phone_model"].strip()}
        for name in MONEY_FIELDS:
            value = Decimal(row[name])
            if not value.is_finite() or value < 0 or value != value.to_integral_value():
                raise PriceDataError(f"Giá trị VND không hợp lệ: {name}.")
            out[name] = int(value)
        raw_co2 = (row["co2_kg"] or "").strip()
        co2 = Decimal(raw_co2) if raw_co2 else None
        if (co2 is not None and (not co2.is_finite() or co2 < 0)) or out["market_price_vnd"] <= 0:
            raise PriceDataError("Giá thị trường hoặc hệ số CO₂ không hợp lệ.")
        out["co2_kg"] = co2
        return out
    except (OSError, InvalidOperation, TypeError, KeyError, csv.Error, UnicodeError) as exc:
        raise PriceDataError("Không thể đọc bảng giá hợp lệ.") from exc


def calculate_final_audit(client_input: dict, ai_exterior: dict, ai_battery: dict, *, price_csv: Path | None = None, rules_path: Path | None = None, source: str = "mock", measurements: Measurements | None = None, live_info=None, details=None) -> dict:
    """3 arguments follow verify_integration.py. Default dataset is DEMO only."""
    client = measurements.pricing_flags() if measurements else ClientInput.model_validate(client_input)
    exterior = AIExteriorResult.model_validate(ai_exterior)
    battery = AIBatteryResult.model_validate(ai_battery)
    path = Path(price_csv) if price_csv is not None else DEMO_CSV
    row = load_phone_price(client.phone_model, path, live_info=live_info)
    cfg = load_pricing_rules(rules_path if rules_path is not None else RULES_PATH)
    if details is not None:
        details.update(mode=source,hardware=client.model_dump(exclude={"phone_model"}),
            measurements=measurements.model_dump(exclude_none=True) if measurements else None,
            statuses=measurements.statuses() if measurements else None,
            exterior=exterior.model_dump(),battery=battery.model_dump(),rules=cfg,
            price=row, source=("live" if live_info else "market" if path==MARKET else
                "demo" if path==DEMO_CSV else "postgres" if os.getenv("RETECH_PRICE_DSN") else "csv"))
    base = row["market_price_vnd"]
    remaining = base
    deductions = []

    def deduct(reason: str, amount: int) -> None:
        nonlocal remaining
        applied = min(max(amount, 0), remaining)
        if applied:
            deductions.append({"reason": reason if applied == amount else reason + " (giới hạn theo giá còn lại)", "amount": -applied})
            remaining -= applied

    costs = cfg["verified_model_costs_vnd"].get(row["phone_model"], {})
    grade_costs = {"A": 0, "B": costs.get("B", _percent(base, cfg["grade_b_pct"])),
                   "C": costs.get("C", _percent(base, cfg["grade_c_pct"]))}
    if grade_costs["B"] > grade_costs["C"]:
        raise PriceDataError("Giá ngoại quan B không được cao hơn C.")
    grade_cost = grade_costs[exterior.grade]
    review = []
    missing=[]
    required = [
        ("pin","battery",battery.battery_health_percent is not None and battery.battery_health_percent < cfg["battery_zero_at"]),
        ("màn hình","screen",client.screen_dead_pixel or not client.screen_touch_ok),
        ("loa/mic","speaker_mic",not client.speaker_mic_ok),
        ("cảm biến","sensor",not client.gyro_gps_ok)]
    if path==MARKET:
        missing=[name for name,key,needed in required if needed and not row[key+"_cost_vnd"]]
        if missing:
            review.append("bổ sung chi phí chưa khấu trừ cho "+", ".join(missing))
    # A low-confidence result needs manual review before pricing cosmetic wear.
    uncertain = exterior.confidence < 0.70
    if uncertain:
        review.append("đánh giá lại ảnh ngoại quan vì độ tin cậy dưới 70%, tạm chưa trừ ngoại quan")
    charged = set()
    screen_fault = not client.screen_touch_ok or client.screen_dead_pixel
    front, other, ambiguous = _front_damage(exterior.defects)
    cracked = any(re.search(r"nứt|vỡ|bể", x, re.I) and
                  re.search(r"màn hình|kính trước|mặt trước", x, re.I)
                  for x in exterior.defects)
    glass = 0
    if front and not ambiguous and not other and (screen_fault or cracked):
        grade_cost = 0
        if not screen_fault:
            glass = costs.get("front_glass", 0)
            if not glass:
                review.append("xác minh chi phí ép kính trước, chưa tính vào giá")
        elif client.screen_touch_ok and cracked:
            review.append("kiểm tra kính nứt và lỗi hiển thị cùng cụm")
    elif (screen_fault and exterior.grade != "A" and not other) or (front and other and (screen_fault or cracked)) or ambiguous:
        grade_cost = 0
        review.append("tách lỗi ngoại quan khỏi cụm màn hình, tạm chưa trừ ngoại quan")
    if uncertain:
        grade_cost = glass = 0
    grade_basis = "mức riêng theo mẫu máy" if exterior.grade in costs else f"{cfg.get('grade_'+exterior.grade.lower()+'_pct',0)}% giá tham chiếu"
    deduct(f"Ngoại quan Grade {exterior.grade} · {grade_basis}", grade_cost)
    if glass:
        deduct("Ép kính trước", glass)
        charged.add("screen")

    health = battery.battery_health_percent
    battery_discount = 0
    lo, hi = cfg["battery_full_at"], cfg["battery_zero_at"]
    if health is not None:
        wear = max(0, min(hi - lo, hi - health))
        battery_discount = _money(Decimal(row["battery_cost_vnd"]) * wear / (hi - lo))
        deduct(f"Pin còn {health}% · {wear}/{hi-lo} chi phí thay pin", battery_discount)
        if battery_discount:
            charged.add("battery")

    if screen_fault:
        pct = cfg["touch_pct"] if not client.screen_touch_ok else cfg["display_pct"]
        issues = []
        if not client.screen_touch_ok:
            issues.append("cảm ứng")
        if client.screen_dead_pixel:
            issues.append("điểm chết/ám màn")
        deduct("Lỗi màn hình: " + ", ".join(issues) + f" · {pct}% chi phí cụm màn", _percent(row["screen_cost_vnd"], pct))
        charged.add("screen")
    if not client.speaker_mic_ok:
        deduct(f"Loa/Mic không đạt · {cfg['audio_pct']}% chi phí sửa", _percent(row["speaker_mic_cost_vnd"], cfg["audio_pct"]))
        charged.add("audio")
    if not client.gyro_gps_ok:
        deduct(f"Cảm biến/định vị không đạt · {cfg['sensor_pct']}% chi phí sửa", _percent(row["sensor_cost_vnd"], cfg["sensor_pct"]))
        charged.add("sensor")
    if path==MARKET:
        if not row["screen_cost_vnd"] and not glass:
            charged.discard("screen")
        if not row["speaker_mic_cost_vnd"]:
            charged.discard("audio")
        if not row["sensor_cost_vnd"]:
            charged.discard("sensor")
    if not battery.is_genuine_parts:
        if _parts_overlap(battery.raw_warning_text or "", charged):
            review.append("chưa trừ thêm linh kiện vì có thể trùng chi phí đã tính")
        else:
            deduct(f"Cảnh báo linh kiện cần xác minh · {cfg['parts_pct']}% giá tham chiếu", _percent(base, cfg["parts_pct"]))

    if remaining != base + sum(d["amount"] for d in deductions) or not 0 <= remaining <= base:
        raise PriceDataError("Sai tổng tiền khấu trừ.")
    hardware = "; ".join([
        "Cảm ứng: " + ("Đạt" if client.screen_touch_ok else "Không đạt"),
        "Màn hình: " + ("Có lỗi báo cáo" if client.screen_dead_pixel else "Đạt"),
        "Loa/Mic: " + ("Đạt" if client.speaker_mic_ok else "Không đạt"),
        "Cảm biến/định vị: " + ("Đạt" if client.gyro_gps_ok else "Không đạt"),
    ])
    # An indicative scenario value, not measured avoided emissions or carbon credits.
    if measurements:
        hardware = measurements.summary()
        pending = measurements.pending()
        if pending:
            review.append("đo lại " + ", ".join(pending) + " (chưa khấu trừ các mục thiếu bằng chứng)")
    else:
        hardware = "Tự khai / mẫu · " + hardware
    co2 = None if row["co2_kg"] is None else (float(row["co2_kg"]) if remaining > 0 or path==MARKET else 0.0)
    audit_id = f"RT-{datetime.now(timezone.utc):%Y%m%d}-{uuid4().hex[:12].upper()}"
    advice = [reuse_advice(client, exterior, battery, row, remaining, battery_discount,
                           grade_cost, lo, hi, review, glass)]
    if path==MARKET:
        info=row["market_info"]
        advice.append(f"DEMO · Trung vị giá rao bán lẻ máy cũ từ {info['count']} cửa hàng, độ tin cậy {info['confidence'].lower()}. Giá thu mua thực tế có thể khác.")
        if live_info is not None:
            v=info["valuation"]
            advice.append(f"Giá mới lúc {max(r['at'] for r in v['sources'])[11:19]} UTC+7. Trung vị {v['median_vnd']:,} đ. "+
                          (f"ML thử nghiệm {v['ml_vnd']:,} đ, trọng số {v['ml_percent']}%." if v["ml_percent"]
                           else "Chỉ dùng trung vị. "+v["note"]))
        if missing:
            advice.append("Thiếu chi phí sửa theo máy. Giá tạm tính chưa gồm "+", ".join(missing)+".")
        if row.get("repair_basis"):
            advice.append("Mốc sửa tham khảo tại Điện Thoại Vui · "+", ".join(row["repair_basis"])+".")
        if row.get("carbon_basis"):
            advice.append(row["carbon_basis"]+". Kịch bản dùng lại thay một máy mới tương đương, chưa trừ phát thải sửa chữa. Không phải lượng giảm đã đo.")
        used=[r for r in info["rows"] if not r["reason"]]
        advice.append("Nguồn giá · "+", ".join(r["shop"] for r in used)+". Mốc cũ nhất "+min(r["at"] for r in used)[:10]+".")
    else:
        advice.append("DEMO · Giá và CO₂ chỉ mang tính tham khảo." if path == REAL_CSV else "DEMO · Giá và CO₂ theo dữ liệu mẫu.")
    advice.append({"mock": "AI mẫu.", "replay": "Dùng kết quả lưu của phone_01.", "real": "AI trực tiếp."}[source])
    advice.append("Chưa xác thực máy vật lý." if source == "real" else "Dòng máy mẫu, chưa xác thực thiết bị.")
    notes = []
    raw = (battery.raw_warning_text or "").strip()
    normalized = re.sub(r"[^a-z0-9]", "", raw.casefold())
    if raw:
        notes.append(raw)
    if battery.has_panic_full and "panicfull" not in normalized:
        notes.append("Panic-full: cần kiểm tra kỹ thuật trực tiếp.")
    if battery.has_reset_counter and "resetcounter" not in normalized:
        notes.append("ResetCounter: cần kiểm tra chi tiết Boot failure count.")
    passport_payload = {
        "demo": True,
        "audit_id": audit_id,
        "phone_model": row["phone_model"],
        "original_market_price": base,
        "suggested_price": remaining,
        "price_deductions": deductions,
        "overall_grade": exterior.grade,
        "battery_health": health,
        "is_genuine_parts": battery.is_genuine_parts,
        "hardware_summary": hardware,
        "system_log_note": "; ".join(notes) or None,
        "co2_saved_kg": co2,
        "ai_advice": " ".join(advice),
    }
    qr = generate_qr_code(passport_payload)
    result = FinalAuditResponse(
        audit_id=audit_id, phone_model=row["phone_model"], original_market_price=base,
        suggested_price=remaining, price_deductions=deductions, overall_grade=exterior.grade,
        battery_health=health, is_genuine_parts=battery.is_genuine_parts, hardware_summary=hardware,
        system_log_note="; ".join(notes) or None, co2_saved_kg=co2, qr_code_base64=qr, ai_advice=" ".join(advice),
        # quang thêm
        exterior_defects=exterior.defects,
        **({"valuation":live_info["valuation"]} if live_info else {}),
    )
    return result.model_dump(exclude_unset=True)
