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
# Keep v4.2 action IDs stable. Display numbers are local to each menu.
MENUS = {
    "home": ("ReTech Audit  /  KHMT2 v4.3", (
        ("Kiểm định thật trên PC", "1"),
        ("Điện thoại qua HTTPS", "3"),
        ("Chạy thử dữ liệu mẫu", "samples"),
        ("Cài hoặc đổi key Gemini", "9"),
        ("Quản trị và bảo trì", "maintenance"),
    )),
    "samples": ("Chạy thử trên PC  /  Không cần key Gemini", (
        ("5 ảnh mẫu, dùng giá mẫu", "17"),
        ("5 ảnh mẫu, tra giá qua mạng", "2"),
        ("Demo giao diện với dữ liệu giả lập", "14"),
    )),
    "maintenance": ("Quản trị và bảo trì", (
        ("Kiểm thử hệ thống", "checks"),
        ("Cập nhật giá ngay", "4"),
        ("Lịch cập nhật giá", "schedule"),
        ("Mở rộng nguồn giá", "15"),
        ("Huấn luyện ML và xem báo cáo", "7"),
        ("ML từ dữ liệu giao dịch", "16"),
        ("Cài lại thư viện", "13"),
    )),
    "checks": ("Kiểm thử hệ thống", (
        ("Toàn bộ KHMT2 (Python và JavaScript nếu có Node.js)", "8"),
        ("Giá và crawler", "11"),
        ("Lưu phiếu", "12"),
    )),
    "schedule": ("Lịch cập nhật giá", (
        ("Xem lịch", "10"),
        ("Bật lịch", "5"),
        ("Tắt lịch", "6"),
    )),
}


def choose(page):
    title, rows = MENUS[page]
    print(f"\n  {title}\n  " + "-" * 44)
    for number, (label, _) in enumerate(rows, 1):
        print(f"  {number}   {label}")
    print("  0   " + ("Thoát" if page == "home" else "Quay lại"))
    while True:
        value = input("Chọn mục > ").strip()
        if value == "0":
            return None
        if value in map(str, range(1, len(rows) + 1)):
            return rows[int(value) - 1][1]
        print(f"Chọn số từ 0 đến {len(rows)}.")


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
    elif choice == "15":
        module("backend.services.catalog4")
    elif choice == "16":
        module("backend.services.resale")
    elif choice == "17":
        module("tests.test_khmt2_backend.start_demo","--mode","replay","--port","8003",LIVE_REPLAY="0")
    elif choice == "11":
        module("pytest", "-q", TEST+"/test_market24.py", TEST+"/test_market.py")
    elif choice == "12":
        module("pytest", "-q", TEST+"/test_storage32.py")


def main():
    pages = ["home"]
    while pages:
        try:
            target = choose(pages[-1])
            if target is None:
                pages.pop()
            elif target in MENUS:
                pages.append(target)
            else:
                dispatch(target)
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
