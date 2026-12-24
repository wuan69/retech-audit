"""QR and printable Green Device Passport artwork.

The QR contains a readable text snapshot. It is explicitly a DEMO snapshot,
not a signed certificate and not an online verification mechanism.
"""
from __future__ import annotations

import base64
import io
import json
from pathlib import Path
from typing import Any

import qrcode
from PIL import Image, ImageDraw, ImageFont


def co2_label(payload):
    value = payload.get("co2_saved_kg")
    return "Đang cập nhật" if value is None else f"{value:g} kg"


def build_passport_text(payload: dict[str, Any]) -> str:
    """Create a compact, human-readable payload suitable for phone camera scanners."""
    deductions = payload.get("price_deductions") or []
    deduction_lines = [f"- {item['reason']}: {abs(int(item['amount'])):,} VND" for item in deductions]
    health = payload.get("battery_health")
    battery_label = "Unknown" if health is None else f"{health}%"
    lines = [
        "RETECH AUDIT | GREEN DEVICE PASSPORT | DEMO",
        f"Audit ID: {payload.get('audit_id', 'N/A')}",
        f"Device: {payload.get('phone_model', 'N/A')}",
        f"Market reference: {int(payload.get('original_market_price', 0)):,} VND",
        f"Suggested price: {int(payload.get('suggested_price', 0)):,} VND",
        f"Exterior grade: {payload.get('overall_grade', 'N/A')}",
        f"Battery health: {battery_label}",
        f"Parts warning (AI): {'None detected' if payload.get('is_genuine_parts') else 'Check parts'}",
        f"Hardware: {payload.get('hardware_summary', 'Not available')}",
        f"System log: {'Review needed' if payload.get('system_log_note') else 'No warning reported'}",
        f"Potential CO2 scenario: {co2_label(payload)}",
        "Price deductions:",
        *(deduction_lines or ["- None"]),
        f"Advice: {payload.get('ai_advice', 'Not available')}",
        "NOTICE: DEMO estimate only. Not an official certification, appraisal, or anti-fraud proof.",
    ]
    text = "\n".join(lines)
    if len(text.encode("utf-8")) > 2200:
        # Preserve the decision and ID when OCR text exceeds QR capacity.
        lines = [line for line in lines if not line.startswith("- ")]
        lines = ["System log: See audit record" if line.startswith("System log:") else
                 "Price deductions: See audit record" if line == "Price deductions:" else line
                 for line in lines]
        text = "\n".join(lines)
    if len(text.encode("utf-8")) > 2200:
        text = "\n".join(line for line in lines if not line.startswith(("Advice:",)))
    return text


def generate_qr_code(payload: dict | str) -> str:
    """Return a PNG data URL encoding all supplied passport text/details."""
    text = payload if isinstance(payload, str) else build_passport_text(payload)
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=4,
    )
    qr.add_data(text)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#102B24", back_color="white").convert("RGB")
    stream = io.BytesIO()
    image.save(stream, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode("ascii")


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/Library/Fonts/Arial Bold.ttf" if bold else "/Library/Fonts/Arial.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def generate_passport_card(payload: dict[str, Any], output_path: str | Path) -> Path:
    """Render a polished PNG passport card for demo/printing; separate from QR payload."""
    width, height = 1200, 1500
    bg = "#F3F7F4"
    ink = "#16352B"
    muted = "#60766C"
    green = "#176B4D"
    gold = "#D5A94B"
    image = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(image)

    # Deep-green masthead and accent stripe.
    draw.rounded_rectangle((42, 42, width - 42, 340), radius=38, fill=ink)
    draw.rounded_rectangle((42, 42, width - 42, 57), radius=7, fill=gold)
    draw.text((92, 100), "RETECH AUDIT", font=_font(35, True), fill="#D6E9DE")
    draw.text((92, 160), "GREEN DEVICE", font=_font(66, True), fill="white")
    draw.text((92, 235), "PASSPORT", font=_font(66, True), fill="#BFE4CF")
    draw.text((94, 315), "DEMO EDITION  •  NOT AN OFFICIAL CERTIFICATE", font=_font(19, True), fill="#E6D6A9")

    # Device and pricing panel.
    draw.rounded_rectangle((42, 375, width - 42, 735), radius=30, fill="white", outline="#D8E4DC", width=3)
    draw.text((88, 420), str(payload.get("phone_model", "Unknown device")), font=_font(42, True), fill=ink)
    draw.text((88, 490), f"AUDIT ID  {payload.get('audit_id', 'N/A')}", font=_font(21), fill=muted)
    draw.text((88, 555), "SUGGESTED PRICE", font=_font(21, True), fill=muted)
    price = f"{int(payload.get('suggested_price', 0)):,} VND"
    draw.text((88, 592), price, font=_font(58, True), fill=green)
    draw.text((90, 675), f"Market reference: {int(payload.get('original_market_price', 0)):,} VND", font=_font(21), fill=muted)

    # Condition chips.
    draw.rounded_rectangle((42, 770, 570, 1005), radius=28, fill="#E4F0E8")
    draw.rounded_rectangle((600, 770, width - 42, 1005), radius=28, fill="#FFF3D8")
    draw.text((82, 812), "EXTERIOR GRADE", font=_font(20, True), fill=muted)
    draw.text((82, 860), str(payload.get("overall_grade", "N/A")), font=_font(82, True), fill=green)
    battery = payload.get("battery_health")
    battery_text = "Unknown" if battery is None else f"{battery}%"
    draw.text((640, 812), "BATTERY HEALTH", font=_font(20, True), fill=muted)
    draw.text((640, 860), battery_text, font=_font(68, True), fill="#94651B")

    # Details.
    draw.text((78, 1050), "INSPECTION SUMMARY", font=_font(24, True), fill=ink)
    details = [
        f"Hardware: {payload.get('hardware_summary', 'N/A')}",
        f"Parts status (AI): {'No warning detected' if payload.get('is_genuine_parts') else 'Check parts'}",
        f"Potential CO2 scenario: {co2_label(payload)}",
    ]
    y = 1100
    for line in details:
        # Wrap long text to keep it inside the card.
        while len(line) > 82:
            cut = line.rfind(" ", 0, 82)
            if cut < 1:
                cut = 82
            draw.text((82, y), line[:cut], font=_font(19), fill=muted)
            line = line[cut:].strip()
            y += 31
        draw.text((82, y), line, font=_font(19), fill=muted)
        y += 38

    # QR block.
    qr_data = payload.get("qr_code_base64")
    if qr_data:
        raw = base64.b64decode(qr_data.split(",", 1)[1], validate=True)
        qr_image = Image.open(io.BytesIO(raw)).convert("RGB")
        qr_image.thumbnail((220, 220))
        x, yq = width - 310, 1050
        draw.rounded_rectangle((x - 18, yq - 18, x + 238, yq + 275), radius=20, fill="white", outline="#D8E4DC", width=2)
        image.paste(qr_image, (x, yq))
        draw.text((x - 1, yq + 230), "SCAN PASSPORT", font=_font(17, True), fill=green)

    # Warning / disclaimer footer.
    draw.rounded_rectangle((42, 1370, width - 42, 1455), radius=20, fill="#FCE9E5")
    warning = payload.get("system_log_note") or "No system-log warning reported."
    if len(warning) > 100:
        warning = warning[:97] + "..."
    draw.text((72, 1385), "NOTICE", font=_font(18, True), fill="#9A3D32")
    draw.text((72, 1415), warning, font=_font(16), fill="#713B35")

    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, format="PNG", optimize=True)
    return target
