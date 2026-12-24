"""Interactive local setup. No secret in command arguments, logs or standard output."""
from getpass import getpass
from pathlib import Path
import os
import re
import sys
from dotenv import set_key


def main():
    if not sys.stdin.isatty():
        raise SystemExit("Mở PowerShell tương tác để nhập khóa.")
    for _ in range(3):
        secret=getpass("Dán khóa Google AI Studio rồi nhấn Enter (ẩn ký tự) > ").strip()
        if not secret:
            print("Chưa nhận được ký tự nào. Thử dán bằng chuột phải hoặc Ctrl+Shift+V.")
            continue
        if not re.fullmatch(r"[!-~]+",secret) or secret.startswith(("GEMINI_API_KEY=", "GOOGLE_API_KEY=", "http:", "https:", "'", '"')):
            print("Chỉ dán giá trị khóa từ Copy API key, không kèm tên biến, dấu nháy hay khoảng trắng.")
            continue
        break
    else:
        raise SystemExit("Chưa nhận được khóa. Chưa thay đổi .env.")
    from backend.ai_engine.vision_auditor import MODEL_ID
    from google import genai
    from google.genai import types
    try:
        with genai.Client(api_key=secret,http_options=types.HttpOptions(timeout=15000)) as client:
            client.models.get(model=MODEL_ID)
    except Exception:
        raise SystemExit("Chưa xác nhận được quyền đọc model "+MODEL_ID+". Kiểm tra mạng, dự án và khóa. Chưa lưu.") from None
    path=Path(__file__).resolve().parents[1]/".env"
    if path.is_symlink():
        raise SystemExit("Hãy dùng file .env cục bộ.")
    path.touch(mode=0o600,exist_ok=True)
    set_key(str(path),"GEMINI_API_KEY",secret)
    set_key(str(path),"PRICE_SOURCE","market")
    if os.name=="posix":
        path.chmod(0o600)
    print("Đã xác nhận quyền đọc model và lưu .env cục bộ. Chưa gửi ảnh.")
    if os.getenv("GEMINI_API_KEY") and os.getenv("GEMINI_API_KEY")!=secret:
        print("Biến GEMINI_API_KEY cũ có thể được ưu tiên. Mở PowerShell mới và kiểm tra biến môi trường.")


if __name__=="__main__":
    main()
