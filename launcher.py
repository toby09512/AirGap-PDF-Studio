import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

import uvicorn

from app.main import app


def _find_available_port(preferred: int = 8000, max_tries: int = 50) -> int:
    for port in range(preferred, preferred + max_tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _open_browser_when_ready(url: str) -> None:
    for _ in range(40):
        time.sleep(0.25)
        try:
            with urllib.request.urlopen(url, timeout=1):
                webbrowser.open(url)
                return
        except Exception:
            continue
    webbrowser.open(url)


def main() -> None:
    preferred_port = int(os.getenv("AIRGAP_PORT", "8000"))
    port = _find_available_port(preferred_port)
    url = f"http://127.0.0.1:{port}"
    no_browser = os.getenv("AIRGAP_NO_BROWSER", "").strip().lower() in ("1", "true", "yes")

    print("=" * 64)
    print("  AirGap-PDF-Studio v2.1.0 — 100% Offline PDF Workstation")
    print("  Mode   : Pure In-Memory (io.BytesIO) / Zero-Disk-Residue")
    print(f"  URL    : {url}")
    print("  Hint   : Close this window or press Ctrl+C to shut down.")
    print("=" * 64)

    if not no_browser:
        threading.Thread(target=_open_browser_when_ready, args=(url,), daemon=True).start()

    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")


if __name__ == "__main__":
    if hasattr(sys, "frozen"):
        import multiprocessing

        multiprocessing.freeze_support()
    main()
