"""Create only the isolated KHMT2 prototype schema, never public tables."""
import os
from dotenv import load_dotenv
from backend.services.local_store import DDL


def main():
    import psycopg
    load_dotenv()
    dsn=os.getenv("RETECH_AUDIT_DSN","").strip()
    if not dsn:
        raise SystemExit("Thiếu RETECH_AUDIT_DSN. SQLite không cần bước này.")
    with psycopg.connect(dsn,connect_timeout=5) as conn:
        conn.execute("CREATE SCHEMA khmt2_stage")
        conn.execute("SET LOCAL search_path TO khmt2_stage")
        conn.execute(DDL.read_text(encoding="utf8"))
    print("Created khmt2_stage")


if __name__=="__main__":
    main()
