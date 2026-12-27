"""Transactional KHMT2 storage. PostgreSQL requires a separately provisioned sandbox."""
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import sqlite3

from fastapi import HTTPException

STORE_DIR = Path(__file__).resolve().parents[1] / "data" / "audits"
AUDIT_ID_PATTERN = re.compile(r"^RT-\d{8}-[A-F0-9]{12}$")
DDL = Path(__file__).with_name("erd_sandbox.sql")


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def encode(obj):
    return json.dumps(obj,ensure_ascii=False,default=str,allow_nan=False,sort_keys=True)


class Unit:
    def __init__(self,conn,pg):
        self.conn,self.pg=conn,pg

    def query(self,sql,params=()):
        if self.pg:
            return self.conn.execute(sql.replace("?","%s"),params)
        return self.conn.execute(sql,tuple(str(x) if isinstance(x,Decimal) else x for x in params))

    def insert(self,table,values,returning=None):
        # Identifiers originate only from fixed server-side mappings.
        fields=",".join(values)
        marks=",".join("?" for _ in values)
        sql=f"INSERT INTO {table} ({fields}) VALUES ({marks})"
        cur=self.query(sql+(f" RETURNING {returning}" if returning else ""),tuple(values.values()))
        if returning:
            return cur.fetchone()[0]


@contextmanager
def transaction():
    dsn=os.getenv("RETECH_AUDIT_DSN","").strip()
    try:
        if dsn:
            import psycopg
            with psycopg.connect(dsn,connect_timeout=5) as conn:
                conn.execute("SET LOCAL search_path TO khmt2_stage")
                yield Unit(conn,True)
        else:
            STORE_DIR.mkdir(parents=True,exist_ok=True)
            conn=sqlite3.connect(STORE_DIR/"audit_store.sqlite3",timeout=10)
            try:
                conn.execute("PRAGMA foreign_keys=ON")
                conn.executescript(DDL.read_text(encoding="utf8").replace("BIGSERIAL","INTEGER").replace("text[]","text"))
                with conn:
                    conn.execute("BEGIN IMMEDIATE")
                    yield Unit(conn,False)
            finally:
                conn.close()
    except HTTPException:
        raise
    except Exception as exc:
        logging.getLogger(__name__).error("Audit transaction failed (%s)",type(exc).__name__)
        raise HTTPException(503,"Không thể hoàn tất giao dịch dữ liệu. Hãy thử lại.") from exc


def model_id(db,phone):
    name,capacity=phone.rsplit(" ",1)
    gb=int(capacity.upper().removesuffix("GB"))
    brand="Apple" if name.lower().startswith("iphone") else name.split()[0]
    db.query("INSERT INTO brands(brand_name) VALUES(?) ON CONFLICT(brand_name) DO NOTHING",(brand,))
    bid=db.query("SELECT brand_id FROM brands WHERE brand_name=?",(brand,)).fetchone()[0]
    db.query("""INSERT INTO phone_models(brand_id,device_model,storage_gb,phone_model)
                VALUES(?,?,?,?) ON CONFLICT(phone_model) DO NOTHING""",(bid,name,gb,phone))
    return db.query("SELECT model_id FROM phone_models WHERE phone_model=?",(phone,)).fetchone()[0]


def revoke(token):
    if token:
        with transaction() as db:
            db.query("UPDATE device_sessions SET revoked_at=? WHERE token_hash=? AND revoked_at IS NULL",
                     (now(),digest(token)))


def passport_row(db,aid,passport):
    if passport:
        db.insert("green_passports",dict(audit_id=aid,**passport))


def renew(aid,passport):
    with transaction() as db:
        if not db.query("SELECT audit_id FROM audits WHERE audit_id=?",(aid,)).fetchone():
            # A valid legacy file has no hardware flags, pricing version or session.
            from backend.schemas import FinalAuditResponse
            path=STORE_DIR/f"{aid}.json"
            r=FinalAuditResponse.model_validate_json(path.read_text(encoding="utf8")).model_dump(exclude_unset=True)
            if r["audit_id"]!=aid:
                raise HTTPException(409,"Mã phiếu cũ không khớp.")
            fields=("original_market_price","suggested_price","hardware_summary","system_log_note",
                    "co2_saved_kg","ai_advice","qr_code_base64")
            db.insert("audits",dict(audit_id=aid,model_id=model_id(db,r["phone_model"]),origin="legacy",
                created_at=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat(),
                **{k:r[k] for k in fields}))
            db.insert("ai_results",dict(audit_id=aid,grade=r["overall_grade"],is_genuine_parts=r["is_genuine_parts"],
                battery_health_percent=r["battery_health"],defects=r.get("exterior_defects",[]) if db.pg
                else encode(r.get("exterior_defects",[]))))
            for i,line in enumerate(r["price_deductions"],1):
                db.insert("price_deductions",dict(audit_id=aid,line_no=i,**line))
            db.insert("khmt2_snapshots",dict(audit_id=aid,payload=encode(dict(result=dict(r,system_log_note=None)))))
        passport_row(db,aid,passport)


def save_audit(record, *, details, session, passport=None):
    aid=record["audit_id"]
    stamp=now()
    with transaction() as db:
        mid=model_id(db,record["phone_model"])
        db.query("""INSERT INTO device_sessions(token_hash,model_id,mode,created_at,expires_at)
            VALUES(?,?,?,?,?) ON CONFLICT(token_hash) DO NOTHING""",
            (session["token_hash"],mid,session["mode"],session["created_at"],session["expires_at"]))
        sid=db.query("""SELECT session_id FROM device_sessions WHERE token_hash=? AND model_id=?
            AND mode=? AND revoked_at IS NULL AND expires_at>?""",
            (session["token_hash"],mid,session["mode"],stamp)).fetchone()
        if not sid:
            raise HTTPException(401,"Phiên không còn hiệu lực.")
        rules=details["rules"]
        key="KHMT2-"+digest(encode(rules))[:16]
        cfg=dict(rules,rule_key=key,verified_model_costs_vnd=encode(rules["verified_model_costs_vnd"]))
        fields=",".join(cfg)
        marks=",".join("?" for _ in cfg)
        db.query(f"INSERT INTO pricing_rules({fields}) VALUES({marks}) ON CONFLICT(rule_key,version) DO NOTHING",tuple(cfg.values()))
        rid=db.query("SELECT rule_id FROM pricing_rules WHERE rule_key=? AND version=?",(key,rules["version"])).fetchone()[0]
        price=details["price"]
        costs={k:price.get(k) for k in ("battery_cost_vnd","screen_cost_vnd","speaker_mic_cost_vnd","sensor_cost_vnd","co2_kg")}
        pid=db.insert("phone_prices",dict(model_id=mid,valid_from=stamp,is_demo=session["mode"]!="real" or details["source"]=="demo",
                     source_ref=details["source"],market_price_vnd=record["original_market_price"],**costs),"price_id")
        fields=("original_market_price","suggested_price","hardware_summary","system_log_note","co2_saved_kg","ai_advice","qr_code_base64")
        db.insert("audits",dict(audit_id=aid,model_id=mid,session_id=sid[0],mode=session["mode"],
            price_id=pid,rule_id=rid,origin="api",created_at=stamp,**{k:record[k] for k in fields}))
        db.insert("hardware_tests",dict(audit_id=aid,**details["hardware"]))
        ai=dict(details["exterior"],**details["battery"])
        if not db.pg:
            ai["defects"]=encode(ai["defects"])
        db.insert("ai_results",dict(audit_id=aid,**ai))
        for i,line in enumerate(record["price_deductions"],1):
            db.insert("price_deductions",dict(audit_id=aid,line_no=i,**line))
        passport_row(db,aid,passport)
        public=dict(record,system_log_note=None)
        db.insert("khmt2_snapshots",dict(audit_id=aid,payload=encode(dict(result=public,details=details))))
    return aid


def get_audit(audit_id):
    if not AUDIT_ID_PATTERN.fullmatch(audit_id):
        return None
    with transaction() as db:
        row=db.query("SELECT payload FROM khmt2_snapshots WHERE audit_id=?",(audit_id,)).fetchone()
        if row:
            payload=row[0] if db.pg else json.loads(row[0])
            return payload["result"]
    path=STORE_DIR/f"{audit_id}.json"
    if path.is_file():
        data=json.loads(path.read_text(encoding="utf8"))
        if data.get("audit_id")==audit_id:
            return dict(data,system_log_note=None)
    return None
