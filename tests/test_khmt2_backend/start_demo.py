"""Start the v3.3 local audit demo. TLS files stay outside the repository."""
import argparse
from ipaddress import IPv4Address
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import uvicorn

ROOT = Path(__file__).resolve().parents[2]


def mkcert():
    found = shutil.which("mkcert")
    if not found and os.getenv("LOCALAPPDATA"):
        winget = Path(os.environ["LOCALAPPDATA"]) / "Microsoft/WinGet/Packages"
        found = next(winget.glob("FiloSottile.mkcert_*/mkcert.exe"), None)
    if not found:
        raise SystemExit("Khong tim thay mkcert. Dung localhost tren may tinh hoac truyen --cert va --key.")
    return str(found)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ip",type=IPv4Address,default=IPv4Address("127.0.0.1"))
    parser.add_argument("--port",type=int,default=8001)
    parser.add_argument("--https",action="store_true")
    parser.add_argument("--cert",type=Path)
    parser.add_argument("--key",type=Path)
    parser.add_argument("--check",action="store_true")
    parser.add_argument("--mode",choices=["mock","replay","real"],default="mock")
    parser.add_argument("--market",action="store_true",help="Use current market data with replay or real")
    args=parser.parse_args()
    if args.market and args.mode=="mock":
        parser.error("Hay chon --mode replay hoac real voi --market.")
    if not 1 <= args.port <= 65535 or args.ip.is_unspecified or args.ip.is_multicast:
        parser.error("Chon IPv4 va cong hop le.")
    if bool(args.cert) != bool(args.key):
        parser.error("Can ca --cert va --key.")
    ip=str(args.ip)
    tls=bool(args.https or args.cert)
    url=f"{'https' if tls else 'http'}://{ip}:{args.port}"
    os.environ.update(AUDIT_MODE="mock",PASSPORT_BASE_URL=url)
    if args.check:
        subprocess.run([sys.executable,"-m","pytest","tests/test_khmt2_backend","-q"],cwd=ROOT,check=True)
    os.environ["AUDIT_MODE"]=args.mode
    os.environ["REPLAY_MARKET"]="1" if args.market and args.mode=="replay" else "0"
    if args.market:
        os.environ["PRICE_SOURCE"]="market"
    if args.mode=="real":
        from dotenv import load_dotenv
        load_dotenv(ROOT/".env")
        if not os.getenv("GEMINI_API_KEY","").strip():
            parser.error("Thieu GEMINI_API_KEY. Chay python -m backend.setup_gemini truoc.")
    with tempfile.TemporaryDirectory(prefix="retech-demo-") as folder:
        options={}
        if tls:
            cert,key=args.cert,args.key
            if not cert:
                cert,key=Path(folder)/"local.pem",Path(folder)/"local-key.pem"
                subprocess.run([mkcert(),"-cert-file",str(cert),"-key-file",str(key),
                                *dict.fromkeys([ip,"localhost","127.0.0.1"])],check=True)
            options.update(ssl_certfile=str(cert),ssl_keyfile=str(key))
        print(f"ReTech v3.3 / {args.mode} / {url} / Ctrl+C de dung",flush=True)
        uvicorn.run("backend.main:app",host=ip,port=args.port,access_log=False,**options)


if __name__=="__main__":
    main()
