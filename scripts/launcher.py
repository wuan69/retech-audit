"""Windows menu for ReTech KHMT2. Always run children from the project root."""
import hashlib
from ipaddress import IPv4Address
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TEST = "tests/test_khmt2_backend"
MENU = """
  ReTech Audit    /    KHMT2 v3.3
  -----------------------------------------------
   1   Kiểm định thật trên PC     2   Chạy mẫu 5 ảnh
   3   Điện thoại qua HTTPS       4   Cập nhật giá
   5   Bật lịch cập nhật          6   Tắt lịch
   7   Huấn luyện ML              8   Test KHMT2
   9   Cài hoặc đổi key Gemini   10   Xem lịch
  11   Test giá và crawler       12   Test lưu phiếu
  13   Cài thư viện              14   Demo mock trên PC
   0   Thoát
"""


def run(*args, **env):
    subprocess.run(args, cwd=ROOT, env={**os.environ, **env}, check=True)


def module(name, *args, **env):
    run(sys.executable, "-m", name, *args, **env)


def install(force=False):
    stamp = ROOT / ".venv" / ".khmt2-deps"
    digest = hashlib.sha256()
    for name in ("requirements-khmt2.txt", "requirements-ml.txt"):
        digest.update((ROOT / name).read_bytes())
    if force or not stamp.exists() or stamp.read_text() != digest.hexdigest():
        module("pip", "install", "-r", "requirements-khmt2.txt")
        stamp.write_text(digest.hexdigest())


def serve(mode, ip=None):
    if mode == "real":
        from dotenv import dotenv_values
        key = os.getenv("GEMINI_API_KEY", dotenv_values(ROOT / ".env").get("GEMINI_API_KEY"))
        if not (key or "").strip():
            module("backend.setup_gemini")
    args = ["--mode", mode, "--port", "8003"]
    if mode != "mock":
        args.append("--market")
    if ip is not None:
        args.extend(["--ip", str(IPv4Address(ip)), "--https"])
    module("tests.test_khmt2_backend.start_demo", *args,
           LIVE_REPLAY="1" if mode == "replay" else "0")


def dispatch(choice):
    schedules = {"5": "Install", "6": "Remove", "10": "Status"}
    if choice in schedules:
        if choice == "5":
            install()
        run("powershell.exe", "-NoProfile", "-ExecutionPolicy", "RemoteSigned",
            "-File", str(ROOT / "scripts/daily_market.ps1"), "-Mode", schedules[choice])
        return
    install(force=choice == "13")
    if choice in ("1", "2", "14"):
        serve({"1": "real", "2": "replay", "14": "mock"}[choice])
    elif choice == "3":
        selected = input("1. Thật   2. Mẫu   0. Quay lại > ").strip()
        if selected in ("1", "2"):
            ip = IPv4Address(input("IPv4 Wi-Fi của máy tính > ").strip())
            if not ip.is_private or ip.is_loopback or ip.is_unspecified or ip.is_reserved:
                raise ValueError("Cần địa chỉ IPv4 nội bộ của máy tính.")
            serve("real" if selected == "1" else "replay", ip)
    elif choice == "4":
        module("backend.market_refresh", "--wear")
    elif choice == "7":
        module("backend.ml_train")
        os.startfile(str(ROOT / "ml_output/report.html"))
    elif choice == "8":
        module("pytest", "-q", TEST)
        if shutil.which("node"):
            run("node", "--test", *map(str, sorted((ROOT / TEST).glob("*.cjs"))))
        else:
            print("Chưa cài Node.js, đã bỏ qua test JavaScript.")
    elif choice == "9":
        module("backend.setup_gemini")
    elif choice == "11":
        module("pytest", "-q", TEST+"/test_market24.py", TEST+"/test_market.py")
    elif choice == "12":
        module("pytest", "-q", TEST+"/test_storage32.py")


def main():
    while True:
        try:
            print(MENU)
            choice = input("Chọn mục > ").strip()
            if choice == "0":
                return
            if choice in map(str, range(1, 15)):
                dispatch(choice)
            else:
                print("Chọn số từ 0 đến 14.")
        except EOFError:
            return
        except KeyboardInterrupt:
            print("\nĐã dừng.")
        except subprocess.CalledProcessError as exc:
            print(f"Lệnh kết thúc với mã {exc.returncode}. Xem thông báo phía trên.")
        except (OSError, ValueError, ImportError) as exc:
            print(exc)


if __name__ == "__main__":
    main()
