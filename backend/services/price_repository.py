"""Read-only source for the team's approved catalog. No writes to public."""
import os
from decimal import Decimal


def postgres_price(model):
    from backend.services.pricing_engine import UnknownPhoneModel, PriceDataError, MONEY_FIELDS
    try:
        import psycopg
        from psycopg.rows import dict_row
        with psycopg.connect(os.environ["RETECH_PRICE_DSN"],connect_timeout=5,row_factory=dict_row) as c:
            c.execute("SET TRANSACTION READ ONLY")
            row=c.execute("""SELECT m.phone_model,p.price_id,p.valid_from,p.source_ref,p.market_price_vnd,
                p.co2_kg,p.battery_cost_vnd,p.screen_cost_vnd,p.speaker_mic_cost_vnd,p.sensor_cost_vnd
                FROM public.phone_prices p JOIN public.phone_models m ON m.model_id=p.model_id
                WHERE lower(m.phone_model)=lower(%s) AND p.is_demo IS FALSE AND p.valid_from<=CURRENT_TIMESTAMP
                ORDER BY p.valid_from DESC,p.price_id DESC LIMIT 1""",(model.strip(),)).fetchone()
    except Exception as exc:
        raise PriceDataError("Không đọc được bảng giá PostgreSQL.") from exc
    if not row:
        raise UnknownPhoneModel("Chưa có giá PostgreSQL cho "+model)
    for k in MONEY_FIELDS:
        if type(row[k]) is not int or row[k]<0 or (k=="market_price_vnd" and not row[k]):
            raise PriceDataError("Giá hoặc chi phí không hợp lệ.")
    if row["co2_kg"] is not None:
        value=Decimal(row["co2_kg"])
        if not value.is_finite() or value<0:
            raise PriceDataError("Hệ số CO₂ không hợp lệ.")
        row["co2_kg"]=value
    return row
