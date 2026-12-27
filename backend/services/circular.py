"""Transparent screening heuristics. Unknown readings do not count as successful tests."""
from collections import OrderedDict
from time import monotonic
from backend.services import evidence

# Process-local, bounded and accessed only under device_session._lock.
_seen = OrderedDict()
WEIGHTS = {"iPhone 14 Pro": (206,111849), "iPhone 13": (174,111872), "iPhone 11 Pro": (188,111879)}


def repeated(hashes, session, now):
    while _seen and next(iter(_seen.values()))[0] <= now:
        _seen.popitem(last=False)
    return sum(h in _seen and _seen[h][1]!=session for h in set(hashes))


def remember(hashes, session, now):
    for h in hashes:
        _seen.setdefault(h,(now+86400,session))
    while len(_seen)>4096:
        _seen.popitem(last=False)


def environment(model, co2, repair=None):
    family=model.rsplit(" ",1)[0]
    grams,doc=WEIGHTS.get(family,(None,None))
    basis=evidence.references()["production"].get(model)
    verified=basis and co2 is not None and abs(basis[0]*basis[1]/100-co2)<.01
    gross=round(co2,2) if verified else None
    return dict(mass_g=grams, mass_url=f"https://support.apple.com/en-us/{doc}" if doc else None,
                production_kg=gross, source=basis[2] if verified else None,
                repair_kg=repair, net_kg=round(gross-repair,2) if gross is not None and repair is not None else None)


def assess(r,d,duplicates=0):
    m=d["measurements"]
    states=d["statuses"]
    b=d["battery"]
    health=r["battery_health"]
    model=r["phone_model"]
    grade=r["overall_grade"]
    base=r["original_market_price"]
    pending=[k for k,v in states.items() if v in ("INCONCLUSIVE","UNSUPPORTED")]
    flags=[]
    real=d["mode"]=="real"
    if duplicates:
        flags.append(f"{duplicates} ảnh trùng phiên khác")
    if d.get("same_image"):
        flags.append("Trùng ảnh giữa các góc chụp")
    apple=model.lower().startswith("iphone")
    os=m.get("platform_hint")
    if real and ((apple and os=="Android") or (not apple and os=="iOS")):
        flags.append("Nền tảng trình duyệt khác dòng máy trên ảnh")
    brand=d.get("visual_brand")
    if real and brand and not (apple and brand=="Apple") and not model.lower().startswith(brand.lower()+" "):
        flags.append("Thương hiệu trên vỏ khác thông tin thiết bị")
    if d["exterior"]["confidence"]<.65:
        flags.append("Độ tin cậy ngoại quan thấp")
    if not r["is_genuine_parts"]:
        flags.append("Cần xác minh linh kiện")
    if b["has_panic_full"] or b["has_reset_counter"]:
        flags.append("Cần kiểm tra nhật ký hệ thống")
    if health is None:
        flags.append("Chưa đọc được pin")
    if pending:
        flags.append(f"{len(pending)} phép đo chưa kết luận")
    metrics=[]
    if m.get("max_contacts"):
        metrics.append(f"Cảm ứng đồng thời · {m['max_contacts']} điểm")
    a=m["audio"]
    if isinstance(a,dict):
        metrics.append(f"Mic · {100*a['active']:.0f}% có tín hiệu · {100*a['clipped']:.2f}% cắt đỉnh")
        if "spread_db" in a:
            metrics.append(f"Dao động tín hiệu · {max(a['spread_db']):.1f} dB")
        if "harmonic_db" in a:
            metrics.append(f"Hài bậc hai so với âm chính · {max(a['harmonic_db']):.1f} dB")
    motion=m["motion"]
    if isinstance(motion,dict) and "gap_ms" in motion:
        metrics.append(f"Khoảng ngắt cảm biến lớn nhất · {motion['gap_ms']} ms")
    for side,title in (("rear","Camera sau"),("front","Camera trước")):
        if isinstance(m[side],list):
            values=[x["detail"] for x in m[side]]
            focus=m[side][0].get("focus_mode")
            metrics.append(f"{title} · chi tiết {min(values)}–{max(values)}"+(f" · nét {focus}" if focus else ""))
    if isinstance(motion,dict) and motion.get("gap_ms",0)>1000:
        flags.append("Dữ liệu chuyển động bị ngắt quãng")
    if isinstance(a,dict) and max(a.get("spread_db",[0]))>18:
        flags.append("Âm thanh chưa ổn định")
    if b["raw_warning_text"] and not (b["has_panic_full"] or b["has_reset_counter"]):
        flags.append("Có cảnh báo cần xác minh")
    needs=[]
    if health is not None and health<=d["rules"]["battery_full_at"]:
        needs.append("battery")
    if m["display"]=="issue":
        needs.append("screen")
    costs=[d["price"].get(k+"_cost_vnd") for k in needs]
    cost=sum(costs) if all(costs) and (needs or grade!="C") else None
    if grade=="C" and "screen" not in needs:
        cost=None
    # No point score for incomplete measurements.
    score=None if pending or health is None else max(0,round(
        100-{"A":0,"B":8,"C":22}[grade]-.4*(100-health)
        -20*(m["display"]=="issue")-10*(not r["is_genuine_parts"])))
    reuse=None if score is None else round(.7*score+30*r["suggested_price"]/max(1,base))
    if not real:
        metrics.append("Dữ liệu mẫu · Không xác thực thiết bị")
    if flags:
        action="Kiểm tra bổ sung"
    elif cost and cost>=base:
        action="Đánh giá tận dụng linh kiện"
    elif needs or grade=="C":
        action="Kiểm tra sửa chữa để dùng lại"
    elif grade=="A" and health>=85:
        action="Có thể bán lại hoặc chuyển nhượng"
    else:
        action="Tiếp tục sử dụng"
    return dict(action=action,health_score=score,reuse_score=reuse,repair_vnd=cost,
                confidence=max(0,round(100*d["exterior"]["confidence"])-15*len(flags)) if real else None,
                flags=flags,metrics=metrics,environment=environment(model,r["co2_saved_kg"]),
                resale=d.pop("_resale",None) if real and not flags else None,
                demo=not real,version=1)


def prepare(r,d,session):
    hashes=d.pop("_images",[])
    now=monotonic()
    count=repeated(hashes,session,now)
    d["same_image"]=len(hashes)!=len(set(hashes))
    r["circular"]=assess(r,d,count)
    if count or d["same_image"] or any("khác" in x for x in r["circular"]["flags"]):
        r["ai_advice"]="Cần đối chiếu trực tiếp thiết bị và ảnh trước khi dùng kết quả. Giá tạm tính."

    return lambda: remember(hashes,session,now)
