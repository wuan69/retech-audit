import base64
import csv
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import ValidationError

from backend.main import app
from backend.services.pricing_engine import calculate_final_audit, DEMO_CSV, UnknownPhoneModel, PriceDataError
from backend.schemas import FinalAuditResponse
from tests.contracts import MOCK_CLIENT_INPUT as CLIENT, MOCK_AI_EXTERIOR_RESULT as EXT, MOCK_AI_BATTERY_RESULT as BAT, MOCK_FINAL_API_RESPONSE as FINAL

class BackendTests(unittest.TestCase):
    def calc(self, client=None, ext=None, bat=None, **kwargs):
        return calculate_final_audit({**CLIENT, **(client or {})}, {**EXT, **(ext or {})}, {**BAT, **(bat or {})}, **kwargs)
    def test_exact_contract(self):
        result = self.calc()
        self.assertEqual(set(result), set(FINAL))
        FinalAuditResponse.model_validate(result)
        self.assertEqual(result["suggested_price"], 8965000)
        self.assertEqual(result["co2_saved_kg"], 68.5)
    def test_unknown_battery(self):
        r=self.calc(bat={"battery_health_percent":None})
        self.assertIsNone(r["battery_health"])
        self.assertEqual(r["suggested_price"],9765000)
    def test_system_logs(self):
        r=self.calc(bat={"has_panic_full":True,"has_reset_counter":True})
        self.assertIn("Panic-full",r["system_log_note"])
        self.assertIn("ResetCounter",r["system_log_note"])
        self.assertEqual(r["suggested_price"],8965000)
    def test_no_duplicate_reset_note(self):
        self.assertEqual(self.calc()["system_log_note"].count("ResetCounter"), 1)
    def configured(self, config, **kw):
        from backend.services.pricing_engine import RULES_PATH
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "rules.json"
            path.write_text(json.dumps({**json.loads(RULES_PATH.read_text()), **config}))
            return self.calc(rules_path=path, **kw)

    def test_custom_rules(self):
        self.assertEqual(self.configured({"grade_b_pct": 5})["suggested_price"], 9175000)

    def test_invalid_rules(self):
        for cfg in ({"grade_b_pct": 16}, {"parts_pct": 101}, {"battery_full_at": 90},
                    {"display_pct": -1}, {"audio_pct": True}, {"version": 1}):
            with self.subTest(cfg=cfg), self.assertRaises(PriceDataError):
                self.configured(cfg)

    def test_multi_fault_example(self):
        r = self.calc(client={"screen_dead_pixel":True, "speaker_mic_ok":False, "gyro_gps_ok":False},
                      bat={"battery_health_percent":85})
        self.assertEqual(r["suggested_price"], 6765000)
        self.assertEqual([d["amount"] for d in r["price_deductions"]],
                         [-735000, -500000, -1500000, -500000, -500000])

    def test_model_override(self):
        cfg = {"verified_model_costs_vnd": {CLIENT["phone_model"]: {"B": 800000}}}
        self.assertEqual(self.configured(cfg)["suggested_price"], 8900000)

    def test_front_crack(self):
        ext = {"grade":"C", "defects":["Nứt kính mặt trước"]}
        r = self.calc(ext=ext, client={"screen_touch_ok":False})
        self.assertEqual(r["suggested_price"], 7200000)
        self.assertIn("ép kính", self.calc(ext=ext)["ai_advice"])
        cfg = {"verified_model_costs_vnd": {CLIENT["phone_model"]: {"front_glass": 600000}}}
        self.assertEqual(self.configured(cfg,ext=ext)["suggested_price"], 9100000)

    def test_ambiguous_glass(self):
        r = self.calc(ext={"grade":"C","defects":["Nứt kính"]})
        self.assertIn("tạm chưa trừ",r["ai_advice"])

    def test_parts_overlap(self):
        bat = {"is_genuine_parts":False, "raw_warning_text":"Pin không xác định",
               "battery_health_percent":68}
        self.assertEqual(self.calc(bat=bat)["suggested_price"], 8765000)
        bat["raw_warning_text"] = "Camera không xác định"
        self.assertEqual(self.calc(bat=bat)["suggested_price"], 7715000)

    def test_deduction_total(self):
        r = self.calc()
        self.assertEqual(r["original_market_price"] + sum(d["amount"] for d in r["price_deductions"]), r["suggested_price"])
    def test_grade_a_no_faults(self):
        r = self.calc(ext={"grade":"A"}, bat={"battery_health_percent":100})
        self.assertEqual(r["suggested_price"], 10500000)
        self.assertEqual(r["price_deductions"], [])
    def test_battery_thresholds(self):
        for health, expected in [(0,1000000),(79,1000000),(80,1000000),(84,600000),(85,500000),(89,100000),(90,0),(100,0)]:
            with self.subTest(health=health):
                self.assertEqual(self.calc(ext={"grade":"A"},bat={"battery_health_percent":health})["suggested_price"],10500000-expected)
    def test_screen_no_double_charge(self):
        r = self.calc(client={"screen_touch_ok":False,"screen_dead_pixel":True})
        self.assertEqual(r["suggested_price"],8965000-2500000)
        self.assertEqual(sum(d["reason"].startswith("Lỗi màn hình") for d in r["price_deductions"]),1)
    def test_all_faults(self):
        r=self.calc(client={"screen_touch_ok":False,"screen_dead_pixel":True,"speaker_mic_ok":False,"gyro_gps_ok":False}, ext={"grade":"C"}, bat={"battery_health_percent":70,"is_genuine_parts":False})
        self.assertEqual(r["suggested_price"],4425000)
        self.assertEqual(len(r["price_deductions"]),5)
    def test_price_floor(self):
        with tempfile.TemporaryDirectory() as d:
            with DEMO_CSV.open() as f: row=next(csv.DictReader(f))
            row["market_price_vnd"]="100000"
            p=Path(d)/"price.csv"
            with p.open("w",newline="") as f:
                w=csv.DictWriter(f,fieldnames=list(row));w.writeheader();w.writerow(row)
            r=self.calc(price_csv=p)
            self.assertEqual(r["suggested_price"],0)
            self.assertIn("định giá thủ công", r["ai_advice"])
            self.assertNotIn("Tái sử dụng D", r["ai_advice"])
            self.assertEqual(sum(x["amount"] for x in r["price_deductions"]),-100000)
            self.assertEqual(r["co2_saved_kg"],0)
    def test_strict_types(self):
        for changes in ({"screen_touch_ok":"false"},{"screen_touch_ok":1},{"screen_touch_ok":None},{"unexpected":True}):
            with self.subTest(changes=changes), self.assertRaises(ValidationError): self.calc(client=changes)
        for health in [-1,101,82.5,True]:
            with self.subTest(health=health), self.assertRaises(ValidationError): self.calc(bat={"battery_health_percent":health})
        with self.assertRaises(ValidationError): self.calc(ext={"grade":"D"})
    def test_model_not_found(self):
        with self.assertRaises(UnknownPhoneModel): self.calc(client={"phone_model":"Unsupported"})
    def test_invalid_csv(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"invalid.csv";p.write_text("phone_model,price\nfoo,1\n")
            with self.assertRaises(PriceDataError): self.calc(price_csv=p)
    def test_qr_png(self):
        b=base64.b64decode(self.calc()["qr_code_base64"].split(",",1)[1],validate=True)
        with Image.open(io.BytesIO(b)) as im:
            self.assertEqual(im.format,"PNG"); self.assertGreater(im.width,100);im.verify()
    def test_unique_ids(self):
        self.assertNotEqual(self.calc()["audit_id"],self.calc()["audit_id"])
    def test_api_valid(self):
        with patch.dict(os.environ,{"AUDIT_MODE":"mock"}), TestClient(app) as c:
            c.headers["X-Device-Session"]=c.post("/api/v1/device-session").json()["session_id"]
            r=c.post("/api/v1/audit",json=CLIENT)
            self.assertEqual(r.status_code,200);self.assertEqual(r.headers["X-Audit-Mode"],"mock");self.assertEqual(r.json()["suggested_price"],8965000)
            self.assertEqual(set(r.json()),set(FINAL))
    def test_api_invalid_and_unknown(self):
        with patch.dict(os.environ,{"AUDIT_MODE":"mock"}), TestClient(app) as c:
            c.headers["X-Device-Session"]=c.post("/api/v1/device-session").json()["session_id"]
            self.assertEqual(c.post("/api/v1/audit",json={}).status_code,422)
            self.assertEqual(c.post("/api/v1/audit",json={**CLIENT,"screen_touch_ok":"true"}).status_code,422)
            self.assertEqual(c.post("/api/v1/audit",json={**CLIENT,"phone_model":"Unsupported"}).status_code,409)
    def test_real_mode_blocks_mock(self):
        with patch.dict(os.environ,{"AUDIT_MODE":"real"}), TestClient(app) as c:
            self.assertEqual(c.post("/api/v1/audit",json=CLIENT).status_code,503)
    def test_routes(self):
        with TestClient(app) as c:
            self.assertEqual(c.get("/").status_code,200)
            self.assertEqual(c.get("/frontend/assets/hardware_test.js").status_code,200)
            self.assertEqual(c.get("/docs").status_code,200)




class ReuseTests(unittest.TestCase):
    def assess(self, grade="A", health=95, client=None, **changes):
        bat = dict(BAT, battery_health_percent=health, has_reset_counter=False, raw_warning_text=None)
        out = calculate_final_audit({**CLIENT, **(client or {})}, dict(EXT, grade=grade, defects=[]),
                                    {**bat, **changes})
        self.assertEqual(set(out), set(FINAL))
        self.assertEqual(out["overall_grade"], grade)
        self.assertEqual(out["suggested_price"], out["original_market_price"] +
                         sum(d["amount"] for d in out["price_deductions"]))
        return out["ai_advice"]

    def test_clean_and_worn(self):
        self.assertIn("Tái sử dụng A", self.assess(health=90))
        self.assertIn("Tái sử dụng B", self.assess(health=81))
        self.assertIn("Tái sử dụng B", self.assess("B"))

    def test_battery_repair(self):
        text = self.assess("B", 68)
        for part in ("Tái sử dụng C", "1.000.000 đ", "9.765.000 đ", "10,24%"):
            self.assertIn(part, text)

    def test_repair_keeps_battery_wear(self):
        text = self.assess("B", 82, {"speaker_mic_ok": False})
        self.assertIn("500.000 đ", text)
        self.assertIn("8.965.000 đ", text)

    def test_one_screen_cost(self):
        text = self.assess(client={"screen_dead_pixel": True, "screen_touch_ok": False})
        self.assertIn("2.500.000 đ", text)

    def test_no_unfounded_quote(self):
        for args in ({"health": None}, {"is_genuine_parts": False}, {"has_reset_counter": True}):
            text = self.assess(client={"gyro_gps_ok": False}, **args)
            self.assertIn("Chưa đủ", text)
            self.assertNotIn("sau sửa", text)

    def test_manual_review(self):
        self.assertIn("Tái sử dụng D", self.assess("C"))
        self.assertIn("Tái sử dụng D", self.assess(has_panic_full=True))

    def test_long_log(self):
        self.assertIn("Chưa đủ", self.assess(raw_warning_text="Cảnh báo " * 1000))


if __name__ == "__main__": unittest.main()
