"""Indicative KHMT2 rules for continued use, independent of resale price."""
from backend.schemas import ClientInput, AIExteriorResult, AIBatteryResult


def vnd(amount):
    return f"{amount:,}".replace(",", ".") + " đ"


def reuse_advice(client: ClientInput, exterior: AIExteriorResult, battery: AIBatteryResult,
                 row: dict, resale: int, battery_discount: int,
                 grade_cost: int, lo: int, hi: int, review: list[str], glass: int) -> str:
    """Estimate a repair scenario only when the reference condition is known."""
    health = battery.battery_health_percent
    repairs = {}
    if health is not None and health <= lo:
        repairs["pin"] = row["battery_cost_vnd"]
    if not client.screen_touch_ok or client.screen_dead_pixel:
        repairs["cụm màn hình"] = row["screen_cost_vnd"]
    if not client.speaker_mic_ok:
        repairs["loa/mic"] = row["speaker_mic_cost_vnd"]
    if not client.gyro_gps_ok:
        repairs["cảm biến/định vị"] = row["sensor_cost_vnd"]

    if glass:
        repairs["kính trước"] = glass
    checks = list(review)
    if battery.has_panic_full:
        checks.append("xác minh nguyên nhân panic-full")
    if exterior.grade == "C":
        checks.append("kiểm tra mức hư hại vỏ và kính")
    if health is None:
        checks.append("đo lại pin vì giá chưa tính hao mòn pin")
    if not battery.is_genuine_parts:
        checks.append("xác minh nguồn gốc linh kiện")
    if battery.has_reset_counter:
        checks.append("đối chiếu ResetCounter với Boot failure count")
    if (battery.raw_warning_text or "").strip() and not checks and "pin" not in repairs:
        checks.append("xem lại cảnh báo trong hồ sơ")

    if battery.has_panic_full or exterior.grade == "C":
        label = "D · Cần kiểm tra chuyên sâu trước khi quyết định sửa hoặc bán."
    elif checks:
        label = "Chưa đủ cơ sở xếp mức tái sử dụng."
    elif repairs:
        label = "C · Ưu tiên kiểm tra và cân nhắc sửa để dùng tiếp."
    elif exterior.grade == "B" or health < hi or exterior.defects:
        label = "B · Có thể dùng tiếp. Khi bán, hãy nêu rõ tình trạng hao mòn."
    else:
        label = "A · Có thể tiếp tục dùng hoặc bán lại theo kết quả hiện có."

    lines = ["Tái sử dụng " + label if not label.startswith("Chưa") else label]
    if checks:
        lines.append("Cần " + ", ".join(checks) + ".")
    if repairs:
        lines.append("Hạng mục cần kiểm tra và báo giá gồm " + ", ".join(repairs) + ".")
    if not client.screen_touch_ok:
        lines.append("Ưu tiên kiểm tra vùng liệt trước khi chuyển giao máy.")
    if battery.has_panic_full:
        lines.append("Sao lưu dữ liệu và kiểm tra nguyên nhân khởi động lại trước khi bán.")
    if resale == 0:
        lines.append("Cần định giá thủ công. Giá chạm sàn không quyết định khả năng sử dụng.")
    if repairs and not checks and min(repairs.values()) > 0:
        # Price from the reference, never add repair costs to a floored price.
        # Repair only listed faults. Keep wear on the body and any untouched battery.
        after = row["market_price_vnd"]
        after -= grade_cost
        if "pin" not in repairs:
            after -= battery_discount
        cost = sum(repairs.values())
        if after > 0:
            ratio = f"{100 * cost / after:.2f}".replace(".", ",")
            lines.append(f"Nếu sửa hết các mục trên, chi phí mẫu {vnd(cost)} bằng {ratio}% "
                         f"giá trị bán lại dự kiến sau sửa ({vnd(after)}).")
            net = after - cost
            if net > resale:
                lines.append(f"Sau khi trừ tiền sửa, dự kiến còn {vnd(net)}, cao hơn bán ngay {vnd(net-resale)}.")
            elif net == resale:
                lines.append("Sửa rồi bán dự kiến hòa vốn so với bán ngay. Ưu tiên sửa nếu muốn dùng tiếp.")
            else:
                lines.append(f"Sửa rồi bán dự kiến thấp hơn bán ngay {vnd(resale-net)} sau khi trừ tiền sửa.")
            if cost >= after:
                lines.append("Nên hỏi thêm báo giá và cân nhắc nhu cầu dùng tiếp.")
    if battery.has_panic_full or exterior.grade == "C" or (repairs and resale == 0):
        lines.append("Nếu kỹ thuật viên xác nhận máy không thể dùng lại, hãy chuyển tới điểm thu hồi điện tử.")
    return " ".join(lines)
